"""Meal planning engine (pure functions over food dicts).

Core rule: meals are built ONLY from foods the user said they can get (plus a few
pantry staples), filtered by diet pattern, allergies, restrictions and dislikes.
Portions are solved in code to hit calorie and protein targets, then rounded to
practical household amounts. The AI planner (ai/meal_ai.py) proposes meals, and
this module validates, scales and computes them, so every number comes from the food database.
"""

from __future__ import annotations

from dataclasses import dataclass

# Raw/flour ingredients the user may list -> cooked equivalents we plan with.
COOKED_EQUIVALENT = {"rice_white_raw": "rice_white_cooked", "atta": "roti", "moong_dal_raw": "dal_cooked", "masoor_dal_raw": "dal_cooked"}

ROLES: dict[str, set[str]] = {
    "carb_breakfast": {"oats", "poha_dry", "bread_whole_wheat", "bread_white", "idli", "dosa_plain", "cornflakes"},
    "carb_main": {"rice_white_cooked", "rice_brown_cooked", "roti", "quinoa_cooked", "pasta_cooked", "potato_boiled", "sweet_potato_boiled"},
    "protein_main": {"chicken_breast_cooked", "chicken_thigh_cooked", "mutton_cooked", "fish_tilapia_cooked", "tuna_canned", "prawns_cooked",
                     "paneer", "tofu_firm", "soya_chunks", "egg_whole", "dal_cooked", "chickpeas_cooked", "rajma_cooked"},
    "protein_breakfast": {"egg_whole", "egg_white", "curd", "greek_yogurt", "milk_toned", "milk_skim", "milk_whole", "paneer", "whey_protein", "moong_sprouts", "tofu_firm"},
    "snack": {"banana", "guava", "apple", "orange", "papaya", "mango", "pomegranate", "grapes", "watermelon", "peanuts", "almonds", "walnuts",
              "curd", "greek_yogurt", "moong_sprouts", "milk_toned", "milk_skim", "chickpeas_cooked", "whey_protein", "egg_whole"},
}
VEGETABLE_EXCLUDE = {"potato_boiled", "sweet_potato_boiled", "onion", "tomato"}

# Practical portion limits (grams) and rounding steps.
LIMITS = {
    "chicken_breast_cooked": (80, 220), "chicken_thigh_cooked": (80, 200), "mutton_cooked": (80, 180), "fish_tilapia_cooked": (80, 220),
    "tuna_canned": (60, 160), "prawns_cooked": (80, 200), "paneer": (50, 150), "tofu_firm": (80, 250), "soya_chunks": (25, 60),
    "egg_whole": (50, 200), "egg_white": (66, 198), "dal_cooked": (100, 300), "chickpeas_cooked": (100, 250), "rajma_cooked": (100, 250),
    "whey_protein": (25, 40), "milk_toned": (150, 400), "milk_skim": (150, 400), "milk_whole": (150, 300), "curd": (100, 300), "greek_yogurt": (100, 250),
    "moong_sprouts": (80, 200), "oats": (30, 100), "poha_dry": (40, 100), "bread_whole_wheat": (28, 112), "bread_white": (25, 100),
    "idli": (80, 240), "dosa_plain": (70, 210), "cornflakes": (25, 60), "rice_white_cooked": (80, 350), "rice_brown_cooked": (80, 350),
    "roti": (40, 200), "quinoa_cooked": (80, 300), "pasta_cooked": (100, 300), "potato_boiled": (100, 300), "sweet_potato_boiled": (100, 300),
    "peanuts": (15, 40), "almonds": (10, 30), "walnuts": (10, 30),
}
UNIT_STEP = {"egg_whole": 50, "egg_white": 33, "roti": 40, "idli": 40, "dosa_plain": 70, "bread_whole_wheat": 28, "bread_white": 25, "whey_protein": 5}
SLOTS_BY_COUNT = {
    2: ["lunch", "dinner"], 3: ["breakfast", "lunch", "dinner"], 4: ["breakfast", "lunch", "snack", "dinner"],
    5: ["breakfast", "snack", "lunch", "snack", "dinner"], 6: ["breakfast", "snack", "lunch", "snack", "dinner", "snack"],
}
SLOT_SHARE = {"breakfast": 0.25, "lunch": 0.32, "dinner": 0.30, "snack": 0.13}
NUTRIENTS = ("kcal", "protein", "carbs", "fat", "fiber")


@dataclass
class DayTargets:
    kcal: float
    protein: float
    carbs: float
    fat: float
    fiber: float


def nutrients(food: dict, grams: float) -> dict:
    return {n: round(food[n] * grams / 100, 1) for n in NUTRIENTS}


def round_portion(slug: str, grams: float) -> float:
    lo, hi = LIMITS.get(slug, (20, 400))
    grams = min(max(grams, lo), hi)
    step = UNIT_STEP.get(slug, 10)
    return max(step, round(grams / step) * step)


def describe(food: dict, grams: float) -> tuple[float, str]:
    """Pick a friendly (quantity, unit) for display: '2 piece', '1.5 katori', else grams."""
    for unit in ("piece", "slice", "scoop", "katori", "medium", "glass", "cup"):
        if unit in (food.get("units") or {}):
            q = grams / food["units"][unit]
            if unit in ("piece", "slice", "scoop") and abs(q - round(q)) < 0.05:
                return float(round(q)), unit
            if unit in ("katori", "medium", "glass", "cup") and abs(q * 2 - round(q * 2)) < 0.1 and q >= 0.5:
                return round(q * 2) / 2, unit
    return round(grams), "g"


def item(food: dict, grams: float) -> dict:
    qty, unit = describe(food, grams)
    return {"food_id": food["id"], "slug": food["slug"], "name": food["name"], "grams": round(grams, 1), "quantity": qty, "unit": unit, **nutrients(food, grams)}


def eligible_foods(foods: dict[str, dict], available: list[str], allowed, disliked: list[str], staples: set[str]) -> dict[str, dict]:
    """foods: slug -> food dict. allowed: predicate(food) for diet/allergy rules."""
    wanted = {COOKED_EQUIVALENT.get(s, s) for s in available} | staples
    dislike_terms = [d.lower() for d in disliked]
    out = {}
    for slug in wanted:
        f = foods.get(slug)
        if not f or not allowed(f):
            continue
        if any(t in f["name"].lower() or t == slug for t in dislike_terms):
            continue
        out[slug] = f
    return out


def _choose(candidates: list[dict], rotation: int, preferred: set[str]) -> dict | None:
    if not candidates:
        return None
    ordered = sorted(candidates, key=lambda f: (f["slug"] not in preferred, f["slug"]))
    return ordered[rotation % len(ordered)]


def build_meal(slot: str, kcal_target: float, protein_target: float, pool: dict[str, dict], rotation: int, preferred: set[str]) -> dict | None:
    by_role = {r: [pool[s] for s in slugs if s in pool] for r, slugs in ROLES.items()}
    vegetables = [f for f in pool.values() if f["category"] == "vegetables" and f["slug"] not in VEGETABLE_EXCLUDE]
    fruits = [f for f in pool.values() if f["category"] == "fruits"]
    parts: list[tuple[dict, float]] = []

    if slot == "snack":
        f = _choose(by_role["snack"], rotation, preferred)
        if not f:
            return None
        grams = kcal_target / f["kcal"] * 100
        parts.append((f, round_portion(f["slug"], grams) if f["slug"] in LIMITS else max(50, round(min(grams, 300) / 10) * 10)))
        return _finish(slot, parts)

    carb_role, protein_role = ("carb_breakfast", "protein_breakfast") if slot == "breakfast" else ("carb_main", "protein_main")
    protein = _choose(by_role[protein_role], rotation, preferred) or _choose(by_role["protein_main"], rotation, preferred)
    carb = _choose(by_role[carb_role], rotation + 1, preferred) or _choose(by_role["carb_main"], rotation, preferred)
    if not protein and not carb:
        return None

    if protein:
        grams = protein_target / max(protein["protein"], 1) * 100
        parts.append((protein, round_portion(protein["slug"], grams)))
    if slot == "breakfast":
        if fruit := _choose(fruits, rotation, preferred):
            parts.append((fruit, fruit.get("units", {}).get("medium", 100)))
    else:
        if veg := _choose(vegetables, rotation, preferred):
            parts.append((veg, 150))
        if "oil_vegetable" in pool:
            parts.append((pool["oil_vegetable"], 5))
    if carb:
        used = sum(nutrients(f, g)["kcal"] for f, g in parts)
        grams = (kcal_target - used) / max(carb["kcal"], 1) * 100
        parts.append((carb, round_portion(carb["slug"], grams)))
    return _finish(slot, parts)


def _finish(slot: str, parts: list[tuple[dict, float]]) -> dict:
    items = [item(f, g) for f, g in parts]
    names = [p[0]["name"].split(" (")[0] for p in parts if p[0]["slug"] != "oil_vegetable"]
    return {"slot": slot, "name": " + ".join(names[:3]), "items": items, **totals(items)}


def totals(items: list[dict]) -> dict:
    return {n: round(sum(i[n] for i in items), 1) for n in NUTRIENTS}


def scale_meal(meal: dict, factor: float, foods: dict[str, dict]) -> dict:
    factor = min(max(factor, 0.5), 2.0)
    new_items = []
    for it in meal["items"]:
        f = foods[it["slug"]]
        g = it["grams"] * factor
        g = round_portion(f["slug"], g) if f["slug"] in LIMITS else max(5, round(g / 5) * 5)
        new_items.append(item(f, g))
    return {**meal, "items": new_items, **totals(new_items)}


def plan_day(day_index: int, t: DayTargets, slots: list[str], pool: dict[str, dict], preferred: set[str], offset: int = 0) -> list[dict]:
    share_total = sum(SLOT_SHARE[s] for s in slots)
    meals = []
    for pos, slot in enumerate(slots):
        share = SLOT_SHARE[slot] / share_total
        m = build_meal(slot, t.kcal * share, t.protein * share, pool, day_index + pos + offset, preferred)
        if m:
            meals.append({**m, "position": pos, "day_index": day_index})
    day_kcal = sum(m["kcal"] for m in meals)
    if meals and day_kcal and abs(day_kcal - t.kcal) / t.kcal > 0.08:  # fine-tune carbs to land within ~8%
        factor = t.kcal / day_kcal
        meals = [{**scale_meal(m, factor, pool), "position": m["position"], "day_index": day_index} for m in meals]
    return meals


def plan_notes(days: list[list[dict]], t: DayTargets, pool: dict[str, dict]) -> list[str]:
    notes = []
    avg_p = sum(sum(m["protein"] for m in d) for d in days) / max(len(days), 1)
    avg_k = sum(sum(m["kcal"] for m in d) for d in days) / max(len(days), 1)
    if avg_p < t.protein * 0.85:
        options = [n for s, n in (("egg_whole", "eggs"), ("soya_chunks", "soya chunks"), ("curd", "curd"), ("chickpeas_cooked", "chana"),
                                  ("paneer", "paneer"), ("moong_sprouts", "sprouts")) if s not in pool]
        tip = f" Adding affordable options like {', '.join(options[:3])} to your available foods would help." if options else ""
        notes.append(f"Protein averages {round(avg_p)} g against a {round(t.protein)} g target with the foods you have.{tip}")
    if abs(avg_k - t.kcal) / t.kcal > 0.1:
        notes.append(f"Calories average {round(avg_k)} kcal vs a {round(t.kcal)} kcal target. Add more of your staple foods to give the planner more room.")
    if not notes:
        notes.append("This plan is within about 10% of your calorie and protein targets.")
    return notes


def meal_distance(candidate: dict, reference: dict) -> float:
    k = abs(candidate["kcal"] - reference["kcal"]) / max(reference["kcal"], 1)
    p = abs(candidate["protein"] - reference["protein"]) / max(reference["protein"], 10)
    return k + p


def alternatives(meal: dict, pool: dict[str, dict], preferred: set[str], n: int = 3) -> list[dict]:
    seen = {tuple(sorted(i["slug"] for i in meal["items"]))}
    out = []
    for rot in range(1, 15):
        cand = build_meal(meal["slot"], meal["kcal"], meal["protein"] * 0.95 if meal["slot"] != "snack" else meal["protein"], pool, rot + 7, preferred)
        if not cand:
            continue
        key = tuple(sorted(i["slug"] for i in cand["items"]))
        if key in seen:
            continue
        seen.add(key)
        # nudge to the same calories
        if cand["kcal"]:
            cand = scale_meal(cand, meal["kcal"] / cand["kcal"], pool)
        out.append(cand)
    out.sort(key=lambda c: meal_distance(c, meal))
    return out[:n]


def swap_ingredient(meal: dict, old_slug: str, new_food: dict, foods: dict[str, dict]) -> dict:
    """Replace one ingredient, keeping its calories (or protein for protein foods) roughly equal."""
    items = []
    for it in meal["items"]:
        if it["slug"] != old_slug:
            items.append(it)
            continue
        is_protein = old_slug in ROLES["protein_main"] | ROLES["protein_breakfast"] and new_food["protein"] >= 8
        grams = (it["protein"] / new_food["protein"] * 100) if is_protein and new_food["protein"] else (it["kcal"] / max(new_food["kcal"], 1) * 100)
        grams = round_portion(new_food["slug"], grams) if new_food["slug"] in LIMITS else max(10, round(min(grams, 400) / 10) * 10)
        items.append(item(new_food, grams))
    name = " + ".join(foods[i["slug"]]["name"].split(" (")[0] for i in items if i["slug"] != "oil_vegetable")
    return {**meal, "name": name[:160], "items": items, **totals(items)}


def slots_for(meals_per_day: int) -> list[str]:
    return SLOTS_BY_COUNT[max(2, min(6, meals_per_day))]

