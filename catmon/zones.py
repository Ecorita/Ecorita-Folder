"""구역(밥그릇, 물그릇, 화장실) 방문을 세는 모듈.

좌표는 모두 화면 크기에 대한 비율(0~1)입니다. 예) 화면 정중앙 = (0.5, 0.5)

'방문' 판정 규칙 (잠깐 스쳐 지나간 것은 세지 않기 위해):
  - 구역 안에 enter_seconds 이상 연속으로 있으면 방문 시작
  - 구역 밖으로 exit_seconds 이상 나가 있으면 방문 끝
"""
from __future__ import annotations

from dataclasses import dataclass

Point = tuple[float, float]


def point_in_polygon(x: float, y: float, polygon: list[list[float]]) -> bool:
    """점이 다각형 안에 있는지 검사합니다 (ray casting 알고리즘).

    점에서 오른쪽으로 반직선을 그었을 때 다각형 변과 만나는 횟수가 홀수면 안쪽입니다.
    """
    inside = False
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            x_cross = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_cross:
                inside = not inside
    return inside


@dataclass
class Visit:
    camera: str
    zone: str
    start_ts: float
    end_ts: float

    @property
    def duration(self) -> float:
        return self.end_ts - self.start_ts


@dataclass
class _ZoneState:
    name: str
    polygon: list[list[float]]
    candidate_start: float | None = None  # 구역에 들어온 시각 (아직 방문 확정 전)
    visit_start: float | None = None      # 방문이 확정된 경우 시작 시각
    last_inside: float | None = None      # 마지막으로 구역 안에서 보인 시각


class ZoneTracker:
    def __init__(self, camera: str, zones: list[dict], enter_seconds: float = 3, exit_seconds: float = 5):
        self.camera = camera
        self.enter_seconds = enter_seconds
        self.exit_seconds = exit_seconds
        self._zones = [_ZoneState(z["name"], z["polygon"]) for z in zones]

    @property
    def active_zones(self) -> list[str]:
        """지금 방문 중인 구역 이름들."""
        return [z.name for z in self._zones if z.visit_start is not None]

    def update(self, point: Point | None, ts: float) -> list[Visit]:
        """매 분석 프레임마다 호출합니다. 끝난 방문 목록을 돌려줍니다.

        point: 고양이 위치(비율 좌표). 고양이가 안 보이면 None.
        """
        finished: list[Visit] = []
        for z in self._zones:
            inside = point is not None and point_in_polygon(point[0], point[1], z.polygon)
            if inside:
                z.last_inside = ts
                if z.visit_start is None:
                    if z.candidate_start is None:
                        z.candidate_start = ts
                    elif ts - z.candidate_start >= self.enter_seconds:
                        z.visit_start = z.candidate_start
            else:
                if z.visit_start is None:
                    # 확정 전에 나가면 없던 일로. 단, 고양이가 '안 보이는' 것(탐지 실패)이
                    # exit_seconds 보다 짧으면 깜빡임으로 보고 기다립니다 (그릇 앞처럼 가려지기 쉬운 곳).
                    missed_briefly = (point is None and z.last_inside is not None
                                      and ts - z.last_inside < self.exit_seconds)
                    if not missed_briefly:
                        z.candidate_start = None
                elif z.last_inside is not None and ts - z.last_inside >= self.exit_seconds:
                    finished.append(self._close(z))
        return finished

    def flush(self) -> list[Visit]:
        """영상이 끝났을 때 진행 중인 방문을 마무리합니다."""
        return [self._close(z) for z in self._zones if z.visit_start is not None]

    def _close(self, z: _ZoneState) -> Visit:
        visit = Visit(self.camera, z.name, z.visit_start, z.last_inside)
        z.visit_start = z.candidate_start = z.last_inside = None
        return visit
