"""마우스로 구역(밥그릇·물그릇·화장실)을 그리는 도구.

조작법
  왼쪽 클릭 : 꼭짓점 추가          오른쪽 클릭 : 마지막 점 취소
  Enter/Space : 이 구역 완료 (점 3개 이상)   r : 다시 그리기   Esc : 취소하고 종료
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from .config import load_zones_file, save_zones_file

MAX_W = 1280  # 화면보다 큰 영상은 줄여서 보여줍니다


def _draw(base, zones, current, title):
    img = base.copy()
    h, w = img.shape[:2]
    for z in zones:
        pts = np.array([[int(x * w), int(y * h)] for x, y in z["polygon"]], np.int32)
        cv2.polylines(img, [pts], True, (0, 200, 0), 2)
        cv2.putText(img, z["name"], tuple(pts[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 0), 2)
    if current:
        pts = np.array([[int(x * w), int(y * h)] for x, y in current], np.int32)
        cv2.polylines(img, [pts], len(current) >= 3, (0, 0, 255), 2)
        for p in pts:
            cv2.circle(img, tuple(p), 4, (0, 0, 255), -1)
    cv2.rectangle(img, (0, 0), (w, 30), (0, 0, 0), -1)
    cv2.putText(img, title, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
    return img


def pick_zones(frame, names: list[str], zones_path: Path, preview_path: Path | None = None) -> list[dict]:
    scale = min(1.0, MAX_W / frame.shape[1])
    base = cv2.resize(frame, None, fx=scale, fy=scale) if scale < 1 else frame.copy()
    h, w = base.shape[:2]

    # 기존 구역 중 이번에 다시 그리지 않는 것은 유지
    kept = [z for z in load_zones_file(zones_path) if z["name"] not in names]
    done: list[dict] = list(kept)
    current: list[tuple[float, float]] = []

    def on_mouse(event, x, y, _flags, _param):
        if event == cv2.EVENT_LBUTTONDOWN:
            current.append((round(x / w, 4), round(y / h, 4)))
        elif event == cv2.EVENT_RBUTTONDOWN and current:
            current.pop()

    win = "zones (Enter: done, right-click: undo, r: reset, Esc: cancel)"
    cv2.namedWindow(win)
    cv2.setMouseCallback(win, on_mouse)
    try:
        for name in names:
            current.clear()
            while True:
                cv2.imshow(win, _draw(base, done, current, f"Draw zone: {name}  ({len(current)} points)"))
                key = cv2.waitKey(30) & 0xFF
                if key in (13, 32) and len(current) >= 3:
                    done.append({"name": name, "polygon": [list(p) for p in current]})
                    break
                if key == ord("r"):
                    current.clear()
                if key == 27:
                    print("취소되었습니다. 저장하지 않았습니다.")
                    return []
    finally:
        cv2.destroyAllWindows()

    save_zones_file(zones_path, done)
    if preview_path:
        from .detector import save_jpeg

        save_jpeg(preview_path, _draw(base, done, [], "zones"))
    return done
