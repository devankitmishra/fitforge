from app.data.foods import FOODS, STAPLES
from app.domains.nutrition import meal_planner as mp
from app.domains.nutrition.service import is_food_allowed

FOODS_BY_SLUG = {f["slug"]: {**f, "id": i + 1} for i, f in enumerate(FOODS)}
AVAILABLE = ["egg_whole", "oats", "rice_white_raw", "dal_cooked", "chicken_breast_cooked", "banana", "guava", "mixed_vegetables", "atta", "curd"]
T = mp.DayTargets(kcal=2000, protein=150, carbs=200, fat=60, fiber=28)


def pool(pattern="non_vegetarian", allergies=(), disliked=()):
    return mp.eligible_foods(FOODS_BY_SLUG, AVAILABLE, lambda f: is_food_allowed(f, pattern, list(allergies), []), list(disliked), STAPLES)


def test_only_available_foods_are_used():
    p = pool()
    days = [mp.plan_day(d, T, mp.slots_for(4), p, set()) for d in range(7)]
    used = {i["slug"] for d in days for m in d for i in m["items"]}
    assert used <= set(p)
    # raw/flour inputs are mapped to cooked equivalents
    assert "rice_white_raw" not in p and "rice_white_cooked" in p and "roti" in p


def test_daily_calories_close_to_target():
    p = pool()
    for d in range(7):
        meals = mp.plan_day(d, T, mp.slots_for(4), p, set())
        kcal = sum(m["kcal"] for m in meals)
        assert abs(kcal - T.kcal) / T.kcal < 0.15, kcal


def test_vegetarian_and_allergy_filters():
    p = pool("vegetarian", allergies=["egg"])
    assert "chicken_breast_cooked" not in p and "egg_whole" not in p
    assert "curd" in p
    p2 = pool(allergies=["milk"])
    assert "curd" not in p2


def test_dislikes_are_excluded():
    assert "banana" not in pool(disliked=["banana"])


def test_low_protein_pantry_gets_honest_note():
    veg = mp.eligible_foods(FOODS_BY_SLUG, ["rice_white_cooked", "potato_boiled", "banana", "dal_cooked"],
                            lambda f: True, [], STAPLES)
    days = [mp.plan_day(d, T, mp.slots_for(3), veg, set()) for d in range(2)]
    notes = mp.plan_notes(days, T, veg)
    assert any("Protein averages" in n for n in notes)


def test_alternatives_have_similar_calories():
    p = pool()
    meal = mp.plan_day(0, T, mp.slots_for(4), p, set())[1]
    alts = mp.alternatives(meal, p, set())
    assert alts
    for a in alts:
        assert abs(a["kcal"] - meal["kcal"]) / meal["kcal"] < 0.35


def test_swap_keeps_protein_for_protein_foods():
    p = pool()
    meal = {"slot": "lunch", "name": "x", "items": [mp.item(p["chicken_breast_cooked"], 150), mp.item(p["rice_white_cooked"], 200)]}
    meal.update(mp.totals(meal["items"]))
    swapped = mp.swap_ingredient(meal, "chicken_breast_cooked", p["egg_whole"], FOODS_BY_SLUG)
    egg = next(i for i in swapped["items"] if i["slug"] == "egg_whole")
    assert egg["grams"] % 50 == 0  # whole eggs
    assert egg["unit"] == "piece"
