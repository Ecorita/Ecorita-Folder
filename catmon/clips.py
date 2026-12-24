"""이상 감지 순간의 앞뒤 영상을 저장하는 모듈.

항상 최근 N초 프레임을 메모리에 들고 있다가(링 버퍼), 알림이 오면
'앞 N초 + 뒤 M초' 를 mp4 파일로 저장합니다. 평소에는 원본 영상을 저장하지 않습니다.
"""
from __future__ import annotations

from collections import deque
from datetime import datetime
from pathlib import Path

import cv2


class ClipRecorder:
    def __init__(self, camera: str, out_dir: Path, fps: float, seconds_before: float, seconds_after: float):
        self.camera = camera
        self.out_dir = Path(out_dir)
        self.fps = fps
        self.seconds_after = seconds_after
        self._buffer: deque = deque(maxlen=max(1, int(seconds_before * fps)))
        self._pending = False
        self._writer: cv2.VideoWriter | None = None
        self._end_ts = 0.0
        self.last_path: Path | None = None

    def trigger(self):
        """알림이 발생했을 때 호출. 다음 프레임부터 저장을 시작합니다."""
        self._pending = True

    def add(self, frame, ts: float):
        if self._pending and self._writer is None:
            self._start(frame, ts)
        if self._writer is not None:
            self._writer.write(frame)
            if ts >= self._end_ts:
                self.close()
        self._buffer.append(frame)

    def _start(self, frame, ts: float):
        self._pending = False
        self.out_dir.mkdir(parents=True, exist_ok=True)
        h, w = frame.shape[:2]
        name = f"{datetime.fromtimestamp(ts):%Y%m%d_%H%M%S}_{self.camera}.mp4"
        self.last_path = self.out_dir / name
        self._writer = cv2.VideoWriter(str(self.last_path), cv2.VideoWriter_fourcc(*"mp4v"), self.fps, (w, h))
        for old in self._buffer:  # 앞부분(과거 N초) 먼저 기록
            if old.shape[:2] == (h, w):
                self._writer.write(old)
        self._end_ts = ts + self.seconds_after

    def close(self):
        if self._writer is not None:
            self._writer.release()
            self._writer = None
            print(f"[클립 저장] {self.last_path}")
