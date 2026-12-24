"""하루 요약 보고서: 글 요약 + 시간대별 활동량 그래프(PNG)."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

from .storage import Storage

DAY = 86400


def day_range(day: date) -> tuple[float, float]:
    start = datetime(day.year, day.month, day.day).timestamp()
    return start, start + DAY


def hourly_movement(db: Storage, day: date) -> list[float]:
    t0, _ = day_range(day)
    return [db.movement_between(t0 + h * 3600, t0 + (h + 1) * 3600) for h in range(24)]


def daily_summary(db: Storage, day: date, zone_names: list[str], baseline_days: int = 7) -> dict:
    t0, t1 = day_range(day)
    # 오늘이 아직 안 끝났으면 '지금까지' 만 보고, 과거 날짜도 같은 시간대까지만 비교합니다.
    last = db.last_record_ts()
    if last is not None and t0 <= last < t1:
        t1 = last + 60
    span = t1 - t0
    prev = [day - timedelta(days=d) for d in range(1, baseline_days + 1)]
    prev = [p for p in prev if db.covered_minutes(*day_range(p)) > 0]  # 기록이 있는 날만

    def avg(fn):
        if not prev:
            return None
        return sum(fn(day_range(p)[0], day_range(p)[0] + span) for p in prev) / len(prev)

    zones = {}
    for z in zone_names:
        count, seconds = db.visit_stats(z, t0, t1)
        zones[z] = {"count": count, "minutes": seconds / 60,
                    "avg_count": avg(lambda a, b, z=z: db.visit_count(z, a, b))}
    return {
        "day": day,
        "covered_hours": db.covered_minutes(t0, t1) / 60,
        "movement": db.movement_between(t0, t1),
        "avg_movement": avg(db.movement_between),
        "baseline_days": len(prev),
        "zones": zones,
        "alerts": db.recent_alerts(t0)[:20],
    }


def format_summary(s: dict) -> str:
    lines = [f"📊 {s['day']:%Y-%m-%d} 하루 요약 (기록 {s['covered_hours']:.1f}시간)"]
    if s["avg_movement"]:
        lines.append(f"• 활동량: {s['movement']:.0f} (평소 {s['avg_movement']:.0f}, "
                     f"{s['movement'] / s['avg_movement']:.0%})")
    else:
        lines.append(f"• 활동량: {s['movement']:.0f} (비교할 과거 기록 없음)")
    for name, z in s["zones"].items():
        avg = f", 평소 {z['avg_count']:.1f}회" if z["avg_count"] is not None else ""
        lines.append(f"• {name}: {z['count']}회, 총 {z['minutes']:.0f}분{avg}")
    sent = [a for a in s["alerts"] if a[3] in ("sent", "console")]
    lines.append(f"• 오늘 알림: {len(sent)}건")
    return "\n".join(lines)


def render_chart(db: Storage, day: date, out_path: Path, baseline_days: int = 7) -> Path | None:
    """오늘 시간대별 활동량(막대)과 지난 며칠 평균(선)을 그립니다. matplotlib 이 없으면 None."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None

    today = hourly_movement(db, day)
    prev = [day - timedelta(days=d) for d in range(1, baseline_days + 1)]
    prev = [p for p in prev if db.covered_minutes(*day_range(p)) > 0]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.bar(range(24), today, color="#4C78A8", label=f"{day:%m/%d}")
    if prev:
        rows = [hourly_movement(db, p) for p in prev]
        avg = [sum(r[h] for r in rows) / len(rows) for h in range(24)]
        ax.plot(range(24), avg, color="#E45756", marker="o", linewidth=2,
                label=f"avg of last {len(prev)} days")
    ax.set_xticks(range(24))
    ax.set_xlabel("hour")
    ax.set_ylabel("activity (% of frame diagonal)")
    ax.set_title(f"Hourly activity {day:%Y-%m-%d}")
    ax.legend()
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=110)
    plt.close(fig)
    return out_path
