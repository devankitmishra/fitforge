"""Flexible calorie budgeting (pure functions).

Rules that keep this sustainable rather than punitive:
- A remaining day is never cut by more than min(15% of target, 300 kcal), and never below the safety floor.
- A remaining day is never raised by more than min(10% of target, 200 kcal).
- Anything that can't be redistributed within those limits is simply absorbed: one big
  day barely moves a weekly average, and the message says so instead of demanding payback.
- Past days with no logs are assumed to be on target (and flagged), not treated as zero.
"""

from __future__ import annotations

from datetime import date, timedelta

MAX_CUT_PCT, MAX_CUT_KCAL = 0.15, 300
MAX_RAISE_PCT, MAX_RAISE_KCAL = 0.10, 200


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def daily_bounds(target: int, floor: int) -> tuple[int, int]:
    low = max(floor, target - min(round(target * MAX_CUT_PCT), MAX_CUT_KCAL))
    high = target + min(round(target * MAX_RAISE_PCT), MAX_RAISE_KCAL)
    return low, high


def weekly_budget(
    *,
    daily_target: int,
    floor: int,
    today: date,
    consumed: dict[date, float],
    social: set[date] | None = None,
    planned: dict[date, float] | None = None,
) -> dict:
    """consumed: actual kcal per logged day. planned: kcal the user expects on a future day (event planning)."""
    social = social or set()
    planned = planned or {}
    start = week_start(today)
    days = [start + timedelta(days=i) for i in range(7)]
    weekly_target = daily_target * 7
    low, high = daily_bounds(daily_target, floor)

    spent = 0.0
    rows = []
    flexible: list[date] = []
    for d in days:
        if d < today:
            logged = d in consumed
            kcal = consumed.get(d, daily_target)
            spent += kcal
            rows.append({"day": d, "status": "logged" if logged else "assumed_on_target", "consumed": round(kcal), "target": daily_target})
        elif d in planned:
            spent += planned[d]
            rows.append({"day": d, "status": "planned_event", "consumed": round(planned[d]), "target": daily_target})
        else:
            flexible.append(d)
            rows.append({"day": d, "status": "today" if d == today else "upcoming", "consumed": round(consumed.get(d, 0)), "target": daily_target})

    remaining = weekly_target - spent
    ideal = remaining / len(flexible) if flexible else 0
    suggested = min(max(ideal, low), high) if flexible else 0
    suggested = int(round(suggested / 10) * 10)
    absorbed = round(remaining - suggested * len(flexible)) if flexible else round(remaining)

    for r in rows:
        if r["day"] in flexible:
            r["suggested_target"] = suggested
        r["social_event"] = r["day"] in social or r["status"] == "planned_event"

    over = -absorbed if absorbed < 0 else 0
    if not flexible:
        message = "The week is complete."
    elif suggested < daily_target:
        message = (
            f"You're {round(weekly_target - remaining - daily_target * (7 - len(flexible)))} kcal over your budget so far. "
            f"Aim for about {suggested} kcal on the remaining {len(flexible)} day(s)."
        )
        if over > 0:
            message += f" The other ~{over} kcal isn't worth chasing: one high day barely moves your weekly trend, so carry on as normal."
    elif suggested > daily_target:
        message = f"You have room in your budget: up to about {suggested} kcal on the remaining day(s) still keeps you on track."
    else:
        message = "You're on track. Keep to your daily target."

    return {
        "week_start": start,
        "daily_target": daily_target,
        "weekly_target": weekly_target,
        "spent_or_committed": round(spent),
        "remaining": round(remaining),
        "remaining_days": len(flexible),
        "suggested_daily_target": suggested,
        "safety_floor": low,
        "unallocated_kcal": absorbed,
        "message": message,
        "days": rows,
    }


def period_overview(*, start: date, end: date, daily_target: int, tdee: int, consumed: dict[date, float], social: set[date]) -> dict:
    """Calorie history for any period (monthly view). Balance is intake vs estimated maintenance."""
    days = []
    d = start
    while d <= end:
        if d in consumed:
            kcal = consumed[d]
            days.append({
                "day": d, "consumed": round(kcal), "target": daily_target,
                "vs_target": round(kcal - daily_target), "balance_vs_maintenance": round(kcal - tdee),
                "social_event": d in social,
            })
        d += timedelta(days=1)
    logged = len(days)
    total = sum(x["consumed"] for x in days)
    return {
        "start": start, "end": end, "logged_days": logged,
        "total_days": (end - start).days + 1,
        "average_intake": round(total / logged) if logged else None,
        "total_vs_target": sum(x["vs_target"] for x in days),
        "estimated_total_balance": sum(x["balance_vs_maintenance"] for x in days),
        "estimated_weight_effect_kg": round(sum(x["balance_vs_maintenance"] for x in days) / 7700, 2),
        "days_within_10pct": sum(1 for x in days if abs(x["vs_target"]) <= daily_target * 0.10),
        "social_events": sum(1 for x in days if x["social_event"]),
        "days": days,
    }
