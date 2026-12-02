"""AI fitness coach: tool calling over the user's own data.

The model never sees raw tables. It calls narrow, read-only tools that return
numbers already computed by the backend, so its answers are grounded in the
user's actual logs. In mock mode a small intent router calls the same tools and
answers from templates, so the feature works without an API key.
"""

from __future__ import annotations

import re
import time
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.redis import hit_daily_limit
from app.domains.ai.gateway import get_llm, record_call
from app.domains.ai.models import CoachMessage
from app.domains.analytics import service as analytics
from app.domains.budget.router import _week
from app.domains.nutrition import meal_planner as mp
from app.domains.nutrition.plans_service import food_pool
from app.domains.nutrition.service import daily_totals
from app.domains.profile.service import fitness_summary, get_profile
from app.domains.training.models import Exercise, WorkoutPlan, WorkoutSession
from app.domains.training.plans import available

SYSTEM = """You are FitForge Coach, a friendly, practical fitness and nutrition assistant inside a tracking app.
Rules:
- ALWAYS call tools to get the user's real data before answering questions about their progress, intake, budget, workouts or plan. Never guess numbers.
- Only state numbers that come from tool results. Calorie and body-fat figures are estimates; say so when it matters.
- Recommend foods only from the user's available foods (use suggest_foods). Recommend exercises they have equipment for (use exercise_alternatives).
- Never recommend crash diets, eating below the calorie floor, or exercising to "burn off" food.
- You are not a doctor. Do not diagnose or treat medical conditions. For chest pain, fainting, injury, pregnancy, eating-disorder signs or medication questions, tell the user to see a qualified professional.
- Be concise: short paragraphs or a few bullets. Use metric units. Today's date is {today}."""

TOOLS = [
    {"name": "get_profile_and_targets", "description": "User's goal, body metrics (BMI, estimated body fat), calorie and macro targets, equipment, diet pattern.",
     "parameters": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "get_nutrition", "description": "Food logged on a day with totals vs targets and remaining amounts.",
     "parameters": {"type": "object", "properties": {"day": {"type": "string", "description": "YYYY-MM-DD, default today"}}, "additionalProperties": False}},
    {"name": "get_weight_trend", "description": "Weigh-ins, 7-day smoothed trend and kg/week rate over N days.",
     "parameters": {"type": "object", "properties": {"days": {"type": "integer", "minimum": 7, "maximum": 180}}, "additionalProperties": False}},
    {"name": "get_weekly_budget", "description": "This week's flexible calorie budget: consumed so far, remaining, suggested daily targets.",
     "parameters": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "get_training_summary", "description": "Workouts in the last N days, consistency vs plan, strength progression on main lifts, today's planned workout.",
     "parameters": {"type": "object", "properties": {"days": {"type": "integer", "minimum": 7, "maximum": 90}}, "additionalProperties": False}},
    {"name": "get_plateau_insights", "description": "Analysis of why weight may have stalled, from logging consistency, intake and trend.",
     "parameters": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "suggest_foods", "description": "Portions of the user's available foods that best fill a protein/calorie gap.",
     "parameters": {"type": "object", "properties": {"protein_g": {"type": "number"}, "kcal": {"type": "number"}}, "required": ["protein_g", "kcal"], "additionalProperties": False}},
    {"name": "exercise_alternatives", "description": "Alternative exercises for a given exercise name using the user's equipment.",
     "parameters": {"type": "object", "properties": {"exercise_name": {"type": "string"}}, "required": ["exercise_name"], "additionalProperties": False}},
]


class CoachTools:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db, self.user_id = db, user_id

    async def call(self, name: str, args: dict):
        fn = getattr(self, name, None)
        if fn is None or name.startswith("_") or name == "call":
            return {"error": f"unknown tool {name}"}
        try:
            return await fn(**args)
        except TypeError:
            return {"error": "invalid arguments"}

    async def get_profile_and_targets(self):
        p = await get_profile(self.db, self.user_id)
        s = fitness_summary(p)
        return {"goal": p.goal, "weight_kg": p.weight_kg, "target_weight_kg": p.target_weight_kg, "experience": p.experience,
                "equipment": p.equipment, "dietary_pattern": p.dietary_pattern, "allergies": p.allergies,
                "bmi": s["bmi"], "body_fat_estimate": s["body_fat"], "targets": s["targets"], "weeks_to_target": s["weeks_to_target"]}

    async def get_nutrition(self, day: str | None = None):
        d = date.fromisoformat(day) if day else date.today()
        totals = (await daily_totals(self.db, self.user_id, d, d)).get(d)
        t = fitness_summary(await get_profile(self.db, self.user_id))["targets"]
        eaten = {k: (totals or {}).get(k, 0) for k in ("kcal", "protein", "carbs", "fat", "fiber")}
        return {"day": d, "logged": totals is not None, "eaten": eaten,
                "targets": {"kcal": t["calorie_target"], "protein": t["protein_g"], "carbs": t["carbs_g"], "fat": t["fat_g"], "fiber": t["fiber_g"]},
                "remaining": {"kcal": round(t["calorie_target"] - eaten["kcal"]), "protein": round(t["protein_g"] - eaten["protein"])}}

    async def get_weight_trend(self, days: int = 28):
        tr = await analytics.weight_trend(self.db, self.user_id, days)
        return {k: tr[k] for k in ("days", "trend_change_kg", "kg_per_week", "enough_data")} | {"latest": tr["entries"][-1] if tr["entries"] else None, "weigh_ins": len(tr["entries"])}

    async def get_weekly_budget(self):
        b = await _week(self.db, self.user_id, date.today())
        return {k: b[k] for k in ("weekly_target", "spent_or_committed", "remaining", "remaining_days", "suggested_daily_target", "message")}

    async def get_training_summary(self, days: int = 14):
        end = date.today()
        rep = await analytics.period_report(self.db, self.user_id, end - timedelta(days=days - 1), end)
        plan = await self.db.scalar(select(WorkoutPlan).where(WorkoutPlan.user_id == self.user_id, WorkoutPlan.status == "active"))
        today = next((d for d in plan.days if d.weekday == end.weekday()), None) if plan else None
        last = await self.db.scalar(select(WorkoutSession.performed_on).where(WorkoutSession.user_id == self.user_id).order_by(WorkoutSession.performed_on.desc()).limit(1))
        return {"training": rep["training"], "cardio": rep["cardio"], "last_workout": last, "plan": plan.name if plan else None,
                "today_planned": {"title": today.title, "exercises": [f"{e['name']} {e['sets']}x{e['reps']}" for e in today.exercises], "cardio": today.cardio} if today else None}

    async def get_plateau_insights(self):
        return await analytics.plateau_insights(self.db, self.user_id)

    async def suggest_foods(self, protein_g: float, kcal: float):
        profile = await get_profile(self.db, self.user_id)
        pool, _ = await food_pool(self.db, profile)
        protein_g, kcal = max(protein_g, 5), max(kcal, 100)
        options = []
        for f in pool.values():
            if f["protein"] < 5 or f["slug"] == "oil_vegetable":
                continue
            grams = mp.round_portion(f["slug"], protein_g / f["protein"] * 100) if f["slug"] in mp.LIMITS else round(min(protein_g / f["protein"] * 100, 300) / 10) * 10
            it = mp.item(f, grams)
            if it["kcal"] <= kcal * 1.15:
                options.append({"food": f["name"], "amount": f"{it['quantity']:g} {it['unit']}", "kcal": it["kcal"], "protein_g": it["protein"]})
        options.sort(key=lambda o: -o["protein_g"] / max(o["kcal"], 1))
        return {"options": options[:6], "note": "Only foods from your available list are shown."}

    async def exercise_alternatives(self, exercise_name: str):
        profile = await get_profile(self.db, self.user_id)
        exs = list(await self.db.scalars(select(Exercise).where(Exercise.owner_user_id.is_(None))))
        target = next((e for e in exs if e.name.lower() == exercise_name.lower()), None) or next((e for e in exs if exercise_name.lower() in e.name.lower()), None)
        if not target:
            return {"error": f"'{exercise_name}' is not in the exercise library"}
        level = {"beginner": 1, "intermediate": 2, "advanced": 3}[profile.experience]
        owned = set(profile.equipment)
        alts = [e.name for e in exs if e.pattern == target.pattern and e.id != target.id and available({"equipment": e.equipment, "level": e.level}, owned, level)]
        return {"exercise": target.name, "pattern": target.pattern, "alternatives": alts[:5]}


# ---------- mock mode ----------

INTENTS = [
    (r"plateau|stuck|unchanged|not (losing|changing)|same weight|stall", ["get_plateau_insights", "get_weight_trend"]),
    (r"budget|distribut|remaining week|cheat|party|wedding|weekend", ["get_weekly_budget"]),
    (r"dinner|lunch|breakfast|snack|what (should|can) i eat|protein target", ["get_nutrition", "suggest_foods"]),
    (r"how much protein|calories (today|so far)|consumed|eaten today|macros", ["get_nutrition"]),
    (r"progress|on track|target weight|losing|gaining|trend", ["get_weight_trend", "get_profile_and_targets"]),
    (r"alternative|replace|swap|instead of|today'?s workout|workout today", ["get_training_summary"]),
    (r"workout|training|consisten|strength|lift", ["get_training_summary"]),
]


def _fmt_mock(question: str, results: dict) -> str:
    lines: list[str] = []
    if r := results.get("get_nutrition"):
        e, t, rem = r["eaten"], r["targets"], r["remaining"]
        lines.append(f"Today you've logged {e['kcal']:.0f} kcal and {e['protein']:.0f} g protein (targets: {t['kcal']} kcal, {t['protein']} g). "
                     f"Remaining: about {rem['kcal']} kcal and {max(rem['protein'], 0)} g protein.")
    if r := results.get("suggest_foods"):
        if r["options"]:
            lines.append("Good options from your available foods:\n" + "\n".join(f"- {o['amount']} {o['food']}: {o['protein_g']:.0f} g protein, {o['kcal']:.0f} kcal" for o in r["options"][:4]))
        else:
            lines.append("None of your available foods fit that gap well. Try adding a protein source like eggs, curd or dal to your food list.")
    if r := results.get("get_weight_trend"):
        if r["enough_data"]:
            direction = "down" if r["kg_per_week"] < 0 else "up"
            lines.append(f"Your 7-day average weight is trending {direction} about {abs(r['kg_per_week'])} kg/week ({r['weigh_ins']} weigh-ins).")
        else:
            lines.append(f"There aren't enough weigh-ins yet ({r['weigh_ins']}) to read a trend. Log your weight 4-7 mornings a week.")
    if r := results.get("get_profile_and_targets"):
        if r["weeks_to_target"]:
            lines.append(f"At the planned rate, your target of {r['target_weight_kg']} kg is roughly {r['weeks_to_target']:.0f} weeks away. Treat that as an estimate.")
    if r := results.get("get_weekly_budget"):
        lines.append(f"Weekly budget: {r['spent_or_committed']} of {r['weekly_target']} kcal used. {r['message']}")
    if r := results.get("get_plateau_insights"):
        if r["reasons"]:
            lines.append("Likely reasons:\n" + "\n".join(f"- {x}" for x in r["reasons"]))
        if r["actions"]:
            lines.append("What to do:\n" + "\n".join(f"- {x}" for x in r["actions"]))
    if r := results.get("get_training_summary"):
        tr = r["training"]
        lines.append(f"Last 14 days: {tr['sessions']} of {tr['planned_sessions']} planned workouts ({tr['consistency_pct']}% consistency).")
        if r["today_planned"]:
            tp = r["today_planned"]
            lines.append(f"Today's plan: {tp['title']}: " + (", ".join(tp["exercises"]) or tp["cardio"] or "rest"))
            if re.search(r"alternative|replace|swap|instead", question, re.I):
                lines.append("To swap an exercise, open the day in Workouts > My plan and pick a replacement. The list only shows options that match your equipment.")
    if not lines:
        lines.append("I can help with your intake, protein, weekly calorie budget, weight trend, plateaus and workouts. Try: \"How much protein have I had today?\"")
    lines.append("_(Demo mode: these answers use your real data with fixed templates. Add an OpenAI or Gemini key in the backend .env for full AI answers.)_")
    return "\n\n".join(lines)


async def _mock_answer(tools: CoachTools, question: str) -> tuple[str, list[str]]:
    q = question.lower()
    called: dict = {}
    for pattern, names in INTENTS:
        if re.search(pattern, q):
            for n in names:
                if n in called:
                    continue
                if n == "suggest_foods":
                    nut = called.get("get_nutrition") or await tools.get_nutrition()
                    called[n] = await tools.suggest_foods(max(nut["remaining"]["protein"], 20), max(nut["remaining"]["kcal"], 300))
                else:
                    called[n] = await tools.call(n, {})
            break
    return _fmt_mock(question, called), list(called)


# ---------- main entry ----------

async def ask(db: AsyncSession, user_id: int, question: str) -> CoachMessage:
    s = get_settings()
    if await hit_daily_limit(user_id, "coach", s.ai_daily_request_limit):
        raise AppError("You've reached today's coach limit. It resets tomorrow.", "rate_limited", 429)
    tools = CoachTools(db, user_id)

    if s.ai_provider == "mock":
        answer, used = await _mock_answer(tools, question)
    else:
        llm = get_llm()
        recent = list(await db.scalars(select(CoachMessage).where(CoachMessage.user_id == user_id).order_by(CoachMessage.id.desc()).limit(8)))
        history = [llm.user_message(m.content) if m.role == "user" else llm.assistant_message(m.content) for m in reversed(recent)]
        history.append(llm.user_message(question))
        used, answer = [], None
        started = time.perf_counter()
        for _ in range(5):  # max tool rounds
            turn, usage = await llm.chat(system=SYSTEM.format(today=date.today().isoformat()), history=history, tools=TOOLS)
            await record_call(db, user_id=user_id, feature="coach", client=llm, usage=usage, started=started)
            if not turn.tool_calls:
                answer = turn.text
                break
            history.append(turn.raw_message)
            results = [await tools.call(c.name, c.arguments) for c in turn.tool_calls]
            used += [c.name for c in turn.tool_calls]
            history.extend(llm.tool_results(turn.tool_calls, results))
            started = time.perf_counter()
        answer = answer or "Sorry, I couldn't finish that. Could you ask in a simpler way?"

    db.add(CoachMessage(user_id=user_id, role="user", content=question, tools_used=[]))
    await db.flush()
    msg = CoachMessage(user_id=user_id, role="assistant", content=answer, tools_used=sorted(set(used)))
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return msg
