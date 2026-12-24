"""YOLO 로 고양이를 찾는 모듈.

COCO 데이터로 미리 학습된 YOLO 모델은 이미 cat, dog, cow 등 80종을 알아봅니다.
그래서 직접 학습하지 않아도 바로 쓸 수 있습니다. (밤 화면 인식이 약하면 나중에 추가 학습)
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2


@dataclass
class Detection:
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 (픽셀)
    conf: float


class AnimalDetector:
    def __init__(self, model_path: str = "yolo11n.pt", target_class: str = "cat",
                 conf_threshold: float = 0.35, device: str | int = "auto"):
        from ultralytics import YOLO  # 무거운 라이브러리라 필요할 때만 불러옵니다

        self.model = YOLO(model_path)
        names = self.model.names  # {0: 'person', ..., 15: 'cat', ...}
        ids = [i for i, n in names.items() if n == target_class]
        if not ids:
            raise ValueError(f"모델이 '{target_class}' 를 모릅니다. 가능한 이름: {list(names.values())}")
        self.class_id = ids[0]
        self.target_class = target_class
        self.conf = conf_threshold
        self.device = None if str(device) == "auto" else device

    def detect(self, frame) -> Detection | None:
        """가장 확실한 한 마리만 돌려줍니다 (고양이 1마리 기준). 없으면 None."""
        result = self.model.predict(frame, conf=self.conf, classes=[self.class_id],
                                    device=self.device, verbose=False)[0]
        if len(result.boxes) == 0:
            return None
        best = int(result.boxes.conf.argmax())
        x1, y1, x2, y2 = (float(v) for v in result.boxes.xyxy[best].tolist())
        return Detection((x1, y1, x2, y2), float(result.boxes.conf[best]))


def draw_overlay(frame, detection: Detection | None, zones: list[dict], active_zones=(), label: str = "cat"):
    """프레임 위에 구역(초록/빨강)과 탐지 박스(노랑)를 그린 사본을 돌려줍니다."""
    import numpy as np

    img = frame.copy()
    h, w = img.shape[:2]
    for z in zones:
        pts = np.array([[int(x * w), int(y * h)] for x, y in z["polygon"]], dtype=np.int32)
        color = (0, 0, 255) if z["name"] in active_zones else (0, 200, 0)
        cv2.polylines(img, [pts], True, color, 2)
        cv2.putText(img, z["name"], tuple(pts[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
    if detection is not None:
        x1, y1, x2, y2 = (int(v) for v in detection.box)
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 220, 255), 2)
        cv2.putText(img, f"{label} {detection.conf:.2f}", (x1, max(0, y1 - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 255), 2)
    return img


def encode_jpeg(frame, quality: int = 85) -> bytes | None:
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return buf.tobytes() if ok else None


def save_jpeg(path, frame, quality: int = 90) -> bool:
    """사진을 파일로 저장합니다.

    cv2.imwrite 는 윈도우에서 한글이 들어간 경로(예: C:\\Users\\홍길동\\...)에 저장하지 못하고
    조용히 실패합니다. 그래서 메모리에서 JPEG 로 바꾼 뒤 파이썬으로 직접 씁니다.
    """
    from pathlib import Path

    data = encode_jpeg(frame, quality)
    if data is None:
        return False
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return True
