"""활동량 계산 모듈.

활동량 = 고양이 위치(박스 중심)가 움직인 거리를 '화면 대각선 길이의 %' 로 나타낸 값의 합.
  예) 화면 끝에서 끝까지 대각선으로 한 번 이동 ≈ 100
카메라 해상도가 달라도 같은 기준으로 비교할 수 있도록 비율을 씁니다.
"""
from __future__ import annotations

import math

Box = tuple[float, float, float, float]  # x1, y1, x2, y2 (픽셀)


def box_point(box: Box, frame_w: int, frame_h: int, mode: str = "bottom_center") -> tuple[float, float]:
    """박스에서 기준점을 골라 비율 좌표(0~1)로 돌려줍니다."""
    x1, y1, x2, y2 = box
    cx = (x1 + x2) / 2
    cy = y2 if mode == "bottom_center" else (y1 + y2) / 2
    return cx / frame_w, cy / frame_h


class ActivityMeter:
    def __init__(self, frame_w: int, frame_h: int, min_move_pct: float = 0.5,
                 max_move_pct: float = 50, max_gap_seconds: float = 3.0):
        self.diag = math.hypot(frame_w, frame_h)
        self.min_move_pct = min_move_pct
        self.max_move_pct = max_move_pct
        self.max_gap_seconds = max_gap_seconds
        self._prev: tuple[float, float, float] | None = None  # (cx, cy, ts)

    def update(self, box: Box | None, ts: float) -> float:
        """이번 프레임의 움직임(%)을 돌려줍니다. 고양이가 없으면 0."""
        if box is None:
            self._prev = None
            return 0.0
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        movement = 0.0
        if self._prev is not None and ts - self._prev[2] <= self.max_gap_seconds:
            pct = math.hypot(cx - self._prev[0], cy - self._prev[1]) / self.diag * 100
            if self.min_move_pct <= pct <= self.max_move_pct:
                movement = pct
        self._prev = (cx, cy, ts)
        return movement


class MinuteAggregator:
    """프레임 단위 결과를 1분 단위로 모읍니다. 분이 바뀌면 이전 분의 결과를 내보냅니다.

    내보내는 값: (분 시작 시각, 분석한 프레임 수, 고양이가 보인 프레임 수, 활동량 합)
    """

    def __init__(self):
        self._minute: int | None = None
        self._samples = 0
        self._present = 0
        self._movement = 0.0

    def add(self, ts: float, present: bool, movement: float) -> list[tuple[int, int, int, float]]:
        minute = int(ts // 60 * 60)
        out = []
        if self._minute is not None and minute != self._minute:
            out = self.flush()
        self._minute = minute
        self._samples += 1
        self._present += int(present)
        self._movement += movement
        return out

    def flush(self) -> list[tuple[int, int, int, float]]:
        if self._minute is None or self._samples == 0:
            return []
        row = (self._minute, self._samples, self._present, self._movement)
        self._minute, self._samples, self._present, self._movement = None, 0, 0, 0.0
        return [row]
