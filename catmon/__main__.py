"""명령어 모음.  사용법:  python -m catmon <명령> [옵션]

  run           영상/카메라 분석 시작 (메인 기능)
  zones         구역(밥그릇·물그릇·화장실) 그리기
  check-camera  카메라/영상이 제대로 열리는지, 고양이가 보이는지 점검
  telegram-test 텔레그램 알림 테스트 (chat_id 찾기 포함)
  report        하루 요약 보고서 만들기
  demo          가짜 14일 데이터로 이상 감지·알림·보고서 체험 (카메라 없이)
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path


def _cfg(args):
    from .config import load_config

    return load_config(args.config)


def _camera(cfg, name):
    cams = {c["name"]: c for c in cfg["cameras"]}
    if name is None:
        return cfg["cameras"][0]
    if name not in cams:
        sys.exit(f"카메라 '{name}' 이 config 에 없습니다. 가능한 이름: {list(cams)}")
    return cams[name]


# ---------------------------------------------------------------- 명령들
def cmd_run(args):
    from .app import Monitor

    cfg = _cfg(args)
    Monitor(cfg, show=args.show).run()


def cmd_zones(args):
    from .config import resolve_path
    from .video import VideoSource
    from .zone_picker import pick_zones

    cfg = _cfg(args)
    cam = _camera(cfg, args.camera)
    if not cam.get("zones_file"):
        sys.exit(f"카메라 '{cam['name']}' 에 zones_file 설정이 필요합니다.")
    frame = VideoSource(cam["source"], 1, base_dir=cfg["_base_dir"]).read_one()
    if frame is None:
        sys.exit("영상을 읽지 못했습니다. `python -m catmon check-camera` 로 먼저 점검하세요.")
    names = [n.strip() for n in args.names.split(",") if n.strip()]
    zones_path = resolve_path(cfg, cam["zones_file"])
    zones = pick_zones(frame, names, zones_path, resolve_path(cfg, f"data/zones_{cam['name']}.jpg"))
    if zones:
        print(f"저장 완료: {zones_path}  ({', '.join(z['name'] for z in zones)})")


def cmd_check_camera(args):
    from .config import resolve_path
    from .detector import save_jpeg
    from .video import VideoSource, mask_source

    cfg = _cfg(args)
    cams = [_camera(cfg, args.camera)] if args.camera else cfg["cameras"]
    detector = None
    if args.detect:
        from .detector import AnimalDetector

        d = cfg["detection"]
        detector = AnimalDetector(d["model"], d["target_class"], d["conf_threshold"], d["device"])
    for cam in cams:
        src = VideoSource(cam["source"], 1, base_dir=cfg["_base_dir"])
        print(f"[{cam['name']}] {mask_source(src.raw_source)} 여는 중...")
        frame = src.read_one()
        if frame is None:
            print("  ❌ 영상을 가져오지 못했습니다. 주소/아이디/비밀번호, 같은 와이파이인지 확인하세요.")
            continue
        h, w = frame.shape[:2]
        out = resolve_path(cfg, f"data/check_{cam['name']}.jpg")
        save_jpeg(out, frame)
        print(f"  ✅ 성공: {w}x{h}, 사진 저장 → {out}")
        print(f"  구역 {len(cam['zones'])}개: {[z['name'] for z in cam['zones']] or '없음 (zones 명령으로 그리세요)'}")
        if detector:
            det = detector.detect(frame)
            print(f"  고양이: {'발견 (확신도 %.2f)' % det.conf if det else '이 사진에서는 안 보임'}")


def cmd_telegram_test(args):
    from .alerts import TelegramNotifier

    cfg = _cfg(args)
    a = cfg["alerts"]
    if not a["telegram_token"]:
        sys.exit(".env 에 TELEGRAM_BOT_TOKEN 이 없습니다. docs/SETUP.md 3단계를 따라 하세요.")
    if not a["telegram_chat_id"]:
        chats = TelegramNotifier.find_chat_ids(a["telegram_token"])
        if not chats:
            sys.exit("봇과의 대화가 없습니다. 텔레그램에서 내 봇에게 아무 메시지나 보낸 뒤 다시 실행하세요.")
        print("찾은 chat_id (이 숫자를 .env 의 TELEGRAM_CHAT_ID 에 적으세요):")
        for cid, who in chats:
            print(f"  {cid}  ({who})")
        return
    n = TelegramNotifier(a["telegram_token"], a["telegram_chat_id"])
    ok = n.send_message("✅ 고양이 모니터 테스트 메시지입니다. 이 메시지가 보이면 알림 설정 완료!")
    print("전송 성공!" if ok else "전송 실패. 토큰과 chat_id 를 확인하세요.")


def cmd_report(args):
    from .app import Monitor

    cfg = _cfg(args)
    day = datetime.strptime(args.date, "%Y-%m-%d").date() if args.date else date.today()
    m = Monitor(cfg)
    if not args.send:
        m.notifier.enabled = False
    m.send_daily_report(day)
    print(f"그래프: {Path(cfg['_base_dir']) / cfg['storage']['reports_dir'] / f'{day:%Y-%m-%d}.png'}")
    m.db.close()


def cmd_demo(args):
    from .alerts import AlertManager, TelegramNotifier
    from .anomaly import AnomalyChecker
    from .config import DEFAULTS, ConfigError, deep_merge, load_config, resolve_path
    from .report import daily_summary, format_summary, render_chart
    from .storage import Storage
    from .synthetic import VISITS, generate

    try:
        cfg = load_config(args.config)
    except (ConfigError, ImportError) as e:
        print(f"(config 를 읽지 못해 기본값 사용: {e})")
        cfg = deep_merge(DEFAULTS, {"_base_dir": str(Path(args.config).resolve().parent)})
    db_path = resolve_path(cfg, "data/demo.db")
    for suffix in ("", "-wal", "-shm"):
        Path(str(db_path) + suffix).unlink(missing_ok=True)
    db = Storage(db_path)

    end = time.time() // 60 * 60
    info = generate(db, end, days=args.days, sick_last_day=not args.healthy)
    print(f"가짜 데이터 생성: {args.days}일, {info['minutes']}분, 방문 {info['visits']}")
    print("마지막 24시간 상황: " + ("아픈 고양이 (활동 급감, 화장실·물 자주 감)" if not args.healthy else "평소와 같음"))

    zone_cameras = {z: cam for z, (_, cam) in VISITS.items()}
    checker = AnomalyChecker(db, cfg["anomaly"], zone_cameras)
    findings = checker.check(end)
    print(f"\n이상 감지 결과: {len(findings)}건")
    a = cfg["alerts"]
    notifier = TelegramNotifier(a["telegram_token"], a["telegram_chat_id"], args.send)
    AlertManager(db, notifier, a).handle(findings, end)
    if not findings:
        print("  (이상 없음)")

    day = (datetime.fromtimestamp(end) - timedelta(hours=3)).date()  # 이상 징후가 들어간 날
    text = format_summary(daily_summary(db, day, list(VISITS)))
    chart = render_chart(db, day, resolve_path(cfg, "data/reports/demo.png"))
    print("\n" + text)
    if chart:
        print(f"\n그래프: {chart}")
        if args.send and notifier.enabled:
            notifier.send_photo(chart.read_bytes(), "[데모] " + text)
    db.close()


def main(argv=None):
    # 윈도우 콘솔에서 한글·이모지 출력 오류가 나지 않도록
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="python -m catmon", description="고양이 활동 모니터링")
    p.add_argument("--config", default="config.yaml", help="설정 파일 경로 (기본: config.yaml)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("run", help="분석 시작")
    s.add_argument("--show", action="store_true", help="분석 화면을 창으로 보기 (q 로 종료)")
    s.set_defaults(func=cmd_run)

    s = sub.add_parser("zones", help="구역 그리기")
    s.add_argument("--camera", required=True, help="카메라 이름 (config 의 name)")
    s.add_argument("--names", required=True, help="그릴 구역 이름들, 쉼표로 구분. 예: food_bowl,water_bowl")
    s.set_defaults(func=cmd_zones)

    s = sub.add_parser("check-camera", help="카메라/영상 점검")
    s.add_argument("--camera", help="특정 카메라만 (생략하면 전부)")
    s.add_argument("--detect", action="store_true", help="고양이 탐지도 시험")
    s.set_defaults(func=cmd_check_camera)

    s = sub.add_parser("telegram-test", help="텔레그램 테스트")
    s.set_defaults(func=cmd_telegram_test)

    s = sub.add_parser("report", help="하루 요약 보고서")
    s.add_argument("--date", help="YYYY-MM-DD (생략하면 오늘)")
    s.add_argument("--send", action="store_true", help="텔레그램으로도 보내기")
    s.set_defaults(func=cmd_report)

    s = sub.add_parser("demo", help="가짜 데이터로 체험")
    s.add_argument("--days", type=int, default=14)
    s.add_argument("--healthy", action="store_true", help="이상 없는 경우 체험")
    s.add_argument("--send", action="store_true", help="텔레그램으로 실제 전송")
    s.set_defaults(func=cmd_demo)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
