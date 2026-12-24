"""가짜(합성) 데이터 생성기.

이상 감지는 최소 며칠 치 기록이 있어야 동작합니다. 카메라를 설치하기 전에도
'14일 동안 기록이 쌓였고, 마지막 날 고양이가 아팠다' 는 상황을 만들어
알림 → 텔레그램 → 보고서 전체 흐름을 바로 확인할 수 있게 해줍니다.
"""
from __future__ import annotations

import random
from datetime import datetime

from .storage import Storage

DAY = 86400

# 시간대별 '활발하게 움직일 확률'. 고양이는 새벽·저녁에 활발합니다(박명박모성).
ACTIVE_PROB = [0.10, 0.08, 0.08, 0.10, 0.25, 0.50, 0.55, 0.45, 0.25, 0.12, 0.10, 0.10,
               0.10, 0.10, 0.12, 0.15, 0.20, 0.30, 0.50, 0.55, 0.50, 0.35, 0.20, 0.12]
# 하루 평균 방문 횟수와 그 구역을 보는 카메라
VISITS = {"food_bowl": (6, "living_room"), "water_bowl": (8, "living_room"), "litter_box": (4, "litter_room")}


def generate(db: Storage, end_ts: float, days: int = 14, seed: int = 42, sick_last_day: bool = True) -> dict:
    """end_ts 직전 days 일치 데이터를 만듭니다. sick_last_day 면 마지막 24시간에 이상 징후를 넣습니다."""
    rng = random.Random(seed)
    end_ts = int(end_ts // 60 * 60)
    start = end_ts - days * DAY
    sick_from = end_ts - DAY if sick_last_day else None
    rows = []
    for t in range(start, end_ts, 60):
        hour = datetime.fromtimestamp(t).hour
        p = ACTIVE_PROB[hour]
        if sick_from is not None and t >= end_ts - 6 * 3600:
            p *= 0.05  # 마지막 6시간: 거의 움직이지 않음
        active = rng.random() < p
        if active:
            movement = rng.uniform(15, 60)
        else:  # 쉬는 중에도 가끔 자세를 바꾸는 작은 움직임
            movement = rng.uniform(0.5, 1.5) if rng.random() < 0.3 else 0.0
        present = rng.randint(80, 120) if rng.random() < 0.9 else 0
        rows.append(("living_room", t, 120, present, movement if present else 0.0))
        rows.append(("litter_room", t, 120, 0, 0.0))
    db.add_minutes_bulk(rows)

    counts = {}
    for zone, (per_day, cam) in VISITS.items():
        n_total = 0
        for d in range(days):
            day_start = start + d * DAY
            n = max(0, round(rng.gauss(per_day, 1.0)))
            if sick_from is not None and day_start >= sick_from:
                n = {"litter_box": per_day * 3, "water_bowl": per_day * 3, "food_bowl": 1}[zone]
            for _ in range(n):
                s = day_start + rng.uniform(0, DAY - 600)
                db.add_visit(cam, zone, s, s + rng.uniform(20, 180))
            n_total += n
        counts[zone] = n_total
    return {"start": start, "end": end_ts, "minutes": len(rows) // 2, "visits": counts}
