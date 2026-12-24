"""핵심 로직 테스트 (카메라·YOLO 없이 실행됨).  실행:  python -m unittest -v"""
import os
import time
import unittest
from datetime import datetime

from catmon.activity import ActivityMeter, MinuteAggregator, box_point
from catmon.alerts import AlertManager
from catmon.anomaly import AnomalyChecker, Finding
from catmon.config import DEFAULTS, deep_merge, expand_vars
from catmon.storage import Storage
from catmon.synthetic import VISITS, generate
from catmon.zones import ZoneTracker, point_in_polygon

SQUARE = [[0.4, 0.4], [0.6, 0.4], [0.6, 0.6], [0.4, 0.6]]
# 테스트 결과가 매번 같도록 기준 시각을 고정 (2027-01-20 20:00)
END = datetime(2027, 1, 20, 20, 0).timestamp()


class ZoneTests(unittest.TestCase):
    def test_point_in_polygon(self):
        self.assertTrue(point_in_polygon(0.5, 0.5, SQUARE))
        self.assertFalse(point_in_polygon(0.1, 0.5, SQUARE))
        self.assertFalse(point_in_polygon(0.5, 0.9, SQUARE))

    def test_short_pass_is_not_a_visit(self):
        t = ZoneTracker("cam", [{"name": "bowl", "polygon": SQUARE}], enter_seconds=3, exit_seconds=5)
        t.update((0.5, 0.5), 0)
        t.update((0.5, 0.5), 1)       # 1초만 머묾
        for ts in range(2, 20):
            self.assertEqual(t.update((0.1, 0.1), ts), [])
        self.assertEqual(t.flush(), [])

    def test_flickering_detection_still_counts_visit(self):
        t = ZoneTracker("cam", [{"name": "bowl", "polygon": SQUARE}], enter_seconds=3, exit_seconds=5)
        for ts in range(0, 12):                  # 탐지가 한 프레임 걸러 실패해도 방문
            t.update((0.5, 0.5) if ts % 2 == 0 else None, ts)
        self.assertEqual(t.active_zones, ["bowl"])

    def test_short_pass_with_miss_is_not_a_visit(self):
        t = ZoneTracker("cam", [{"name": "bowl", "polygon": SQUARE}], enter_seconds=3, exit_seconds=5)
        t.update((0.5, 0.5), 0)
        t.update(None, 1)
        t.update((0.9, 0.9), 2)                  # 구역 밖에서 보임 → 초기화
        t.update((0.5, 0.5), 3)
        self.assertEqual(t.active_zones, [])

    def test_visit_counted_with_hysteresis(self):
        t = ZoneTracker("cam", [{"name": "bowl", "polygon": SQUARE}], enter_seconds=3, exit_seconds=5)
        finished = []
        for ts in range(0, 10):                  # 10초 머묾
            finished += t.update((0.5, 0.5), ts)
        finished += t.update(None, 10)           # 잠깐 안 보임 (탐지 실패)
        finished += t.update((0.5, 0.5), 11)     # 다시 보임 → 같은 방문
        for ts in range(12, 25):
            finished += t.update((0.9, 0.9), ts)
        self.assertEqual(len(finished), 1)
        self.assertEqual(finished[0].zone, "bowl")
        self.assertEqual(finished[0].start_ts, 0)
        self.assertEqual(finished[0].end_ts, 11)


class ActivityTests(unittest.TestCase):
    def test_box_point(self):
        self.assertEqual(box_point((100, 100, 300, 200), 1000, 400), (0.2, 0.5))
        self.assertEqual(box_point((100, 100, 300, 200), 1000, 400, "center"), (0.2, 0.375))

    def test_movement_ignores_jitter_and_gaps(self):
        m = ActivityMeter(300, 400, min_move_pct=0.5)   # 대각선 500px
        self.assertEqual(m.update((0, 0, 10, 10), 0.0), 0.0)
        self.assertEqual(m.update((1, 0, 11, 10), 0.5), 0.0)      # 1px = 0.2% → 잡음
        self.assertAlmostEqual(m.update((51, 0, 61, 10), 1.0), 10.0)  # 50px = 10%
        self.assertEqual(m.update((200, 0, 210, 10), 10.0), 0.0)  # 시간 간격이 너무 큼

    def test_minute_aggregator(self):
        a = MinuteAggregator()
        self.assertEqual(a.add(60, True, 1.0), [])
        self.assertEqual(a.add(90, False, 0.0), [])
        self.assertEqual(a.add(121, True, 2.0), [(60, 2, 1, 1.0)])
        self.assertEqual(a.flush(), [(120, 1, 1, 2.0)])


class ConfigTests(unittest.TestCase):
    def test_expand_and_merge(self):
        os.environ["CATMON_TEST_PW"] = "secret"
        self.assertEqual(expand_vars({"a": ["rtsp://u:${CATMON_TEST_PW}@x"]}), {"a": ["rtsp://u:secret@x"]})
        merged = deep_merge(DEFAULTS, {"detection": {"sample_fps": 5}})
        self.assertEqual(merged["detection"]["sample_fps"], 5)
        self.assertEqual(merged["detection"]["target_class"], "cat")
        self.assertEqual(DEFAULTS["detection"]["sample_fps"], 2)  # 원본은 그대로


def _cfg():
    import copy
    a = copy.deepcopy(DEFAULTS["anomaly"])
    a["zone_rules"] = [
        {"zone": "litter_box", "window_hours": 24, "low_ratio": 0.3, "high_ratio": 2.0, "alert_if_zero": True},
        {"zone": "food_bowl", "window_hours": 24, "low_ratio": 0.4},
        {"zone": "water_bowl", "window_hours": 24, "low_ratio": 0.3, "high_ratio": 2.5},
    ]
    return a


ZONE_CAMS = {z: cam for z, (_, cam) in VISITS.items()}


class AnomalyTests(unittest.TestCase):
    def _db(self):
        db = Storage(":memory:")
        self.addCleanup(db.close)
        return db

    def _checker(self, sick, days=14):
        db = self._db()
        generate(db, END, days=days, sick_last_day=sick)
        return db, AnomalyChecker(db, _cfg(), ZONE_CAMS)

    def test_healthy_cat_has_no_alerts(self):
        _, c = self._checker(sick=False)
        self.assertEqual(c.check(END), [])

    def test_sick_cat_triggers_alerts(self):
        _, c = self._checker(sick=True)
        rules = {f.rule for f in c.check(END)}
        self.assertIn("activity_low", rules)
        self.assertIn("zone_high:litter_box", rules)
        self.assertIn("zone_high:water_bowl", rules)
        self.assertIn("zone_low:food_bowl", rules)

    def test_learning_period_blocks_alerts(self):
        _, c = self._checker(sick=True, days=5)   # 7일 학습 기간 안
        self.assertGreater(c.learning_remaining_days(END), 0)
        self.assertEqual(c.check(END), [])

    def test_not_seen(self):
        db = self._db()
        start = int(END) - 10 * 3600
        rows = []
        for t in range(start, int(END), 60):
            present = 100 if t < start + 2 * 3600 else 0   # 처음 2시간만 보이고 8시간 안 보임
            rows.append(("living_room", t, 120, present, 0.0))
        db.add_minutes_bulk(rows)
        c = AnomalyChecker(db, _cfg(), ZONE_CAMS)
        self.assertEqual([f.rule for f in c.check(END)], ["not_seen"])

    def test_not_seen_ignored_when_camera_was_off(self):
        db = self._db()
        db.add_minute("living_room", int(END) - 10 * 3600, 120, 100, 0.0)  # 그 뒤로 기록 없음 = 카메라 꺼짐
        c = AnomalyChecker(db, _cfg(), ZONE_CAMS)
        self.assertEqual(c.check(END), [])


class FakeNotifier:
    enabled = True

    def __init__(self):
        self.messages = []

    def send_message(self, text):
        self.messages.append(text)
        return True

    def send_photo(self, jpeg, caption):
        self.messages.append(caption)
        return True


class AlertTests(unittest.TestCase):
    def test_cooldown_and_daily_limit(self):
        db = Storage(":memory:")
        self.addCleanup(db.close)
        n = FakeNotifier()
        cfg = dict(DEFAULTS["alerts"], max_alerts_per_day=2, rule_cooldown_hours=6)
        m = AlertManager(db, n, cfg)
        now = END
        self.assertEqual(len(m.handle([Finding("a", "A")], now)), 1)
        self.assertEqual(len(m.handle([Finding("a", "A")], now + 600)), 0)   # 쿨다운
        self.assertEqual(len(m.handle([Finding("b", "B")], now + 700)), 1)
        self.assertEqual(len(m.handle([Finding("c", "C")], now + 800)), 0)   # 하루 2회 초과
        self.assertEqual(len(n.messages), 2)
        statuses = [r[3] for r in db.recent_alerts(now - 1)]
        self.assertEqual(statuses, ["sent", "sent", "suppressed"])


if __name__ == "__main__":
    unittest.main()
