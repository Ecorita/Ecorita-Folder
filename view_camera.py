"""카메라 실시간 보기 (분석과 별개인 단순 뷰어).

사용법:  python view_camera.py living_room | litter_room | both
종료: q 또는 ESC, 또는 창의 X 버튼.
분석(catmon)이 stream1 을 쓰므로 여기서는 저화질 stream2 를 먼저 씁니다.
"""
import os
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote

os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from catmon.config import load_env_file  # noqa: E402

CAMERAS = {
    "living_room": ("CAM1", "living_room"),
    "litter_room": ("CAM2", "litter_room"),
}


def _url(prefix: str, stream: str) -> str:
    user = quote(os.environ.get(f"{prefix}_USER", ""), safe="")
    pw = quote(os.environ.get(f"{prefix}_PASS", ""), safe="")
    ip = os.environ.get(f"{prefix}_IP", "")
    return f"rtsp://{user}:{pw}@{ip}:554/{stream}"


class Stream(threading.Thread):
    """백그라운드에서 최신 프레임을 계속 받고, 끊기면 다시 연결합니다."""

    def __init__(self, prefix: str, label: str):
        super().__init__(daemon=True)
        self.prefix, self.label = prefix, label
        self.frame = None
        self.status = "connecting..."
        self.running = True

    def _open(self):
        for stream in ("stream2", "stream1"):
            cap = cv2.VideoCapture(_url(self.prefix, stream), cv2.CAP_FFMPEG)
            if cap.isOpened():
                ok, f = cap.read()
                if ok:
                    self.frame = f
                    return cap
            cap.release()
        return None

    def run(self):
        while self.running:
            cap = self._open()
            if cap is None:
                self.status = "no connection, retrying..."
                time.sleep(3)
                continue
            self.status = ""
            while self.running:
                ok, f = cap.read()
                if not ok:
                    self.status = "reconnecting..."
                    break
                self.frame = f
            cap.release()


def _tile(s: Stream, w=960, h=540):
    img = cv2.resize(s.frame, (w, h)) if s.frame is not None else np.zeros((h, w, 3), np.uint8)
    text = s.label + (f"  [{s.status}]" if s.status else "")
    cv2.putText(img, text, (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4)
    cv2.putText(img, text, (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    return img


def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    names = list(CAMERAS) if which == "both" else [which]
    if any(n not in CAMERAS for n in names):
        sys.exit("usage: view_camera.py living_room | litter_room | both")
    load_env_file(BASE / ".env")

    streams = [Stream(*CAMERAS[n]) for n in names]
    for s in streams:
        s.start()
    title = "Cameras" if len(streams) > 1 else CAMERAS[names[0]][1]
    cv2.namedWindow(title, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(title, 960 * len(streams), 540)
    try:
        while True:
            cv2.imshow(title, np.hstack([_tile(s) for s in streams]))
            key = cv2.waitKey(30) & 0xFF
            if key in (ord("q"), 27):
                break
            if cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
                break
    finally:
        for s in streams:
            s.running = False
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
