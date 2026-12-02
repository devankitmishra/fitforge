"""Pure training maths: MET-based calorie estimates and strength metrics.

MET values follow the 2011/2024 Compendium of Physical Activities (rounded).
Calories = MET x body weight (kg) x hours. That is a *gross* estimate and can be
off by 20-30% for an individual, so the UI always labels it as estimated.
"""

INTENSITY_MET = {
    "cycling": {"light": 5.5, "moderate": 6.8, "vigorous": 8.8},
    "skipping": {"light": 8.8, "moderate": 11.8, "vigorous": 12.3},
    "other": {"light": 3.5, "moderate": 5.0, "vigorous": 8.0},
    "running": {"light": 8.3, "moderate": 9.8, "vigorous": 11.8},
    "walking": {"light": 2.8, "moderate": 3.5, "vigorous": 5.0},
}
STRENGTH_MET = {"light": 3.5, "moderate": 5.0, "vigorous": 6.0}


def walking_met(speed_kmh: float) -> float:
    if speed_kmh < 4.0:
        return 2.8
    if speed_kmh < 5.5:
        return 3.5
    if speed_kmh < 6.5:
        return 4.3
    return 5.0


def running_met(speed_kmh: float) -> float:
    # Compendium points: 8 km/h 8.3, 9.7 km/h 9.8, 11.3 km/h 11.0, 12.9 km/h 11.8, 14.5 km/h 12.8
    table = [(8.0, 8.3), (9.7, 9.8), (11.3, 11.0), (12.9, 11.8), (14.5, 12.8), (16.1, 14.5)]
    if speed_kmh <= table[0][0]:
        return 6.0 if speed_kmh < 6.5 else 8.3
    for (s1, m1), (s2, m2) in zip(table, table[1:], strict=False):
        if speed_kmh <= s2:
            return round(m1 + (m2 - m1) * (speed_kmh - s1) / (s2 - s1), 1)
    return table[-1][1]


def cardio_met(activity: str, intensity: str, speed_kmh: float | None) -> float:
    base = "walking" if activity == "treadmill" and (speed_kmh or 0) < 7 else ("running" if activity == "treadmill" else activity)
    if speed_kmh and base == "walking":
        return walking_met(speed_kmh)
    if speed_kmh and base == "running":
        return running_met(speed_kmh)
    return INTENSITY_MET.get(base, INTENSITY_MET["other"])[intensity]


def kcal_from_met(met: float, weight_kg: float, minutes: float) -> float:
    return round(met * weight_kg * minutes / 60)


def cardio_derived(activity: str, intensity: str, minutes: float, distance_km: float | None, weight_kg: float) -> dict:
    speed = round(distance_km / (minutes / 60), 2) if distance_km and minutes else None
    pace = round(minutes / distance_km, 2) if distance_km else None
    met = cardio_met(activity, intensity, speed)
    return {"avg_speed_kmh": speed, "pace_min_per_km": pace, "met": met, "kcal_estimated": kcal_from_met(met, weight_kg, minutes)}


def epley_1rm(weight_kg: float, reps: int) -> float:
    """Estimated one-rep max. Unreliable above ~12 reps, so we cap it there."""
    if reps <= 0 or weight_kg <= 0:
        return 0.0
    if reps == 1:
        return weight_kg
    return round(weight_kg * (1 + min(reps, 12) / 30), 1)


def set_volume(weight_kg: float, reps: int) -> float:
    return weight_kg * reps
