from datetime import date, timedelta

from app.domains.budget.engine import daily_bounds, period_overview, weekly_budget

MON = date(2026, 11, 30)  # a Monday


def test_on_track_week():
    b = weekly_budget(daily_target=1800, floor=1500, today=MON + timedelta(days=2), consumed={MON: 1800, MON + timedelta(days=1): 1800})
    assert b["weekly_target"] == 12600
    assert b["suggested_daily_target"] == 1800
    assert b["remaining_days"] == 5


def test_social_event_spreads_with_capped_cut():
    # 2,500 kcal on Monday; it's Tuesday now.
    b = weekly_budget(daily_target=1800, floor=1500, today=MON + timedelta(days=1), consumed={MON: 2500}, social={MON})
    low, _ = daily_bounds(1800, 1500)
    assert b["suggested_daily_target"] < 1800
    assert b["suggested_daily_target"] >= low  # never below the safety bound
    assert 1800 - b["suggested_daily_target"] <= 300
    assert b["days"][0]["social_event"] is True


def test_huge_overage_is_absorbed_not_punished():
    b = weekly_budget(daily_target=1800, floor=1500, today=MON + timedelta(days=5), consumed={MON + timedelta(days=i): 3500 for i in range(5)})
    low, _ = daily_bounds(1800, 1500)
    assert b["suggested_daily_target"] == low
    assert b["unallocated_kcal"] < 0
    assert "isn't worth chasing" in b["message"]


def test_unlogged_past_days_assumed_on_target():
    b = weekly_budget(daily_target=2000, floor=1500, today=MON + timedelta(days=3), consumed={})
    assert b["suggested_daily_target"] == 2000
    assert b["days"][0]["status"] == "assumed_on_target"


def test_planned_event_reduces_other_days_modestly():
    b = weekly_budget(daily_target=2000, floor=1500, today=MON, consumed={}, planned={MON + timedelta(days=5): 3000})
    assert b["remaining_days"] == 6
    assert 1830 <= b["suggested_daily_target"] < 2000


def test_period_overview():
    o = period_overview(start=MON, end=MON + timedelta(days=6), daily_target=1800, tdee=2300,
                        consumed={MON: 1800, MON + timedelta(days=1): 2500}, social={MON + timedelta(days=1)})
    assert o["logged_days"] == 2
    assert o["average_intake"] == 2150
    assert o["estimated_total_balance"] == (1800 - 2300) + (2500 - 2300)
    assert o["social_events"] == 1
