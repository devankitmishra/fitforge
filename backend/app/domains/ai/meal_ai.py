"""AI meal proposals. The model may only pick from the user's allowed foods (an enum in the
JSON schema); code then validates, sizes portions and computes all nutrition."""

from __future__ import annotations

import time

from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.ai.gateway import LLMClient, record_call
from app.domains.nutrition import meal_planner as mp

SYSTEM = (
    "You are a practical nutrition planner. Build realistic home-style meals using ONLY the listed foods "
    "(by slug). Respect the user's dietary pattern, dislikes and cooking time. Prefer simple, common combinations "
    "(for Indian users: roti/rice + dal/sabzi + protein, poha/oats breakfasts). Vary meals across days. "
    "Grams are rough: the app will resize portions to hit targets. Never invent foods."
)


def _schema(slugs: list[str], slots: list[str]) -> dict:
    item = {"type": "object", "additionalProperties": False, "required": ["slug", "grams"],
            "properties": {"slug": {"type": "string", "enum": slugs}, "grams": {"type": "number"}}}
    meal = {"type": "object", "additionalProperties": False, "required": ["slot", "name", "items"],
            "properties": {"slot": {"type": "string", "enum": sorted(set(slots))}, "name": {"type": "string"},
                           "items": {"type": "array", "items": item}}}
    day = {"type": "object", "additionalProperties": False, "required": ["day_index", "meals"],
           "properties": {"day_index": {"type": "integer"}, "meals": {"type": "array", "items": meal}}}
    return {"type": "object", "additionalProperties": False, "required": ["days"], "properties": {"days": {"type": "array", "items": day}}}


async def propose_days(
    db: AsyncSession, llm: LLMClient, *, user_id: int, pool: dict[str, dict], targets: mp.DayTargets, slots: list[str],
    n_days: int, profile_context: str,
) -> list[list[dict]]:
    foods_txt = "\n".join(
        f"- {f['slug']}: {f['name']} (per 100 g: {f['kcal']:.0f} kcal, P {f['protein']} g, C {f['carbs']} g, F {f['fat']} g)"
        for f in pool.values()
    )
    share_total = sum(mp.SLOT_SHARE[s] for s in slots)
    slot_txt = ", ".join(f"{s} ~{round(targets.kcal * mp.SLOT_SHARE[s] / share_total)} kcal" for s in slots)
    prompt = (
        f"Create {n_days} day(s) of meals (day_index 0..{n_days - 1}). Each day has these meals in order: {slot_txt}.\n"
        f"Daily targets: {round(targets.kcal)} kcal, protein {round(targets.protein)} g, fibre {round(targets.fiber)} g.\n"
        f"User context: {profile_context}\nAllowed foods:\n{foods_txt}"
    )
    started = time.perf_counter()
    try:
        data, usage = await llm.complete_json(system=SYSTEM, prompt=prompt, schema=_schema(list(pool), slots), schema_name="meal_plan")
    except Exception as e:
        await record_call(db, user_id=user_id, feature="meal_plan", client=llm, usage=None, started=started, error=str(e))
        raise
    await record_call(db, user_id=user_id, feature="meal_plan", client=llm, usage=usage, started=started)

    share = {s: mp.SLOT_SHARE[s] / share_total for s in slots}
    result: list[list[dict]] = []
    proposed = {d.get("day_index"): d.get("meals", []) for d in data.get("days", [])}
    for di in range(n_days):
        meals = []
        ai_meals = proposed.get(di, [])
        for pos, slot in enumerate(slots):
            ai_meal = next((m for m in ai_meals if m.get("slot") == slot), None)
            if ai_meal:
                ai_meals = [m for m in ai_meals if m is not ai_meal]
            built = _validate(ai_meal, slot, pool) if ai_meal else None
            target_k = targets.kcal * share[slot]
            if built is None:  # invalid or missing -> deterministic fallback for this slot
                built = mp.build_meal(slot, target_k, targets.protein * share[slot], pool, di + pos, set())
            elif built["kcal"]:
                built = mp.scale_meal(built, target_k / built["kcal"], pool)
            if built:
                meals.append({**built, "position": pos, "day_index": di})
        result.append(meals)
    return result


def _validate(ai_meal: dict, slot: str, pool: dict[str, dict]) -> dict | None:
    items = []
    for it in ai_meal.get("items", []):
        food = pool.get(it.get("slug"))
        grams = float(it.get("grams") or 0)
        if not food or grams <= 0:
            continue  # unknown/disallowed food: dropped, never trusted
        grams = mp.round_portion(food["slug"], grams) if food["slug"] in mp.LIMITS else max(5, round(min(grams, 400) / 5) * 5)
        items.append(mp.item(food, grams))
    if not items or sum(i["kcal"] for i in items) < 50:
        return None
    return {"slot": slot, "name": (ai_meal.get("name") or "Meal")[:160], "items": items, **mp.totals(items)}
