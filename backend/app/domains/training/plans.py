"""Rule-based workout plan generator (pure, deterministic, unit-tested).

A plan = plan type (goal-driven rep scheme + cardio) x split (from days/week)
x exercise selection (from equipment + experience) x volume (from session length).
"""

from __future__ import annotations

from dataclasses import dataclass

WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


@dataclass(frozen=True)
class Scheme:
    name: str
    summary: str
    main_sets: int
    main_reps: str
    main_rest: int
    acc_sets: int
    acc_reps: str
    acc_rest: int
    cardio: tuple[str, ...]
    progression: tuple[str, ...]
    finisher: bool = False  # add a short conditioning block


DOUBLE_PROGRESSION = (
    "Double progression: stay at a weight until you hit the top of the rep range on every set, then add the smallest jump (about 2.5 kg upper body, 5 kg lower body).",
    "Bodyweight moves: add reps first, then progress to a harder variation (e.g. incline push-up, then push-up, then feet-elevated push-up).",
    "Every 6-8 weeks take a lighter week (about half the sets) to recover.",
)

SCHEMES: dict[str, Scheme] = {
    "beginner_home": Scheme("Beginner home plan", "Learn the basic movement patterns with bodyweight and light equipment.", 2, "10-12", 75, 2, "10-15", 60,
                            ("2-3 brisk walks of 20-30 minutes per week", "Build up to 7,000-8,000 steps a day"), ("Focus on clean technique for the first 4 weeks before adding difficulty.", *DOUBLE_PROGRESSION[1:])),
    "beginner_gym": Scheme("Beginner gym plan", "Machines and dumbbells to build a base of strength safely.", 3, "10-12", 90, 2, "12-15", 60,
                           ("2-3 sessions of 20 minutes easy cardio (bike, incline walk)", "Build up to 7,000-8,000 steps a day"), ("Focus on clean technique for the first 4 weeks.", *DOUBLE_PROGRESSION)),
    "weight_loss": Scheme("General weight loss", "Full-body strength work plus regular cardio. Most of the weight loss comes from your diet; training keeps you fit and keeps your muscle.", 3, "10-15", 60, 2, "12-15", 45,
                          ("3-4 cardio sessions of 25-40 minutes at a conversational pace", "8,000-10,000 steps a day — the most underrated fat-loss tool"), DOUBLE_PROGRESSION, finisher=True),
    "fat_loss_muscle_retention": Scheme("Fat loss, keep muscle", "Keep lifting heavy-ish so your body has a reason to keep muscle in a calorie deficit.", 3, "6-10", 120, 3, "10-12", 75,
                                        ("2-3 low-intensity cardio sessions of 20-30 minutes (zone 2)", "8,000-10,000 steps a day", "Keep hard interval cardio to once a week at most, so it doesn't eat into your recovery"),
                                        ("Try to keep the weights on your main lifts the same; holding strength in a deficit is a win.", *DOUBLE_PROGRESSION[1:])),
    "lean_muscle": Scheme("Lean muscle development", "Hypertrophy-focused training with enough weekly volume per muscle.", 4, "6-10", 120, 3, "10-15", 75,
                          ("1-2 easy cardio sessions of 20 minutes for heart health",), DOUBLE_PROGRESSION),
    "muscle_maintenance": Scheme("Muscle maintenance", "Lower volume that keeps strength and muscle when life is busy.", 2, "6-10", 120, 2, "10-12", 75,
                                 ("2 cardio sessions of 20-30 minutes",), ("Keep the weights on your main lifts the same; add reps only if it feels easy.",)),
    "strength": Scheme("Strength training", "Heavy compound lifts at low reps, with accessories for balance.", 4, "3-5", 180, 3, "8-10", 90,
                       ("1-2 easy cardio sessions of 20 minutes for recovery",),
                       ("Linear progression on main lifts: add 2.5 kg (upper) or 5 kg (lower) each session while all reps are clean.", "After two failed sessions at a weight, drop it by 10% and build back up.", DOUBLE_PROGRESSION[2])),
    "home_general": Scheme("General fitness at home", "Balanced strength and conditioning with what you have at home.", 3, "10-15", 60, 2, "12-15", 45,
                           ("2-3 cardio sessions of 20-30 minutes", "7,000-10,000 steps a day"), DOUBLE_PROGRESSION, finisher=True),
    "gym_general": Scheme("General fitness at the gym", "Balanced strength training with cardio.", 3, "8-12", 90, 3, "10-15", 60,
                          ("2-3 cardio sessions of 20-30 minutes", "7,000-10,000 steps a day"), DOUBLE_PROGRESSION),
    "endurance": Scheme("Cardio and endurance", "Progressive cardio with supporting strength work.", 2, "12-15", 60, 2, "15-20", 45,
                        ("1 long easy session per week (start 30 min, add 5 min a week)", "1 interval session (e.g. 6 x 2 min hard / 2 min easy)", "1-2 easy sessions of 20-30 minutes"),
                        ("Increase total weekly cardio time by no more than about 10% a week.", "Keep about 80% of cardio at a conversational pace."), finisher=True),
}

PLAN_TYPES = list(SCHEMES)

SPLITS: dict[int, list[tuple[str, str]]] = {
    1: [("full_a", "Full body")],
    2: [("full_a", "Full body A"), ("full_b", "Full body B")],
    3: [("full_a", "Full body A"), ("full_b", "Full body B"), ("full_a", "Full body A")],
    4: [("upper", "Upper body"), ("lower", "Lower body"), ("upper", "Upper body"), ("lower", "Lower body")],
    5: [("upper", "Upper body"), ("lower", "Lower body"), ("push", "Push"), ("pull", "Pull"), ("legs", "Legs")],
    6: [("push", "Push"), ("pull", "Pull"), ("legs", "Legs"), ("push", "Push"), ("pull", "Pull"), ("legs", "Legs")],
}
WEEKDAYS: dict[int, list[int]] = {1: [2], 2: [0, 3], 3: [0, 2, 4], 4: [0, 1, 3, 4], 5: [0, 1, 2, 4, 5], 6: [0, 1, 2, 3, 4, 5]}

# Ordered movement patterns per session focus (first entries are the "main" lifts).
FOCUS_PATTERNS = {
    "full_a": ["squat", "horizontal_push", "horizontal_pull", "hinge", "shoulders_iso", "core", "arms_bi"],
    "full_b": ["hinge", "vertical_push", "vertical_pull", "lunge", "arms_tri", "core", "rear_delts"],
    "upper": ["horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull", "shoulders_iso", "arms_bi", "arms_tri"],
    "lower": ["squat", "hinge", "lunge", "calves", "core"],
    "push": ["horizontal_push", "vertical_push", "chest_iso", "shoulders_iso", "arms_tri"],
    "pull": ["vertical_pull", "horizontal_pull", "rear_delts", "arms_bi", "core"],
    "legs": ["squat", "hinge", "lunge", "calves", "core"],
}
FOCUS_LABEL = {"full_a": "full_body", "full_b": "full_body", "upper": "upper", "lower": "lower", "push": "push", "pull": "pull", "legs": "legs"}
MAIN_PATTERNS = {"squat", "hinge", "horizontal_push", "vertical_push", "horizontal_pull", "vertical_pull"}
EXPERIENCE_LEVEL = {"beginner": 1, "intermediate": 2, "advanced": 3}


def has_equipment(option: str, owned: set[str]) -> bool:
    if option == "none":
        return True
    if "full_gym" in owned:
        return True
    return all(part in owned for part in option.split("+"))


def available(ex: dict, owned: set[str], level: int) -> bool:
    return ex["level"] <= level and any(has_equipment(o, owned) for o in ex["equipment"])


def pick(exercises: list[dict], pattern: str, owned: set[str], level: int, used: set[str]) -> dict | None:
    """Prefer loaded (non-bodyweight) and harder-but-allowed variations; avoid repeats within a day."""
    candidates = [e for e in exercises if e["pattern"] == pattern and available(e, owned, level) and e["slug"] not in used]
    if not candidates:
        return None
    candidates.sort(key=lambda e: ("none" in e["equipment"], -e["level"], e["slug"]))
    return candidates[0]


def exercises_per_session(minutes: int, sets: int, rest_s: int) -> int:
    per_exercise = sets * (40 + rest_s) / 60 + 1.5  # work + rest + setup, minutes
    return max(3, min(8, int((minutes - 10) // per_exercise)))


def build_plan(
    *, plan_type: str, experience: str, equipment: list[str], days_per_week: int, session_minutes: int, exercises: list[dict]
) -> dict:
    scheme = SCHEMES[plan_type]
    level = EXPERIENCE_LEVEL.get(experience, 1)
    owned = set(equipment or ["none"])
    days = max(1, min(days_per_week, 6))
    if plan_type in ("beginner_home", "beginner_gym", "weight_loss", "fat_loss_muscle_retention", "muscle_maintenance", "home_general", "endurance"):
        days = min(days, 4)  # full-body/upper-lower is enough for these goals
    split = SPLITS[days]
    if plan_type in ("weight_loss", "fat_loss_muscle_retention", "home_general", "gym_general", "beginner_home", "beginner_gym", "muscle_maintenance", "endurance") and days == 4:
        split = [("full_a", "Full body A"), ("full_b", "Full body B"), ("full_a", "Full body A"), ("full_b", "Full body B")]

    n_main = exercises_per_session(session_minutes, scheme.main_sets, scheme.main_rest)
    plan_days = []
    training_days = dict(zip(WEEKDAYS[days], split, strict=True))
    free_days = [d for d in range(7) if d not in training_days]
    cardio_days = free_days[: min(2, len(free_days) - 1)]  # always keep at least one full recovery day

    for weekday in range(7):
        if weekday in training_days:
            focus, title = training_days[weekday]
            used: set[str] = set()
            items = []
            for pattern in FOCUS_PATTERNS[focus]:
                if len(items) >= n_main:
                    break
                ex = pick(exercises, pattern, owned, level, used)
                if not ex:
                    continue
                used.add(ex["slug"])
                main = pattern in MAIN_PATTERNS
                reps = scheme.main_reps if main else scheme.acc_reps
                if pattern == "core":
                    reps = "30-45 s" if ex["slug"] in ("plank", "side_plank", "superman") else "10-15"
                items.append({
                    "exercise_id": ex["id"], "slug": ex["slug"], "name": ex["name"],
                    "sets": scheme.main_sets if main else scheme.acc_sets, "reps": reps,
                    "rest_s": scheme.main_rest if main else scheme.acc_rest, "notes": "",
                })
            if scheme.finisher:
                fin = pick(exercises, "conditioning", owned, level, used)
                if fin:
                    items.append({"exercise_id": fin["id"], "slug": fin["slug"], "name": fin["name"], "sets": 3, "reps": "30 s on / 30 s off", "rest_s": 30, "notes": "Finisher"})
            est = round(10 + sum(i["sets"] * (40 + i["rest_s"]) / 60 + 1.5 for i in items))
            plan_days.append({"weekday": weekday, "title": title, "focus": FOCUS_LABEL[focus],
                              "est_minutes": est, "exercises": items, "cardio": None})
        elif weekday in cardio_days:
            plan_days.append({"weekday": weekday, "title": "Cardio", "focus": "cardio", "est_minutes": 30, "exercises": [], "cardio": scheme.cardio[0]})
        else:
            plan_days.append({"weekday": weekday, "title": "Recovery", "focus": "rest", "est_minutes": 0, "exercises": [],
                              "cardio": "Active recovery: an easy 20-30 minute walk plus 10 minutes of mobility work"})

    return {
        "plan_type": plan_type,
        "name": scheme.name,
        "summary": scheme.summary,
        "progression": list(scheme.progression),
        "cardio": list(scheme.cardio),
        "params": {"experience": experience, "equipment": sorted(owned), "days_per_week": days, "session_minutes": session_minutes},
        "days": plan_days,
    }
