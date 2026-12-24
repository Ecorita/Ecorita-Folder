"""영상 입력 모듈: 영상 파일과 실시간 카메라(RTSP, USB 웹캠)를 같은 방식으로 다룹니다.

frames() 는 (프레임, 촬영 시각) 을 sample_fps 간격으로 계속 내보냅니다.
  - 영상 파일: 촬영 시각 = start_time + (프레임 번호 / fps). 영상 길이와 상관없이 최대 속도로 분석.
  - 실시간: 촬영 시각 = 현재 시각. 연결이 끊기면 자동으로 다시 연결합니다.
"""
from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from pathlib import Path

# RTSP 를 TCP 로 받으면 화면 깨짐이 줄어듭니다 (cv2 를 import 하기 전에 설정해야 함).
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")
import cv2  # noqa: E402


def is_live_source(source: str) -> bool:
    s = str(source).strip().lower()
    return s.isdigit() or s.startswith(("rtsp://", "rtsps://", "http://", "https://"))


def _open_capture(source: str) -> cv2.VideoCapture:
    s = str(source).strip()
    return cv2.VideoCapture(int(s)) if s.isdigit() else cv2.VideoCapture(s)


def mask_source(source: str) -> str:
    """로그에 비밀번호가 찍히지 않도록 rtsp://user:pass@ 부분을 가립니다."""
    s = str(source)
    if "@" in s and "://" in s:
        scheme, rest = s.split("://", 1)
        return f"{scheme}://***@{rest.split('@', 1)[1]}"
    return s


class VideoSource:
    def __init__(self, source: str, sample_fps: float, start_time: str = "",
                 base_dir: str | Path = ".", reconnect_seconds: float = 5.0):
        self.raw_source = str(source)
        self.is_live = is_live_source(source)
        self.sample_fps = sample_fps
        self.start_time = start_time
        self.reconnect_seconds = reconnect_seconds
        if self.is_live:
            self.source = self.raw_source
        else:
            p = Path(self.raw_source)
            self.source = str(p if p.is_absolute() else Path(base_dir) / p)
        # 실시간 카메라 상태 (끊김 감지용)
        self.last_ok_ts: float | None = None
        self.connected = False
        self._latest: tuple | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ 공통
    def frames(self, stop_event: threading.Event):
        if self.is_live:
            yield from self._live_frames(stop_event)
        else:
            yield from self._file_frames(stop_event)

    def read_one(self, timeout: float = 15.0):
        """첫 프레임 하나만 가져옵니다 (구역 그리기, 카메라 점검용)."""
        if not self.is_live:
            cap = _open_capture(self.source)
            ok, frame = cap.read()
            cap.release()
            return frame if ok else None
        deadline = time.time() + timeout
        while time.time() < deadline:
            cap = _open_capture(self.source)
            ok, frame = cap.read()
            cap.release()
            if ok:
                return frame
            time.sleep(1)
        return None

    # ------------------------------------------------------------ 영상 파일
    def _file_start_ts(self, cap: cv2.VideoCapture, fps: float) -> float:
        if self.start_time:
            return datetime.strptime(self.start_time, "%Y-%m-%d %H:%M:%S").timestamp()
        # 시작 시각이 없으면: 파일 수정 시각(≈ 녹화 끝난 시각) - 영상 길이
        frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        return Path(self.source).stat().st_mtime - frame_count / fps

    def _file_frames(self, stop_event: threading.Event):
        if not Path(self.source).exists():
            raise FileNotFoundError(f"영상 파일이 없습니다: {self.source}")
        cap = _open_capture(self.source)
        if not cap.isOpened():
            raise RuntimeError(f"영상 파일을 열 수 없습니다: {self.source}")
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not fps or fps <= 0 or fps > 240:
            fps = 30.0
        step = max(1, round(fps / self.sample_fps))
        start_ts = self._file_start_ts(cap, fps)
        idx = 0
        try:
            while not stop_event.is_set():
                if idx % step == 0:
                    ok, frame = cap.read()  # 분석할 프레임만 실제로 디코딩
                    if not ok:
                        break
                    yield frame, start_ts + idx / fps
                elif not cap.grab():        # 나머지는 건너뛰기만 (빠름)
                    break
                idx += 1
        finally:
            cap.release()

    # -------------------------------------------------------- 실시간 카메라
    def _reader(self, stop_event: threading.Event):
        """백그라운드에서 카메라 프레임을 계속 읽어 '가장 최신 프레임' 만 보관합니다."""
        while not stop_event.is_set():
            cap = _open_capture(self.source)
            if not cap.isOpened():
                self.connected = False
                cap.release()
                stop_event.wait(self.reconnect_seconds)
                continue
            while not stop_event.is_set():
                ok, frame = cap.read()
                if not ok:
                    break
                now = time.time()
                with self._lock:
                    self._latest = (frame, now)
                self.last_ok_ts = now
                self.connected = True
            self.connected = False
            cap.release()
            stop_event.wait(self.reconnect_seconds)

    def _live_frames(self, stop_event: threading.Event):
        t = threading.Thread(target=self._reader, args=(stop_event,), daemon=True)
        t.start()
        interval = 1.0 / self.sample_fps
        last_ts = None
        while not stop_event.is_set():
            stop_event.wait(interval)
            with self._lock:
                latest = self._latest
            if latest is not None and latest[1] != last_ts:
                last_ts = latest[1]
                yield latest
