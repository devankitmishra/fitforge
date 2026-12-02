from app.data.exercises import EXERCISES
from app.domains.training import calc
from app.domains.training.plans import PLAN_TYPES, build_plan

CATALOGUE = [{**e, "id": i + 1} for i, e in enumerate(EXERCISES)]
BY_SLUG = {e["slug"]: e for e in CATALOGUE}


def _plan(**kw):
    args = {"plan_type": "lean_muscle", "experience": "intermediate", "equipment": ["full_gym"], "days_per_week": 4, "session_minutes": 60}
    return build_plan(**{**args, **kw}, exercises=CATALOGUE)


def test_every_plan_type_builds_for_home_and_gym():
    for pt in PLAN_TYPES:
        for eq in (["none"], ["full_gym"], ["dumbbells"]):
            p = _plan(plan_type=pt, equipment=eq, experience="beginner", days_per_week=3)
            training = [d for d in p["days"] if d["exercises"]]
            assert training, (pt, eq)
            assert len(p["days"]) == 7
            assert any(d["focus"] == "rest" for d in p["days"]), "at least one recovery day"


def test_bodyweight_only_plan_uses_no_equipment():
    p = _plan(plan_type="home_general", equipment=["none"], experience="beginner")
    for d in p["days"]:
        for ex in d["exercises"]:
            assert "none" in BY_SLUG[ex["slug"]]["equipment"], ex["slug"]


def test_beginner_never_gets_advanced_moves():
    p = _plan(plan_type="lean_muscle", experience="beginner", equipment=["full_gym"])
    assert all(BY_SLUG[e["slug"]]["level"] == 1 for d in p["days"] for e in d["exercises"])


def test_strength_scheme_and_session_length():
    short = _plan(plan_type="strength", session_minutes=30)
    long = _plan(plan_type="strength", session_minutes=90)
    n_short = max(len(d["exercises"]) for d in short["days"])
    n_long = max(len(d["exercises"]) for d in long["days"])
    assert n_short < n_long
    main = short["days"][0]["exercises"][0]
    assert main["reps"] == "3-5" and main["rest_s"] == 180


def test_split_follows_days_per_week():
    assert [d["focus"] for d in _plan(days_per_week=6)["days"] if d["exercises"]] == ["push", "pull", "legs"] * 2
    assert {d["focus"] for d in _plan(days_per_week=4)["days"] if d["exercises"]} == {"upper", "lower"}


def test_met_and_strength_maths():
    assert calc.kcal_from_met(3.5, 70, 60) == 245
    d = calc.cardio_derived("running", "moderate", 30, 5, 70)
    assert d["avg_speed_kmh"] == 10 and d["pace_min_per_km"] == 6
    assert 9.8 <= d["met"] <= 11.0
    assert calc.cardio_derived("walking", "moderate", 60, 5, 70)["met"] == 3.5
    assert calc.epley_1rm(100, 5) == 116.7
    assert calc.epley_1rm(100, 1) == 100
    assert calc.epley_1rm(50, 30) == calc.epley_1rm(50, 12)  # capped
