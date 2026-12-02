"""Read-side aggregations: dashboard, reports, trends, plateau insights. Also the data source for AI coach tools."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.budget.engine import week_start
from app.domains.metrics.models import BodyMetric, DailyActivity, WaterLog
from app.domains.nutrition.service import daily_totals
from app.domains.profile import calculations as calc
from app.domains.profile.models import Profile
from app.domains.profile.service import fitness_summary, get_profile, targets_for
from app.domains.training import calc as tcalc
from app.domains.training.models import (
    CardioLog,
    Exercise,
    SetLog,
    WorkoutPlan,
    WorkoutSession,
)


def moving_average(points: list[tuple[date, float]], window_days: int = 7) -> list[dict]:
    """Trailing average over calendar days — smooths daily water-weight noise."""
    out = []
    for i, (d, _) in enumerate(points):
        window = [w for dd, w in points[: i + 1] if (d - dd).days < window_days]
        out.append({"day": d, "trend": round(sum(window) / len(window), 2)})
    return out


async def weight_series(db: AsyncSession, user_id: int, start: date, end: date) -> list[tuple[date, float]]:
    rows = await db.execute(
        select(BodyMetric.measured_on, BodyMetric.weight_kg)
        .where(BodyMetric.user_id == user_id, BodyMetric.weight_kg.is_not(None), BodyMetric.measured_on.between(start, end))
        .order_by(BodyMetric.measured_on)
    )
    return [(d, w) for d, w in rows]


async def weight_trend(db: AsyncSession, user_id: int, days: int = 28) -> dict:
    end = date.today()
    pts = await weight_series(db, user_id, end - timedelta(days=days), end)
    trend = moving_average(pts)
    if len(trend) >= 2 and (trend[-1]["day"] - trend[0]["day"]).days >= 7:
        span = (trend[-1]["day"] - trend[0]["day"]).days
        change = trend[-1]["trend"] - trend[0]["trend"]
        weekly = round(change / span * 7, 2)
    else:
        change, weekly = None, None
    return {
        "days": days, "entries": [{"day": d, "weight_kg": w} for d, w in pts], "trend": trend,
        "trend_change_kg": round(change, 2) if change is not None else None, "kg_per_week": weekly,
        "enough_data": weekly is not None,
    }


async def strength_progress(db: AsyncSession, user_id: int, start: date, end: date, top: int = 5) -> list[dict]:
    rows = (
        await db.execute(
            select(SetLog.exercise_id, Exercise.name, WorkoutSession.performed_on, SetLog.weight_kg, SetLog.reps)
            .join(WorkoutSession, SetLog.session_id == WorkoutSession.id)
            .join(Exercise, Exercise.id == SetLog.exercise_id)
            .where(WorkoutSession.user_id == user_id, WorkoutSession.performed_on.between(start, end))
        )
    ).all()
    per_ex: dict[int, dict] = defaultdict(lambda: {"name": "", "days": defaultdict(float), "sets": 0})
    for ex_id, name, day, w, r in rows:
        e = per_ex[ex_id]
        e["name"] = name
        e["sets"] += 1
        e["days"][day] = max(e["days"][day], tcalc.epley_1rm(w, r) if w > 0 else r)
    out = []
    for ex_id, e in sorted(per_ex.items(), key=lambda kv: -kv[1]["sets"])[:top]:
        days = sorted(e["days"].items())
        first, last = days[0][1], days[-1][1]
        out.append({
            "exercise_id": ex_id, "exercise_name": e["name"], "sessions": len(days), "first": round(first, 1), "last": round(last, 1),
            "change_pct": round((last - first) / first * 100, 1) if first else None,
            "metric": "estimated 1RM (kg)" if any(w > 0 for i, n, d, w, r in rows if i == ex_id) else "reps",
        })
    return out


async def period_report(db: AsyncSession, user_id: int, start: date, end: date) -> dict:
    profile = await get_profile(db, user_id)
    t = targets_for(profile)
    n_days = (end - start).days + 1
    weights = await weight_series(db, user_id, start, end)
    totals = await daily_totals(db, user_id, start, end)
    logged = len(totals)

    sessions = (
        await db.execute(
            select(func.count(WorkoutSession.id), func.coalesce(func.sum(WorkoutSession.duration_min), 0))
            .where(WorkoutSession.user_id == user_id, WorkoutSession.performed_on.between(start, end))
        )
    ).one()
    planned = await db.scalar(select(WorkoutPlan).where(WorkoutPlan.user_id == user_id, WorkoutPlan.status == "active"))
    per_week = sum(1 for d in planned.days if d.exercises) if planned else profile.workout_days_per_week
    planned_sessions = max(1, round(per_week * n_days / 7))

    cardio = (
        await db.execute(
            select(func.count(CardioLog.id), func.coalesce(func.sum(CardioLog.duration_min), 0),
                   func.coalesce(func.sum(CardioLog.distance_km), 0), func.coalesce(func.sum(CardioLog.kcal_estimated), 0))
            .where(CardioLog.user_id == user_id, CardioLog.performed_on.between(start, end))
        )
    ).one()
    steps = list(await db.scalars(select(DailyActivity.steps).where(DailyActivity.user_id == user_id, DailyActivity.day.between(start, end))))

    w_start, w_end = (weights[0][1], weights[-1][1]) if weights else (None, None)
    sex = calc.Sex(profile.sex) if profile.sex else None

    def bf(w):
        r = calc.body_fat_estimate(height_cm=profile.height_cm, weight_kg=w, age=profile.age, sex=sex, waist_cm=None) if w else None
        return r["percent"] if r else None

    goal_pct = None
    first_ever = await db.scalar(select(BodyMetric.weight_kg).where(BodyMetric.user_id == user_id, BodyMetric.weight_kg.is_not(None)).order_by(BodyMetric.measured_on).limit(1))
    if profile.target_weight_kg and first_ever and abs(first_ever - profile.target_weight_kg) > 0.1:
        goal_pct = round(max(0.0, min(100.0, (first_ever - profile.weight_kg) / (first_ever - profile.target_weight_kg) * 100)), 1)

    return {
        "start": start, "end": end, "days": n_days,
        "weight": {"start": w_start, "end": w_end, "change_kg": round(w_end - w_start, 2) if weights else None, "entries": len(weights)},
        "body_fat_estimate": {"start": bf(w_start), "end": bf(w_end), "note": "Estimated from BMI; changes under ~1 point are noise."},
        "nutrition": {
            "logged_days": logged,
            "avg_kcal": round(sum(v["kcal"] for v in totals.values()) / logged) if logged else None,
            "avg_protein_g": round(sum(v["protein"] for v in totals.values()) / logged) if logged else None,
            "kcal_target": t.calorie_target, "protein_target": t.protein_g,
            "days_on_target": sum(1 for v in totals.values() if abs(v["kcal"] - t.calorie_target) <= t.calorie_target * 0.1),
        },
        "training": {
            "sessions": sessions[0], "minutes": int(sessions[1]), "planned_sessions": planned_sessions,
            "consistency_pct": round(min(100, sessions[0] / planned_sessions * 100)),
            "strength": await strength_progress(db, user_id, start, end),
        },
        "cardio": {"sessions": cardio[0], "minutes": round(cardio[1]), "distance_km": round(cardio[2], 1), "kcal_estimated": round(cardio[3])},
        "steps": {"days_logged": len(steps), "avg": round(sum(steps) / len(steps)) if steps else None},
        "goal_completion_pct": goal_pct,
    }


async def plateau_insights(db: AsyncSession, user_id: int) -> dict:
    """Deterministic reasons a scale weight may be flat for ~2 weeks (used by the coach and analytics)."""
    profile = await get_profile(db, user_id)
    t = targets_for(profile)
    trend = await weight_trend(db, user_id, 21)
    end = date.today()
    totals = await daily_totals(db, user_id, end - timedelta(days=13), end)
    reasons, actions = [], []
    if len(trend["entries"]) < 6:
        reasons.append(f"Only {len(trend['entries'])} weigh-ins in 3 weeks. Too few to tell a real plateau from normal day-to-day swings of 1-2 kg.")
        actions.append("Weigh in most mornings, after the bathroom and before eating, and judge the 7-day average.")
    logged = len(totals)
    if logged < 10:
        reasons.append(f"Food was logged on {logged} of the last 14 days. Unlogged days often hide extra calories.")
        actions.append("Log every day for the next two weeks, including oils, drinks and snacks.")
    if logged:
        avg = sum(v["kcal"] for v in totals.values()) / logged
        if avg > t.calorie_target * 1.05:
            reasons.append(f"Logged intake averages {round(avg)} kcal, above your {t.calorie_target} kcal target.")
        social = sum(1 for v in totals.values() if v["social"])
        if social >= 2:
            reasons.append(f"{social} social or event days in two weeks add up.")
    if profile.goal in ("fat_loss", "weight_loss"):
        reasons.append("When you start or increase lifting, extra water and glycogen in your muscles can mask fat loss for 2-4 weeks.")
        actions.append("Track your waist measurement weekly. It often drops while the scale stalls.")
    if trend["kg_per_week"] is not None and profile.goal in ("fat_loss", "weight_loss") and trend["kg_per_week"] > -0.1:
        actions.append("If you've logged accurately for 3+ weeks with no trend change, reduce intake by about 100-150 kcal a day or add 2,000 daily steps. Don't make bigger cuts.")
    return {"weight_trend_kg_per_week": trend["kg_per_week"], "reasons": reasons, "actions": actions}


async def dashboard(db: AsyncSession, user_id: int, today: date) -> dict:
    profile: Profile = await get_profile(db, user_id)
    summary = fitness_summary(profile)
    t = summary["targets"]
    day_totals = (await daily_totals(db, user_id, today, today)).get(today, {"kcal": 0, "protein": 0, "carbs": 0, "fat": 0, "fiber": 0})
    water = await db.scalar(select(WaterLog.ml).where(WaterLog.user_id == user_id, WaterLog.logged_on == today)) or 0
    steps_row = await db.scalar(select(DailyActivity).where(DailyActivity.user_id == user_id, DailyActivity.day == today))
    sessions_today = list(await db.scalars(select(WorkoutSession).where(WorkoutSession.user_id == user_id, WorkoutSession.performed_on == today)))
    cardio_today = list(await db.scalars(select(CardioLog).where(CardioLog.user_id == user_id, CardioLog.performed_on == today)))
    steps = steps_row.steps if steps_row else 0
    step_kcal = round(steps * 0.04 * profile.weight_kg / 70)  # ~0.04 kcal/step at 70 kg (rough)

    # 14-day intake vs target, 8-week weekly balance, 8-week workout consistency
    start14 = today - timedelta(days=13)
    totals14 = await daily_totals(db, user_id, start14, today)
    intake = [{"day": start14 + timedelta(days=i), "kcal": totals14.get(start14 + timedelta(days=i), {}).get("kcal"), "target": t["calorie_target"]} for i in range(14)]
    w0 = week_start(today) - timedelta(weeks=7)
    totals8w = await daily_totals(db, user_id, w0, today)
    weekly = []
    sess_rows = (await db.execute(select(WorkoutSession.performed_on).where(WorkoutSession.user_id == user_id, WorkoutSession.performed_on >= w0))).scalars().all()
    plan = await db.scalar(select(WorkoutPlan).where(WorkoutPlan.user_id == user_id, WorkoutPlan.status == "active"))
    planned_per_week = sum(1 for d in plan.days if d.exercises) if plan else profile.workout_days_per_week
    for k in range(8):
        ws = w0 + timedelta(weeks=k)
        # Completed days only: today's partial intake would look like a huge deficit.
        days = [ws + timedelta(days=i) for i in range(7) if ws + timedelta(days=i) < today]
        logged = [totals8w[d]["kcal"] for d in days if d in totals8w]
        weekly.append({
            "week_start": ws, "logged_days": len(logged),
            "avg_balance_vs_maintenance": round(sum(logged) / len(logged) - t["tdee"]) if logged else None,
            "workouts": sum(1 for s in sess_rows if ws <= s < ws + timedelta(days=7)), "planned": planned_per_week,
        })

    measurements = list(await db.scalars(
        select(BodyMetric).where(BodyMetric.user_id == user_id, BodyMetric.measured_on >= today - timedelta(days=90)).order_by(BodyMetric.measured_on)
    ))

    def first_last(attr):
        vals = [getattr(m, attr) for m in measurements if getattr(m, attr) is not None]
        return {"first": vals[0], "last": vals[-1], "change": round(vals[-1] - vals[0], 1)} if len(vals) >= 2 else None

    return {
        "today": today,
        "profile": {"name_goal": profile.goal, "weight_kg": profile.weight_kg, "target_weight_kg": profile.target_weight_kg},
        "summary": summary,
        "nutrition_today": {**{k: round(v, 1) for k, v in day_totals.items() if k != "social"}, "target": t["calorie_target"],
                            "remaining": round(t["calorie_target"] - day_totals["kcal"]), "balance_vs_target": round(day_totals["kcal"] - t["calorie_target"])},
        "water": {"ml": water, "target_ml": t["water_ml"]},
        "activity_today": {
            "steps": steps, "steps_source": steps_row.source if steps_row else None,
            "workout_minutes": sum(s.duration_min for s in sessions_today),
            "cardio_minutes": round(sum(c.duration_min for c in cardio_today)),
            "burned": {
                "exercise_kcal_estimated": round(sum(s.kcal_estimated for s in sessions_today) + sum(c.kcal_estimated for c in cardio_today)),
                "steps_kcal_estimated": step_kcal,
                "measured": None,
                "note": "Estimated from activity type, duration and body weight. No wearable data is connected, so nothing is measured.",
            },
            "strength_sets_today": sum(len(s.sets) for s in sessions_today),
        },
        "charts": {
            "weight": (await weight_trend(db, user_id, 90)),
            "intake_vs_target": intake,
            "weekly": weekly,
        },
        "measurement_changes_90d": {k: first_last(k) for k in ("weight_kg", "waist_cm", "chest_cm", "hips_cm", "arm_cm", "thigh_cm")},
        "recent_strength": await strength_progress(db, user_id, today - timedelta(days=56), today, top=4),
    }
