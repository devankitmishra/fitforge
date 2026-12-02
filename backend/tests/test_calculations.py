from app.domains.profile import calculations as c


def test_bmi_and_category():
    assert c.bmi(70, 175) == 22.9
    assert c.bmi_category(22.9) == "normal"
    assert c.bmi_category(31) == "obese"


def test_mifflin_known_values():
    # 80 kg, 180 cm, 30 y male: 10*80 + 6.25*180 - 5*30 + 5 = 1780
    assert c.bmr_mifflin(80, 180, 30, c.Sex.male) == 1780
    assert c.bmr_mifflin(60, 165, 30, c.Sex.female) == 600 + 1031.25 - 150 - 161
    # no sex => midpoint constant
    assert c.bmr_mifflin(80, 180, 30, None) == 1780 - 5 - 78


def test_fat_loss_targets_are_moderate_and_protein_high():
    t = c.compute_targets(weight_kg=82, height_cm=175, age=26, sex=c.Sex.male, activity_level=c.ActivityLevel.light,
                          occupation=c.Occupation.desk, goal=c.Goal.fat_loss)
    assert t.calorie_adjustment < 0
    assert abs(t.calorie_adjustment) <= 0.20 * t.tdee + 1
    assert t.protein_g == round(2.0 * 82)
    assert t.calorie_target >= t.calorie_floor
    # macros add up to the target within rounding
    assert abs(t.protein_g * 4 + t.carbs_g * 4 + t.fat_g * 9 - t.calorie_target) < 15


def test_floor_protects_small_sedentary_people():
    t = c.compute_targets(weight_kg=48, height_cm=152, age=55, sex=c.Sex.female, activity_level=c.ActivityLevel.sedentary,
                          occupation=None, goal=c.Goal.weight_loss)
    assert t.calorie_target >= 1200
    assert t.calorie_target >= t.bmr


def test_obese_protein_uses_reference_weight():
    t = c.compute_targets(weight_kg=130, height_cm=170, age=35, sex=c.Sex.male, activity_level=c.ActivityLevel.light,
                          occupation=None, goal=c.Goal.weight_loss, target_weight_kg=85)
    assert t.protein_g < 1.6 * 130  # not dosed on total body weight
    assert t.protein_g == round(1.6 * 85)


def test_muscle_gain_surplus_bounded():
    t = c.compute_targets(weight_kg=65, height_cm=178, age=22, sex=c.Sex.male, activity_level=c.ActivityLevel.moderate,
                          occupation=None, goal=c.Goal.muscle_gain)
    assert 150 <= t.calorie_adjustment <= 350


def test_body_fat_requires_sex_and_reports_range():
    assert c.body_fat_estimate(height_cm=175, weight_kg=80, age=30, sex=None, waist_cm=90) is None
    bf = c.body_fat_estimate(height_cm=175, weight_kg=80, age=30, sex=c.Sex.male, waist_cm=90)
    assert bf["method"].startswith("Relative Fat Mass")
    assert bf["low"] < bf["percent"] < bf["high"]
    assert 15 < bf["percent"] < 30


def test_weeks_to_target_direction():
    assert c.weeks_to_target(80, 75, -0.4) == 12.5
    assert c.weeks_to_target(80, 85, -0.4) is None
