// Mirrors the FastAPI response models. Keep in sync with backend schemas.

export type Macros = { kcal: number; protein: number; carbs: number; fat: number; fiber: number }

export type User = { id: number; email: string; name: string; onboarding_complete: boolean }
export type TokenOut = { access_token: string; user: User }

export type Goal = 'weight_loss' | 'fat_loss' | 'muscle_gain' | 'maintenance' | 'general_fitness' | 'strength' | 'endurance'

export type Onboarding = {
  name: string
  age: number
  sex: 'male' | 'female' | null
  height_cm: number
  weight_kg: number
  target_weight_kg: number | null
  waist_cm: number | null
  activity_level: 'sedentary' | 'light' | 'moderate' | 'active' | 'very_active'
  occupation: 'desk' | 'mixed' | 'standing' | 'manual' | null
  experience: 'beginner' | 'intermediate' | 'advanced'
  equipment: string[]
  goal: Goal
  workout_days_per_week: number
  session_minutes: number
  workout_time: 'morning' | 'afternoon' | 'evening' | 'flexible' | null
  wake_time: string | null
  sleep_time: string | null
  dietary_pattern: 'vegan' | 'vegetarian' | 'eggetarian' | 'pescatarian' | 'non_vegetarian'
  allergies: string[]
  restrictions: string[]
  available_foods: string[]
  preferred_foods: string[]
  disliked_foods: string[]
  budget: 'low' | 'medium' | 'high' | null
  cooking_minutes: number
  meals_per_day: number
}
export type Profile = Omit<Onboarding, 'name'>

export type Targets = {
  bmr: number
  tdee: number
  calorie_target: number
  calorie_adjustment: number
  calorie_floor: number
  floor_applied: boolean
  expected_kg_per_week: number
  protein_g: number
  carbs_g: number
  fat_g: number
  fiber_g: number
  water_ml: number
}
export type BodyFat = { percent: number; low: number; high: number; method: string }
export type FitnessSummary = {
  bmi: number
  bmi_category: string
  body_fat: BodyFat | null
  targets: Targets
  weeks_to_target: number | null
  recommended_plan: string
  warnings: string[]
  disclaimer: string
}

export type Food = {
  id: number
  slug: string
  name: string
  category: string
  source: string
  kcal: number
  protein: number
  carbs: number
  fat: number
  fiber: number
  diet: string
  allergens: string[]
  units: Record<string, number>
}

export type FoodLog = Macros & {
  id: number
  logged_on: string
  meal: string
  food_id: number | null
  name: string
  quantity: number
  unit: string
  grams: number
  kcal_low: number | null
  kcal_high: number | null
  method: string
  is_estimate: boolean
  is_social_event: boolean
  note: string | null
}
export type FoodEstimate = Macros & {
  name: string
  grams: number
  kcal_low: number
  kcal_high: number
  notes: string
  disclaimer: string
}
export type Diary = {
  day: string
  meals: { meal: string; entries: FoodLog[]; totals: Macros }[]
  totals: Macros
  targets: Macros
  remaining: Macros
  has_estimates: boolean
}

export type Recipe = {
  id: number
  name: string
  kind: 'recipe' | 'saved_meal'
  servings: number
  instructions: string | null
  items: { food_id: number; name: string; quantity: number; unit: string; grams: number }[]
  total: Macros
  per_serving: Macros
}

export type PlanItem = Macros & { food_id: number; slug: string; name: string; grams: number; quantity: number; unit: string }
export type PlanMeal = Macros & { id: number; slot: string; name: string; items: PlanItem[] }
export type MealPlan = {
  id: number
  kind: 'daily' | 'weekly'
  start_date: string
  source: 'ai' | 'rules'
  targets: Macros
  notes: string | null
  days: { day_index: number; meals: PlanMeal[]; totals: Macros | null }[]
}
export type Job = { id: number; kind: string; status: 'queued' | 'running' | 'done' | 'failed'; result: Record<string, unknown> | null; error: string | null }

export type DraftItem = Macros & {
  food_id: number
  name: string
  detected_name: string | null
  quantity: number
  unit: string
  grams: number
  grams_low: number
  grams_high: number
  kcal_low: number
  kcal_high: number
  confidence: number
  source: 'user' | 'image'
  is_estimate: boolean
  portion_description?: string
}
export type FoodImageDraft = {
  mock: boolean
  items: DraftItem[]
  unmatched: string[]
  total_kcal_low: number
  total_kcal_high: number
  total_mid: Macros
  notes: string
  disclaimer: string
}

export type BudgetDay = { day: string; status: string; consumed: number; target: number; suggested_target?: number; social_event: boolean }
export type WeekBudget = {
  week_start: string
  daily_target: number
  weekly_target: number
  spent_or_committed: number
  remaining: number
  remaining_days: number
  suggested_daily_target: number
  safety_floor: number
  unallocated_kcal: number
  message: string
  days: BudgetDay[]
}
export type MonthOverview = {
  start: string
  end: string
  logged_days: number
  total_days: number
  average_intake: number | null
  total_vs_target: number
  estimated_total_balance: number
  estimated_weight_effect_kg: number
  days_within_10pct: number
  social_events: number
  days: { day: string; consumed: number; target: number; vs_target: number; balance_vs_maintenance: number; social_event: boolean }[]
}

export type Exercise = {
  id: number
  slug: string
  name: string
  category: string
  pattern: string
  equipment: string[]
  level: number
  muscles: string[]
  steps: string[]
  tip: string
  mistake: string
}
export type PlanExercise = { exercise_id: number; slug: string; name: string; sets: number; reps: string; rest_s: number; notes: string }
export type PlanDay = { id: number; weekday: number; title: string; focus: string; est_minutes: number; exercises: PlanExercise[]; cardio: string | null }
export type WorkoutPlan = {
  id: number
  plan_type: string
  name: string
  status: string
  summary: string
  progression: string[]
  cardio: string[]
  params: { experience: string; equipment: string[]; days_per_week: number; session_minutes: number }
  days: PlanDay[]
}
export type SetLog = { id: number; exercise_id: number; exercise_name: string; category: string; set_number: number; weight_kg: number; reps: number; rest_s: number | null; rpe: number | null }
export type Session = { id: number; performed_on: string; name: string; plan_day_id: number | null; duration_min: number; kcal_estimated: number; notes: string | null; total_volume_kg: number; sets: SetLog[] }
export type Template = { id: number; name: string; items: { exercise_id: number; exercise_name: string; sets: number; reps: string; rest_s: number }[] }
export type ExerciseProgress = {
  exercise_id: number
  exercise_name: string
  is_bodyweight: boolean
  history: { day: string; best_weight: number; best_reps: number; e1rm: number; volume: number; sets: number }[]
  personal_records: { max_weight: number; best_e1rm: number; max_session_volume: number; max_reps: number }
}
export type Cardio = {
  id: number
  performed_on: string
  activity: string
  intensity: string
  duration_min: number
  distance_km: number | null
  steps: number | null
  reps: number | null
  notes: string | null
  avg_speed_kmh: number | null
  pace_min_per_km: number | null
  met: number
  kcal_estimated: number
}
export type BodyMetric = { id: number; measured_on: string; weight_kg: number | null; waist_cm: number | null; chest_cm: number | null; hips_cm: number | null; arm_cm: number | null; thigh_cm: number | null }

export type StrengthRow = { exercise_id: number; exercise_name: string; sessions: number; first: number; last: number; change_pct: number | null; metric: string }
export type WeightTrend = { days: number; entries: { day: string; weight_kg: number }[]; trend: { day: string; trend: number }[]; trend_change_kg: number | null; kg_per_week: number | null; enough_data: boolean }
export type Dashboard = {
  today: string
  summary: FitnessSummary
  profile: { name_goal: string; weight_kg: number; target_weight_kg: number | null }
  nutrition_today: Macros & { target: number; remaining: number; balance_vs_target: number }
  water: { ml: number; target_ml: number }
  activity_today: {
    steps: number
    steps_source: string | null
    workout_minutes: number
    cardio_minutes: number
    burned: { exercise_kcal_estimated: number; steps_kcal_estimated: number; measured: number | null; note: string }
    strength_sets_today: number
  }
  charts: {
    weight: WeightTrend
    intake_vs_target: { day: string; kcal: number | null; target: number }[]
    weekly: { week_start: string; logged_days: number; avg_balance_vs_maintenance: number | null; workouts: number; planned: number }[]
  }
  measurement_changes_90d: Record<string, { first: number; last: number; change: number } | null>
  recent_strength: StrengthRow[]
}
export type Report = {
  start: string
  end: string
  days: number
  weight: { start: number | null; end: number | null; change_kg: number | null; entries: number }
  body_fat_estimate: { start: number | null; end: number | null; note: string }
  nutrition: { logged_days: number; avg_kcal: number | null; avg_protein_g: number | null; kcal_target: number; protein_target: number; days_on_target: number }
  training: { sessions: number; minutes: number; planned_sessions: number; consistency_pct: number; strength: StrengthRow[] }
  cardio: { sessions: number; minutes: number; distance_km: number; kcal_estimated: number }
  steps: { days_logged: number; avg: number | null }
  goal_completion_pct: number | null
}
export type CoachMsg = { id: number; role: 'user' | 'assistant'; content: string; tools_used: string[]; created_at: string }
export type Reminder = { id: number; kind: string; label: string; time: string; days: number[]; enabled: boolean }
