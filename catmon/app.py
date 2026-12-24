"""전체 흐름을 묶는 모듈.

카메라마다 CameraWorker 스레드 1개:
  영상 → 고양이 탐지 → 활동량 + 구역 방문 → 1분 단위로 DB 저장 (+ 클립, 학습용 사진)
Monitor (메인):
  주기적으로 이상 징후 검사 → 알림 / 매일 요약 보고 / 실시간 카메라 끊김 감시
"""
from __future__ import annotations

import threading
import time
import traceback
from datetime import date, datetime
from pathlib import Path

import cv2

from .activity import ActivityMeter, MinuteAggregator, box_point
from .alerts import AlertManager, TelegramNotifier
from .anomaly import AnomalyChecker
from .clips import ClipRecorder
from .config import resolve_path, zone_camera_map
from .detector import AnimalDetector, draw_overlay, encode_jpeg, save_jpeg
from .report import daily_summary, format_summary, render_chart
from .storage import Storage
from .video import VideoSource, mask_source
from .zones import ZoneTracker


class CameraWorker(threading.Thread):
    def __init__(self, cam: dict, cfg: dict, storage: Storage, monitor: "Monitor", show: bool = False):
        super().__init__(name=f"cam-{cam['name']}", daemon=True)
        self.cam = cam
        self.cfg = cfg
        self.db = storage
        self.monitor = monitor
        self.show = show
        det = cfg["detection"]
        self.source = VideoSource(cam["source"], det["sample_fps"], cam.get("start_time", ""), cfg["_base_dir"])
        st = cfg["storage"]
        self.clips = ClipRecorder(cam["name"], resolve_path(cfg, st["clips_dir"]), det["sample_fps"],
                                  st["clip_seconds_before"], st["clip_seconds_after"])
        self.current_ts: float | None = None   # 지금 분석 중인 프레임의 시각
        self.last_cat: tuple[float, object] | None = None  # (시각, 표시된 사진)
        self.last_frame = None
        self.view = None
        self.done = False
        self.error: str | None = None
        self.frames_done = 0
        self.cats_seen = 0

    @property
    def name_(self) -> str:
        return self.cam["name"]

    def run(self):
        try:
            self._run()
        except FileNotFoundError as e:
            self.error = f"{e}  → videos 폴더에 영상을 넣거나 config.yaml 의 source 를 확인하세요."
        except Exception as e:  # 한 카메라 오류가 전체를 멈추지 않도록
            self.error = f"{type(e).__name__}: {e}"
            traceback.print_exc()
        finally:
            self.done = True

    def _run(self):
        cfg, name = self.cfg, self.cam["name"]
        det_cfg, act_cfg = cfg["detection"], cfg["activity"]
        print(f"[{name}] 시작: {mask_source(self.source.raw_source)} "
              f"({'실시간' if self.source.is_live else '영상 파일'})")
        detector = AnimalDetector(det_cfg["model"], det_cfg["target_class"], det_cfg["conf_threshold"],
                                  det_cfg["device"])
        zones = ZoneTracker(name, self.cam["zones"], cfg["zones"]["enter_seconds"], cfg["zones"]["exit_seconds"])
        agg = MinuteAggregator()
        meter: ActivityMeter | None = None
        sample_every = cfg["storage"]["sample_every_minutes"] * 60
        samples_dir = resolve_path(cfg, cfg["storage"]["samples_dir"])
        last_sample_ts = 0.0

        for frame, ts in self.source.frames(self.monitor.stop_event):
            self.current_ts = ts
            h, w = frame.shape[:2]
            if meter is None:
                meter = ActivityMeter(w, h, act_cfg["min_move_pct"], act_cfg["max_move_pct"])
            d = detector.detect(frame)
            box = d.box if d else None
            movement = meter.update(box, ts)
            point = box_point(box, w, h, act_cfg["zone_point"]) if box else None

            for v in zones.update(point, ts):
                self.db.add_visit(v.camera, v.zone, v.start_ts, v.end_ts)
                print(f"[{name}] {datetime.fromtimestamp(v.start_ts):%m/%d %H:%M:%S} "
                      f"'{v.zone}' 방문 {v.duration:.0f}초")
            for row in agg.add(ts, d is not None, movement):
                self.db.add_minute(name, *row)
                self.monitor.on_minute_saved()

            self.frames_done += 1
            self.last_frame = frame
            if d is not None:
                self.cats_seen += 1
                self.last_cat = (ts, draw_overlay(frame, d, self.cam["zones"], zones.active_zones,
                                                  det_cfg["target_class"]))
            self.clips.add(frame, ts)

            # 추가 학습용 사진 (원본 그대로, 낮/밤 골고루 모이도록 일정 간격)
            if sample_every > 0 and ts - last_sample_ts >= sample_every:
                last_sample_ts = ts
                folder = samples_dir / datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
                save_jpeg(folder / f"{name}_{datetime.fromtimestamp(ts):%H%M%S}.jpg", frame)

            if self.show:  # 화면 표시는 메인 스레드가 담당 (OpenCV 창은 메인에서 띄워야 안전)
                self.view = draw_overlay(frame, d, self.cam["zones"], zones.active_zones,
                                         det_cfg["target_class"])

        # 영상이 끝나면 남은 결과 정리
        for v in zones.flush():
            self.db.add_visit(v.camera, v.zone, v.start_ts, v.end_ts)
        for row in agg.flush():
            self.db.add_minute(name, *row)
        self.clips.close()
        print(f"[{name}] 종료: 분석 {self.frames_done}장, 고양이 발견 {self.cats_seen}장")


class Monitor:
    def __init__(self, cfg: dict, show: bool = False):
        self.cfg = cfg
        self.stop_event = threading.Event()
        self.db = Storage(resolve_path(cfg, cfg["storage"]["db_path"]))
        a = cfg["alerts"]
        self.notifier = TelegramNotifier(a["telegram_token"], a["telegram_chat_id"], a["telegram_enabled"])
        self.checker = AnomalyChecker(self.db, cfg["anomaly"], zone_camera_map(cfg))
        self.alerts = AlertManager(self.db, self.notifier, a, self.best_snapshot, self._trigger_clips)
        self.workers = [CameraWorker(c, cfg, self.db, self, show) for c in cfg["cameras"]]
        self.live = any(w.source.is_live for w in self.workers)
        self._check_lock = threading.Lock()
        self._last_check: float | None = None
        self._last_report_day: date | None = None
        self._offline_alerted: set[str] = set()

    # -------------------------------------------------------- 시각 계산
    def effective_now(self) -> float | None:
        """실시간이면 현재 시각. 영상 파일이면 '가장 늦게 진행 중인 카메라' 의 영상 속 시각."""
        if self.live:
            return time.time()
        times = [w.current_ts for w in self.workers if not w.done and w.current_ts is not None]
        return min(times) if times else None

    # ---------------------------------------------------- 사진 / 클립
    def best_snapshot(self) -> bytes | None:
        cats = [w.last_cat for w in self.workers if w.last_cat is not None]
        if cats:
            return encode_jpeg(max(cats, key=lambda c: c[0])[1])
        frames = [w.last_frame for w in self.workers if w.last_frame is not None]
        return encode_jpeg(frames[0]) if frames else None

    def _trigger_clips(self, _now: float):
        for w in self.workers:
            w.clips.trigger()

    # ------------------------------------------------------- 주기 작업
    def on_minute_saved(self):
        """영상 파일 모드: 영상 속 시간이 1분 흐를 때마다 호출됨."""
        if not self.live:
            now = self.effective_now()
            if now is not None:
                self.maybe_check(now)

    def maybe_check(self, now: float, force: bool = False):
        with self._check_lock:
            interval = self.cfg["anomaly"]["check_interval_minutes"] * 60
            if not force and self._last_check is not None and now - self._last_check < interval:
                return
            self._last_check = now
            findings = self.checker.check(now)
            if findings:
                self.alerts.handle(findings, now)
            self._maybe_daily_report(now)

    def _maybe_daily_report(self, now: float):
        hour = self.cfg["alerts"]["daily_report_hour"]
        dt = datetime.fromtimestamp(now)
        if hour is None or hour < 0 or dt.hour < hour or self._last_report_day == dt.date():
            return
        self._last_report_day = dt.date()
        self.send_daily_report(dt.date())

    def send_daily_report(self, day: date):
        zone_names = list(zone_camera_map(self.cfg))
        text = format_summary(daily_summary(self.db, day, zone_names))
        print("\n" + text + "\n")
        chart = render_chart(self.db, day, resolve_path(self.cfg, self.cfg["storage"]["reports_dir"])
                             / f"{day:%Y-%m-%d}.png")
        if self.notifier.enabled:
            if chart:
                self.notifier.send_photo(chart.read_bytes(), text)
            else:
                self.notifier.send_message(text)

    def _check_offline(self):
        limit = self.cfg["anomaly"]["camera_offline_minutes"] * 60
        now = time.time()
        for w in self.workers:
            if not w.source.is_live:
                continue
            last = w.source.last_ok_ts or self._started_at
            if now - last >= limit and w.name_ not in self._offline_alerted:
                self._offline_alerted.add(w.name_)
                self.alerts.handle([_offline_finding(w.name_, (now - last) / 60)], now)
            elif w.source.connected and w.name_ in self._offline_alerted:
                self._offline_alerted.discard(w.name_)
                print(f"[{w.name_}] 카메라 연결 복구")
                if self.notifier.enabled:
                    self.notifier.send_message(f"✅ '{w.name_}' 카메라 연결이 복구되었습니다.")

    # -------------------------------------------------------------- 실행
    def run(self):
        self._started_at = time.time()
        if self.live:
            remaining = self.checker.learning_remaining_days(time.time())
            if remaining > 0:
                print(f"[학습 기간] 앞으로 약 {remaining:.1f}일은 '안 보임' 알림만 보냅니다.")
        for w in self.workers:
            w.start()
        show = self.show_any()
        last_tick = 0.0
        try:
            while not all(w.done for w in self.workers):
                if show:
                    for w in self.workers:
                        if w.view is not None:
                            cv2.imshow(w.name_, w.view)
                    if cv2.waitKey(30) & 0xFF == ord("q"):
                        print("화면에서 q 를 눌러 종료합니다.")
                        self.stop_event.set()
                else:
                    time.sleep(0.5)
                if self.live and time.time() - last_tick >= 5:
                    last_tick = time.time()
                    self.maybe_check(last_tick)
                    self._check_offline()
        except KeyboardInterrupt:
            print("\n종료 중... (Ctrl+C)")
            self.stop_event.set()
            for w in self.workers:
                w.join(timeout=10)
        if not self.live:
            last = self.db.last_record_ts()
            if last is not None:
                self.maybe_check(last + 60, force=True)  # 영상 끝 시점 기준 마지막 검사
        for w in self.workers:
            if w.error:
                print(f"[{w.name_}] 오류로 중단됨: {w.error}")
        if show:
            cv2.destroyAllWindows()
        self.db.close()

    def show_any(self) -> bool:
        return any(w.show for w in self.workers)


def _offline_finding(camera: str, minutes: float):
    from .anomaly import Finding

    return Finding(f"camera_offline:{camera}",
                   f"📷 '{camera}' 카메라 연결이 {minutes:.0f}분째 끊겨 있습니다. 전원과 와이파이를 확인해 주세요.")
