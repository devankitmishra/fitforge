import io
import json
from datetime import date, timedelta

import httpx
from PIL import Image

from tests.conftest import make_user

TODAY = date.today()


async def test_register_login_refresh_rotation_and_reuse_detection(client: httpx.AsyncClient):
    r = await client.post("/api/auth/register", json={"name": "A", "email": "rot@example.com", "password": "secret123"})
    assert r.status_code == 201
    first_cookie = client.cookies.get("ff_refresh")
    r = await client.post("/api/auth/refresh")
    assert r.status_code == 200 and r.json()["access_token"]
    # replaying the old (now rotated) refresh token revokes the whole session family
    r = await client.post("/api/auth/refresh", cookies={"ff_refresh": first_cookie})
    assert r.status_code == 401
    r = await client.post("/api/auth/refresh")
    assert r.status_code == 401


async def test_auth_errors(client):
    r = await client.post("/api/auth/register", json={"name": "A", "email": "weak@example.com", "password": "12345678"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    r = await client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "secret123"})
    assert r.status_code == 401
    r = await client.get("/api/profile")
    assert r.status_code == 401


async def test_onboarding_required_then_summary(client):
    u = await make_user(client, onboard=False)
    r = await client.get("/api/dashboard", headers=u["headers"])
    assert r.status_code == 403 and r.json()["error"]["code"] == "onboarding_required"
    from tests.conftest import ONBOARDING
    r = await client.put("/api/profile/onboarding", json=ONBOARDING, headers=u["headers"])
    s = r.json()
    assert s["targets"]["calorie_target"] < s["targets"]["tdee"]
    assert s["recommended_plan"] == "fat_loss_muscle_retention"
    assert s["body_fat"]["method"].startswith("Relative Fat Mass")
    assert "estimates" in s["disclaimer"]


async def test_food_logging_and_diary(client, user):
    h = user["headers"]
    foods = (await client.get("/api/foods", params={"q": "oats"}, headers=h)).json()
    oats = next(f for f in foods if f["slug"] == "oats")
    egg = (await client.get("/api/foods", params={"q": "egg whole"}, headers=h)).json()[0]
    r = await client.post("/api/diary", headers=h, json={"logged_on": str(TODAY), "meal": "breakfast", "entries": [
        {"food_id": oats["id"], "quantity": 50, "unit": "g"}, {"food_id": egg["id"], "quantity": 4, "unit": "piece"}]})
    assert r.status_code == 201, r.text
    logs = r.json()
    assert logs[0]["kcal"] == round(389 * 0.5, 1)
    assert logs[1]["grams"] == 200
    diary = (await client.get(f"/api/diary/{TODAY}", headers=h)).json()
    assert diary["totals"]["kcal"] == round(logs[0]["kcal"] + logs[1]["kcal"], 1)
    assert diary["remaining"]["kcal"] == round(diary["targets"]["kcal"] - diary["totals"]["kcal"], 1)
    bad = await client.post("/api/diary", headers=h, json={"logged_on": str(TODAY), "meal": "lunch", "entries": [{"food_id": oats["id"], "quantity": 1, "unit": "katori"}]})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_unit"
    estimated = await client.post("/api/diary/estimated", headers=h, json={
        "logged_on": str(TODAY), "meal": "snack", "name": "Homemade poha", "grams": 120,
        "kcal": 330, "kcal_low": 250, "kcal_high": 420, "protein": 12, "carbs": 40, "fat": 8, "fiber": 4,
    })
    assert estimated.status_code == 201, estimated.text
    entry = estimated.json()
    assert entry["food_id"] is None and entry["method"] == "ai_estimate" and entry["is_estimate"]
    assert entry["kcal_low"] == 250 and entry["kcal_high"] == 420
    adjusted = await client.patch(f"/api/diary/entries/{entry['id']}", headers=h, json={"quantity": 240})
    assert adjusted.status_code == 200
    assert adjusted.json()["kcal"] == 660 and adjusted.json()["kcal_low"] == 500
    assert adjusted.json()["is_estimate"]
    invalid_unit = await client.patch(f"/api/diary/entries/{entry['id']}", headers=h, json={"unit": "ml"})
    assert invalid_unit.status_code == 422 and invalid_unit.json()["error"]["code"] == "invalid_unit"


async def test_data_isolation_between_users(client, user):
    other = await make_user(client)
    oats = (await client.get("/api/foods", params={"q": "oats"}, headers=user["headers"])).json()[0]
    r = await client.post("/api/diary", headers=user["headers"], json={"logged_on": str(TODAY), "meal": "snack", "entries": [{"food_id": oats["id"], "quantity": 30}]})
    entry_id = r.json()[0]["id"]
    assert (await client.delete(f"/api/diary/entries/{entry_id}", headers=other["headers"])).status_code == 404
    assert (await client.patch(f"/api/diary/entries/{entry_id}", headers=other["headers"], json={"quantity": 999})).status_code == 404
    other_diary = (await client.get(f"/api/diary/{TODAY}", headers=other["headers"])).json()
    assert other_diary["totals"]["kcal"] == 0
    custom = await client.post("/api/foods", headers=user["headers"], json={"name": "Mom's poha", "kcal": 180, "protein": 4, "carbs": 30, "fat": 5})
    assert custom.status_code == 201
    assert not any(f["name"] == "Mom's poha" for f in (await client.get("/api/foods", params={"q": "poha"}, headers=other["headers"])).json())


async def test_meal_plan_generation_and_editing(client, user):
    h = user["headers"]
    job = (await client.post("/api/meal-plans", headers=h, json={"kind": "weekly", "use_ai": True})).json()
    assert job["status"] == "done", job  # mock provider -> rule planner runs inline
    plan = (await client.get("/api/meal-plans/active", headers=h)).json()
    assert len(plan["days"]) == 7
    allowed = {"egg_whole", "oats", "rice_white_cooked", "dal_cooked", "chicken_breast_cooked", "banana", "guava", "mixed_vegetables",
               "roti", "curd", "milk_toned", "oil_vegetable", "onion", "tomato"}
    for d in plan["days"]:
        for m in d["meals"]:
            assert {i["slug"] for i in m["items"]} <= allowed
    meal = plan["days"][0]["meals"][1]
    alts = (await client.get(f"/api/meal-plans/meals/{meal['id']}/alternatives", headers=h)).json()
    assert alts
    r = await client.put(f"/api/meal-plans/meals/{meal['id']}", headers=h, json={"items": [{"slug": i["slug"], "grams": i["grams"]} for i in alts[0]["items"]]})
    assert r.status_code == 200
    r = await client.put(f"/api/meal-plans/meals/{meal['id']}", headers=h, json={"items": [{"slug": "paneer", "grams": 100}]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "food_not_allowed"
    scaled = (await client.post(f"/api/meal-plans/meals/{meal['id']}/scale", headers=h, json={"factor": 1.5})).json()
    assert scaled["kcal"] > 0
    logged = await client.post(f"/api/meal-plans/meals/{meal['id']}/log", headers=h, json={"logged_on": str(TODAY)})
    assert logged.status_code == 201
    saved = await client.post(f"/api/meal-plans/meals/{meal['id']}/save", headers=h)
    assert saved.status_code == 201


async def test_food_image_mock_and_combined_logging(client, user):
    h = user["headers"]
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), "orange").save(buf, format="JPEG")
    rice = (await client.get("/api/foods", params={"q": "white rice cooked"}, headers=h)).json()[0]
    r = await client.post("/api/ai/food-image", headers=h, files={"image": ("meal.jpg", buf.getvalue(), "image/jpeg")},
                          data={"known_items": json.dumps([{"food_id": rice["id"], "quantity": 150, "unit": "g"}])})
    assert r.status_code == 200, r.text
    draft = r.json()
    assert draft["mock"] is True
    rice_items = [i for i in draft["items"] if i["food_id"] == rice["id"]]
    assert len(rice_items) == 1 and rice_items[0]["source"] == "user" and rice_items[0]["grams"] == 150
    assert draft["total_kcal_low"] <= draft["total_kcal_high"]
    items = [{"food_id": i["food_id"], "grams": i["grams"], "is_estimate": i["is_estimate"], "grams_low": i["grams_low"], "grams_high": i["grams_high"]} for i in draft["items"]]
    r = await client.post("/api/ai/food-image/confirm", headers=h, json={"logged_on": str(TODAY), "meal": "lunch", "method": "combined", "items": items})
    assert r.status_code == 201
    assert any(e["is_estimate"] and e["kcal_low"] for e in r.json())
    bad = await client.post("/api/ai/food-image", headers=h, files={"image": ("x.jpg", b"not an image", "image/jpeg")})
    assert bad.status_code == 422


async def test_budget_week_and_month(client, user):
    h = user["headers"]
    oats = (await client.get("/api/foods", params={"q": "oats"}, headers=h)).json()[0]
    await client.post("/api/diary", headers=h, json={"logged_on": str(TODAY), "meal": "dinner", "is_social_event": True,
                                                    "entries": [{"food_id": oats["id"], "quantity": 200}]})
    w = (await client.get("/api/budget/week", headers=h)).json()
    assert w["weekly_target"] == w["daily_target"] * 7
    m = (await client.get("/api/budget/month", params={"month": TODAY.strftime("%Y-%m")}, headers=h)).json()
    assert m["logged_days"] >= 1 and m["social_events"] >= 1


async def test_workout_plan_logging_and_progress(client, user):
    h = user["headers"]
    plan = (await client.post("/api/plans", headers=h, json={})).json()
    assert plan["plan_type"] == "fat_loss_muscle_retention"
    day = next(d for d in plan["days"] if d["exercises"])
    ex = day["exercises"][0]
    # customise the day
    r = await client.put(f"/api/plans/days/{day['id']}", headers=h, json={"exercises": [{**ex, "sets": 4}]})
    assert r.json()["exercises"][0]["sets"] == 4
    for wk, (w, reps) in enumerate([(20, 10), (20, 12), (22.5, 10)]):
        r = await client.post("/api/workouts", headers=h, json={
            "performed_on": str(TODAY - timedelta(days=14 - wk * 7)), "name": day["title"], "plan_day_id": day["id"], "duration_min": 45,
            "sets": [{"exercise_id": ex["exercise_id"], "set_number": i + 1, "weight_kg": w, "reps": reps} for i in range(3)]})
        assert r.status_code == 201, r.text
    prog = (await client.get(f"/api/progress/exercises/{ex['exercise_id']}", headers=h)).json()
    assert [x["best_weight"] for x in prog["history"]] == [20, 20, 22.5]
    assert prog["personal_records"]["max_weight"] == 22.5
    page = (await client.get("/api/workouts", headers=h, params={"page_size": 2})).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    switched = (await client.post("/api/plans", headers=h, json={"plan_type": "strength"})).json()
    assert switched["plan_type"] == "strength"


async def test_cardio_steps_water_metrics(client, user):
    h = user["headers"]
    r = await client.post("/api/cardio", headers=h, json={"performed_on": str(TODAY), "activity": "running", "duration_min": 30, "distance_km": 5})
    c = r.json()
    assert c["pace_min_per_km"] == 6 and c["kcal_estimated"] > 0
    r = await client.post("/api/cardio", headers=h, json={"performed_on": str(TODAY), "activity": "skipping", "duration_min": 10, "reps": 900})
    assert r.status_code == 201
    assert (await client.put("/api/metrics/steps", headers=h, json={"day": str(TODAY), "steps": 8500})).json()["source"] == "manual"
    assert (await client.post("/api/metrics/water", headers=h, json={"day": str(TODAY), "add_ml": 500})).json()["ml"] == 500
    assert (await client.post("/api/metrics/water", headers=h, json={"day": str(TODAY), "add_ml": 250})).json()["ml"] == 750
    r = await client.post("/api/metrics/body", headers=h, json={"measured_on": str(TODAY - timedelta(days=7)), "weight_kg": 81.2, "waist_cm": 91})
    assert r.status_code == 201
    future = await client.post("/api/metrics/body", headers=h, json={"measured_on": str(TODAY + timedelta(days=3)), "weight_kg": 80})
    assert future.status_code == 422


async def test_dashboard_reports_coach_reminders(client, user):
    h = user["headers"]
    d = (await client.get("/api/dashboard", headers=h)).json()
    assert d["activity_today"]["burned"]["measured"] is None
    assert len(d["charts"]["intake_vs_target"]) == 14
    rep = (await client.get("/api/reports", headers=h, params={"period": "month"})).json()
    assert "consistency_pct" in rep["training"]
    cmp = await client.get("/api/reports/compare", headers=h, params={"a_start": str(TODAY - timedelta(days=13)), "a_end": str(TODAY - timedelta(days=7)),
                                                                       "b_start": str(TODAY - timedelta(days=6)), "b_end": str(TODAY)})
    assert cmp.status_code == 200
    ans = (await client.post("/api/ai/coach", headers=h, json={"message": "How much protein have I consumed today?"})).json()
    assert "get_nutrition" in ans["tools_used"] and "protein" in ans["content"].lower()
    ans = (await client.post("/api/ai/coach", headers=h, json={"message": "Why has my weight remained unchanged for two weeks?"})).json()
    assert "get_plateau_insights" in ans["tools_used"]
    hist = (await client.get("/api/ai/coach/history", headers=h)).json()
    assert [m["role"] for m in hist] == ["user", "assistant", "user", "assistant"]
    rem = (await client.post("/api/reminders/defaults", headers=h)).json()
    assert any(r["kind"] == "weekly_review" for r in rem)
    due = (await client.get("/api/reminders/due", headers=h, params={"weekday": 0, "time": "13:00"})).json()
    assert any(r["label"] == "Lunch" for r in due)
