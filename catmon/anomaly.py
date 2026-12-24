"""이상 징후 판단 모듈.

핵심 아이디어: "평소의 나" 와 비교한다.
  지금 시간대(예: 오늘 18~20시)의 값을, 지난 며칠 같은 시간대(어제 18~20시, 그제 18~20시 ...)
  값들의 평균과 비교합니다. 고양이마다 생활 패턴이 달라서 고정된 기준보다 정확합니다.

규칙
  1. not_seen        : N시간 동안 고양이가 한 번도 안 보임 (학습 기간에도 동작)
  2. activity_low/high : 최근 몇 시간 활동량이 평소 대비 너무 적음/많음
  3. zone_*:<구역>   : 구역 방문 횟수가 평소 대비 너무 적음/많음/0회
판단에 필요한 데이터가 부족하면(카메라가 꺼져 있었음 등) 알림을 보내지 않고 넘어갑니다.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .storage import Storage

DAY = 86400
HOUR = 3600


@dataclass
class Finding:
    rule: str       # 알림 종류 (같은 종류는 쿨다운 적용)
    message: str    # 사용자에게 보낼 문장


class AnomalyChecker:
    def __init__(self, storage: Storage, cfg_anomaly: dict, zone_cameras: dict[str, str]):
        self.db = storage
        self.cfg = cfg_anomaly
        self.zone_cameras = zone_cameras  # 구역 → 카메라 (그 카메라가 켜져 있었는지 확인용)

    # ------------------------------------------------------------ 도우미
    def learning_remaining_days(self, now: float) -> float:
        first = self.db.first_record_ts()
        if first is None:
            return float(self.cfg["learning_days"])
        return max(0.0, self.cfg["learning_days"] - (now - first) / DAY)

    def _enough_coverage(self, t0: float, t1: float, camera: str | None = None) -> bool:
        need = (t1 - t0) / 60 * self.cfg["min_coverage"]
        return self.db.covered_minutes(t0, t1, camera) >= need

    def _baseline(self, now: float, window: float, value_fn: Callable[[float, float], float],
                  camera: str | None = None) -> float | None:
        """지난 며칠 같은 시간대 값들의 평균. 데이터가 부족하면 None."""
        values = []
        for d in range(1, self.cfg["baseline_days"] + 1):
            t1 = now - d * DAY
            t0 = t1 - window
            if self._enough_coverage(t0, t1, camera):
                values.append(value_fn(t0, t1))
        if len(values) < self.cfg["min_baseline_days"]:
            return None
        return sum(values) / len(values)

    # -------------------------------------------------------------- 규칙
    def check(self, now: float) -> list[Finding]:
        findings: list[Finding] = []
        findings += self._check_not_seen(now)
        if self.learning_remaining_days(now) > 0:
            return findings  # 학습 기간: '안 보임' 규칙만 동작
        findings += self._check_activity(now)
        for rule in self.cfg.get("zone_rules", []):
            findings += self._check_zone(now, rule)
        return findings

    def _check_not_seen(self, now: float) -> list[Finding]:
        hours = self.cfg["not_seen_hours"]
        last_seen = self.db.last_seen_ts(now)
        if last_seen is None:
            return []
        gap = now - (last_seen + 60)
        # 카메라가 꺼져 있어서 못 본 것이면 '안 보임'이 아니라 '카메라 끊김' 문제입니다.
        if gap >= hours * HOUR and self._enough_coverage(last_seen + 60, now):
            return [Finding("not_seen", f"🚨 고양이가 {gap / HOUR:.1f}시간 동안 카메라에 보이지 않았습니다. "
                                        "숨어 있거나 아플 수 있으니 확인해 주세요.")]
        return []

    def _check_activity(self, now: float) -> list[Finding]:
        c = self.cfg["activity"]
        window = c["window_hours"] * HOUR
        if not self._enough_coverage(now - window, now):
            return []
        current = self.db.movement_between(now - window, now)
        expected = self._baseline(now, window, self.db.movement_between)
        if expected is None or expected < c["min_expected"]:
            return []
        ratio = current / expected
        hrs = c["window_hours"]
        if ratio < c["low_ratio"]:
            return [Finding("activity_low", f"⚠️ 최근 {hrs}시간 활동량이 평소의 {ratio:.0%} 수준으로 크게 줄었습니다. "
                                            f"(현재 {current:.0f} / 평소 {expected:.0f})")]
        if ratio > c["high_ratio"]:
            return [Finding("activity_high", f"⚠️ 최근 {hrs}시간 활동량이 평소의 {ratio:.1f}배로 크게 늘었습니다. "
                                             f"(현재 {current:.0f} / 평소 {expected:.0f})")]
        return []

    def _check_zone(self, now: float, rule: dict) -> list[Finding]:
        zone = rule["zone"]
        camera = self.zone_cameras.get(zone)
        if camera is None:
            return []  # 아직 구역을 그리지 않음
        window = rule.get("window_hours", 24) * HOUR
        if not self._enough_coverage(now - window, now, camera):
            return []
        current = self.db.visit_count(zone, now - window, now)
        expected = self._baseline(now, window, lambda a, b: self.db.visit_count(zone, a, b), camera)
        if expected is None or expected < 1:
            return []
        hrs = rule.get("window_hours", 24)
        info = f"(최근 {hrs}시간 {current}회 / 평소 {expected:.1f}회)"
        if current == 0 and rule.get("alert_if_zero"):
            return [Finding(f"zone_zero:{zone}", f"🚨 '{zone}' 구역에 {hrs}시간 동안 한 번도 가지 않았습니다. {info}")]
        low, high = rule.get("low_ratio"), rule.get("high_ratio")
        if low is not None and current < expected * low:
            return [Finding(f"zone_low:{zone}", f"⚠️ '{zone}' 구역 방문이 평소보다 크게 줄었습니다. {info}")]
        # 횟수가 적을 때 1~2번 차이로 울리지 않도록 최소 2회 이상 차이가 나야 함
        if high is not None and current > expected * high and current - expected >= 2:
            return [Finding(f"zone_high:{zone}", f"⚠️ '{zone}' 구역 방문이 평소보다 크게 늘었습니다. {info}")]
        return []
