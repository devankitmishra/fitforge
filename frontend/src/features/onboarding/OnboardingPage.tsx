import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import {
  Alert, Autocomplete, Box, Button, Card, CardContent, Chip, Container, FormControlLabel, MenuItem, Radio, RadioGroup, Slider, Stack,
  Step, StepLabel, Stepper, TextField, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, errorMessage } from '../../api/client'
import type { FitnessSummary, Food, Onboarding } from '../../api/types'
import { EstimateBadge, GridBox, StatCard } from '../../components/ui'
import { EQUIPMENT_LABEL, GOAL_LABEL, n0, titleCase } from '../../format'
import { useAppSelector, userUpdated, useAppDispatch } from '../../store'

const STEPS = ['About you', 'Goal & lifestyle', 'Training', 'Food', 'Review']
const ALLERGENS = ['milk', 'egg', 'peanut', 'tree_nut', 'gluten', 'soy', 'fish', 'shellfish']

const initial = (name: string): Onboarding => ({
  name, age: 25, sex: null, height_cm: 170, weight_kg: 70, target_weight_kg: null, waist_cm: null,
  activity_level: 'light', occupation: 'desk', experience: 'beginner', equipment: ['none'], goal: 'general_fitness',
  workout_days_per_week: 3, session_minutes: 45, workout_time: 'evening', wake_time: '07:00', sleep_time: '23:00',
  dietary_pattern: 'non_vegetarian', allergies: [], restrictions: [], available_foods: [], preferred_foods: [], disliked_foods: [],
  budget: null, cooking_minutes: 30, meals_per_day: 4,
})

function Field({ label, children, help }: { label: string; children: ReactNode; help?: string }) {
  return (
    <Box>
      <Typography variant="subtitle2" sx={{ mb: 1 }}>{label}</Typography>
      {children}
      {help && <Typography variant="caption" sx={{ color: 'text.secondary', display: 'block', mt: 0.5 }}>{help}</Typography>}
    </Box>
  )
}

const num = (v: string) => (v === '' ? null : Number(v))

export default function OnboardingPage() {
  const user = useAppSelector((s) => s.auth.user)
  const dispatch = useAppDispatch()
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [f, setF] = useState<Onboarding>(() => initial(user?.name ?? ''))
  const set = <K extends keyof Onboarding>(k: K, v: Onboarding[K]) => setF((p) => ({ ...p, [k]: v }))

  const foods = useQuery({ queryKey: ['foods', 'all'], queryFn: async () => (await api.get<Food[]>('/foods', { params: { limit: 200 } })).data })
  const foodBySlug = new Map((foods.data ?? []).map((x) => [x.slug, x]))

  const submit = useMutation({
    mutationFn: async () => {
      const summary = (await api.put<FitnessSummary>('/profile/onboarding', f)).data
      // Build a starting point straight away: rule-based, so it's instant and works without AI keys.
      await Promise.allSettled([
        api.post('/plans', {}),
        api.post('/meal-plans', { kind: 'daily', use_ai: false }),
        api.post('/reminders/defaults'),
      ])
      return summary
    },
    onSuccess: () => dispatch(userUpdated({ onboarding_complete: true, name: f.name })),
  })

  const stepValid = [
    f.name.trim() && f.age >= 16 && f.age <= 90 && f.height_cm >= 120 && f.height_cm <= 230 && f.weight_kg >= 30 && f.weight_kg <= 300,
    !!f.goal,
    f.equipment.length > 0,
    f.available_foods.length >= 3,
    true,
  ]

  if (submit.data) return <Summary s={submit.data} onDone={() => navigate('/', { replace: true })} />

  return (
    <Container maxWidth="md" sx={{ py: { xs: 3, md: 6 } }}>
      <Typography variant="h4">Let's build your plan</Typography>
      <Typography sx={{ color: 'text.secondary', mb: 3 }}>Your answers set your calorie targets, workouts and meal plans. You can change them later.</Typography>
      <Stepper activeStep={step} alternativeLabel sx={{ mb: 3, display: { xs: 'none', sm: 'flex' } }}>
        {STEPS.map((s) => <Step key={s}><StepLabel>{s}</StepLabel></Step>)}
      </Stepper>
      <Typography sx={{ display: { sm: 'none' }, mb: 2, color: 'text.secondary' }}>Step {step + 1} of {STEPS.length}: {STEPS[step]}</Typography>
      <Card>
        <CardContent sx={{ p: { xs: 2.5, md: 4 } }}>
          {step === 0 && (
            <Stack spacing={3}>
              <TextField label="Name" value={f.name} onChange={(e) => set('name', e.target.value)} />
              <GridBox min={180}>
                <TextField label="Age" type="number" value={f.age} onChange={(e) => set('age', Number(e.target.value))} error={f.age < 16 || f.age > 90} helperText={f.age < 16 ? 'FitForge is for ages 16+' : ' '} />
                <TextField label="Height (cm)" type="number" value={f.height_cm} onChange={(e) => set('height_cm', Number(e.target.value))} />
                <TextField label="Current weight (kg)" type="number" value={f.weight_kg} onChange={(e) => set('weight_kg', Number(e.target.value))} />
                <TextField label="Target weight (kg)" type="number" value={f.target_weight_kg ?? ''} onChange={(e) => set('target_weight_kg', num(e.target.value))} helperText="Optional" />
                <TextField label="Waist (cm)" type="number" value={f.waist_cm ?? ''} onChange={(e) => set('waist_cm', num(e.target.value))} helperText="Optional: improves the body-fat estimate" />
              </GridBox>
              <Field label="Sex (used by calorie formulas)" help="Optional. Without it we use an averaged formula and can't estimate body fat.">
                <ToggleButtonGroup exclusive size="small" value={f.sex ?? 'skip'} onChange={(_, v) => v && set('sex', v === 'skip' ? null : v)}>
                  <ToggleButton value="male">Male</ToggleButton>
                  <ToggleButton value="female">Female</ToggleButton>
                  <ToggleButton value="skip">Prefer not to say</ToggleButton>
                </ToggleButtonGroup>
              </Field>
            </Stack>
          )}

          {step === 1 && (
            <Stack spacing={3}>
              <Field label="Primary goal">
                <RadioGroup value={f.goal} onChange={(e) => set('goal', e.target.value as Onboarding['goal'])}>
                  <GridBox min={220} gap={0.5}>
                    {Object.entries(GOAL_LABEL).map(([k, v]) => <FormControlLabel key={k} value={k} control={<Radio />} label={v} />)}
                  </GridBox>
                </RadioGroup>
              </Field>
              <GridBox min={220}>
                <TextField select label="Activity level (exercise)" value={f.activity_level} onChange={(e) => set('activity_level', e.target.value as Onboarding['activity_level'])}>
                  <MenuItem value="sedentary">Sedentary: little or no exercise</MenuItem>
                  <MenuItem value="light">Light: 1-3 sessions/week</MenuItem>
                  <MenuItem value="moderate">Moderate: 3-5 sessions/week</MenuItem>
                  <MenuItem value="active">Active: 6-7 sessions/week</MenuItem>
                  <MenuItem value="very_active">Very active: hard daily training</MenuItem>
                </TextField>
                <TextField select label="Occupation / daily movement" value={f.occupation ?? ''} onChange={(e) => set('occupation', (e.target.value || null) as Onboarding['occupation'])}>
                  <MenuItem value="desk">Mostly sitting (desk job, student)</MenuItem>
                  <MenuItem value="mixed">Mixed sitting and walking</MenuItem>
                  <MenuItem value="standing">Mostly standing (teacher, retail)</MenuItem>
                  <MenuItem value="manual">Physical / manual work</MenuItem>
                </TextField>
                <TextField select label="Training experience" value={f.experience} onChange={(e) => set('experience', e.target.value as Onboarding['experience'])}>
                  <MenuItem value="beginner">Beginner (under 6 months)</MenuItem>
                  <MenuItem value="intermediate">Intermediate (6 months to 2 years)</MenuItem>
                  <MenuItem value="advanced">Advanced (2+ years)</MenuItem>
                </TextField>
              </GridBox>
            </Stack>
          )}

          {step === 2 && (
            <Stack spacing={3}>
              <Field label="Equipment you can use" help="We'll only suggest exercises you can actually do.">
                <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1 }}>
                  {Object.entries(EQUIPMENT_LABEL).map(([k, v]) => {
                    const on = f.equipment.includes(k)
                    return <Chip key={k} label={v} color={on ? 'primary' : 'default'} variant={on ? 'filled' : 'outlined'}
                      onClick={() => set('equipment', on ? f.equipment.filter((x) => x !== k) : [...f.equipment.filter((x) => !(k !== 'none' && x === 'none')), k])} />
                  })}
                </Stack>
              </Field>
              <Field label={`Workout days per week: ${f.workout_days_per_week}`}>
                <Slider min={1} max={6} step={1} marks value={f.workout_days_per_week} onChange={(_, v) => set('workout_days_per_week', v as number)} sx={{ maxWidth: 400 }} />
              </Field>
              <Field label={`Time per session: ${f.session_minutes} min`}>
                <Slider min={20} max={120} step={5} value={f.session_minutes} onChange={(_, v) => set('session_minutes', v as number)} sx={{ maxWidth: 400 }} />
              </Field>
              <GridBox min={180}>
                <TextField select label="Preferred workout time" value={f.workout_time ?? 'flexible'} onChange={(e) => set('workout_time', e.target.value as Onboarding['workout_time'])}>
                  {['morning', 'afternoon', 'evening', 'flexible'].map((x) => <MenuItem key={x} value={x}>{titleCase(x)}</MenuItem>)}
                </TextField>
                <TextField label="Wake-up time" type="time" value={f.wake_time ?? ''} onChange={(e) => set('wake_time', e.target.value || null)} />
                <TextField label="Bedtime" type="time" value={f.sleep_time ?? ''} onChange={(e) => set('sleep_time', e.target.value || null)} />
              </GridBox>
            </Stack>
          )}

          {step === 3 && (
            <Stack spacing={3}>
              <Alert severity="info">Meal plans use <b>only</b> the foods you pick here, so choose what you actually have at home or can easily buy.</Alert>
              <GridBox min={200}>
                <TextField select label="Diet" value={f.dietary_pattern} onChange={(e) => set('dietary_pattern', e.target.value as Onboarding['dietary_pattern'])}>
                  {['non_vegetarian', 'eggetarian', 'vegetarian', 'pescatarian', 'vegan'].map((x) => <MenuItem key={x} value={x}>{titleCase(x)}</MenuItem>)}
                </TextField>
                <TextField select label="Meals per day" value={f.meals_per_day} onChange={(e) => set('meals_per_day', Number(e.target.value))}>
                  {[2, 3, 4, 5, 6].map((x) => <MenuItem key={x} value={x}>{x}</MenuItem>)}
                </TextField>
                <TextField select label="Food budget" value={f.budget ?? ''} onChange={(e) => set('budget', (e.target.value || null) as Onboarding['budget'])}>
                  <MenuItem value="">Prefer not to say</MenuItem>
                  <MenuItem value="low">Tight</MenuItem><MenuItem value="medium">Moderate</MenuItem><MenuItem value="high">Flexible</MenuItem>
                </TextField>
                <TextField select label="Cooking time per meal" value={f.cooking_minutes} onChange={(e) => set('cooking_minutes', Number(e.target.value))}>
                  {[0, 10, 20, 30, 45, 60].map((x) => <MenuItem key={x} value={x}>{x === 0 ? "I don't cook" : `Up to ${x} min`}</MenuItem>)}
                </TextField>
              </GridBox>
              <FoodPicker label="Foods you commonly have (pick at least 3)" foods={foods.data ?? []} value={f.available_foods} onChange={(v) => set('available_foods', v)} loading={foods.isLoading} />
              <FoodPicker label="Favourites (optional)" foods={(foods.data ?? []).filter((x) => f.available_foods.includes(x.slug))} value={f.preferred_foods} onChange={(v) => set('preferred_foods', v)} />
              <Field label="Allergies">
                <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1 }}>
                  {ALLERGENS.map((a) => {
                    const on = f.allergies.includes(a)
                    return <Chip key={a} label={titleCase(a)} color={on ? 'error' : 'default'} variant={on ? 'filled' : 'outlined'} onClick={() => set('allergies', on ? f.allergies.filter((x) => x !== a) : [...f.allergies, a])} />
                  })}
                </Stack>
              </Field>
              <GridBox min={260}>
                <FreeChips label="Other restrictions" placeholder="e.g. no beef, lactose" value={f.restrictions} onChange={(v) => set('restrictions', v)} />
                <FreeChips label="Foods you dislike" placeholder="e.g. mushroom, bitter gourd" value={f.disliked_foods} onChange={(v) => set('disliked_foods', v)} />
              </GridBox>
            </Stack>
          )}

          {step === 4 && (
            <Stack spacing={1.5}>
              <Typography variant="subtitle1">Check your answers</Typography>
              {[
                ['You', `${f.name}, ${f.age} y, ${f.height_cm} cm, ${f.weight_kg} kg${f.target_weight_kg ? ` → ${f.target_weight_kg} kg` : ''}`],
                ['Goal', GOAL_LABEL[f.goal]],
                ['Training', `${f.workout_days_per_week}×/week, ${f.session_minutes} min, ${f.experience}; ${f.equipment.map((e) => EQUIPMENT_LABEL[e]).join(', ')}`],
                ['Food', `${titleCase(f.dietary_pattern)}, ${f.meals_per_day} meals/day, ${f.available_foods.length} available foods${f.allergies.length ? `; allergies: ${f.allergies.join(', ')}` : ''}`],
              ].map(([k, v]) => (
                <Stack key={k} direction="row" sx={{ gap: 2 }}><Typography sx={{ width: 90, color: 'text.secondary' }}>{k}</Typography><Typography>{v}</Typography></Stack>
              ))}
              {submit.isError && <Alert severity="error">{errorMessage(submit.error)}</Alert>}
            </Stack>
          )}

          <Stack direction="row" sx={{ justifyContent: 'space-between', mt: 4 }}>
            <Button disabled={step === 0} onClick={() => setStep(step - 1)}>Back</Button>
            {step < STEPS.length - 1 ? (
              <Button variant="contained" disabled={!stepValid[step]} onClick={() => setStep(step + 1)}>Continue</Button>
            ) : (
              <Button variant="contained" loading={submit.isPending} onClick={() => submit.mutate()}>Create my plan</Button>
            )}
          </Stack>
        </CardContent>
      </Card>
      {step === 3 && f.available_foods.length > 0 && (
        <Typography variant="caption" sx={{ color: 'text.secondary', mt: 1, display: 'block' }}>
          Selected: {f.available_foods.map((s) => foodBySlug.get(s)?.name ?? s).join(', ')}
        </Typography>
      )}
    </Container>
  )
}

function FoodPicker({ label, foods, value, onChange, loading }: { label: string; foods: Food[]; value: string[]; onChange: (v: string[]) => void; loading?: boolean }) {
  const selected = foods.filter((x) => value.includes(x.slug))
  return (
    <Autocomplete
      multiple loading={loading} options={foods} value={selected} groupBy={(o) => titleCase(o.category)}
      getOptionLabel={(o) => o.name} isOptionEqualToValue={(a, b) => a.slug === b.slug}
      onChange={(_, v) => onChange(v.map((x) => x.slug))}
      renderInput={(params) => <TextField {...params} label={label} placeholder="Search foods…" />}
    />
  )
}

function FreeChips({ label, placeholder, value, onChange }: { label: string; placeholder: string; value: string[]; onChange: (v: string[]) => void }) {
  return (
    <Autocomplete multiple freeSolo options={[] as string[]} value={value} onChange={(_, v) => onChange(v as string[])}
      renderInput={(params) => <TextField {...params} label={label} placeholder={placeholder} helperText="Press Enter after each item" />} />
  )
}

function Summary({ s, onDone }: { s: FitnessSummary; onDone: () => void }) {
  const t = s.targets
  return (
    <Container maxWidth="md" sx={{ py: { xs: 3, md: 6 } }}>
      <Stack direction="row" sx={{ alignItems: 'center', gap: 1, mb: 1 }}>
        <CheckCircleIcon color="primary" />
        <Typography variant="h4">Your fitness profile</Typography>
      </Stack>
      <Typography sx={{ color: 'text.secondary', mb: 3 }}>
        We've created a workout plan, a meal plan for today and some reminders. You can adjust everything from the dashboard.
      </Typography>
      <GridBox min={190}>
        <StatCard label="Daily calories" value={n0(t.calorie_target)} unit="kcal" estimate hint={`${t.calorie_adjustment > 0 ? '+' : ''}${n0(t.calorie_adjustment)} vs maintenance`} />
        <StatCard label="Maintenance (TDEE)" value={n0(t.tdee)} unit="kcal" estimate hint={`BMR ${n0(t.bmr)} kcal`} />
        <StatCard label="Protein" value={t.protein_g} unit="g/day" hint={`Carbs ${t.carbs_g} g · Fat ${t.fat_g} g`} />
        <StatCard label="BMI" value={s.bmi} hint={titleCase(s.bmi_category)} />
        {s.body_fat && <StatCard label="Body fat" value={`${s.body_fat.low}–${s.body_fat.high}`} unit="%" estimate hint={s.body_fat.method} />}
        <StatCard label="Water" value={(t.water_ml / 1000).toFixed(2)} unit="L/day" />
        {s.weeks_to_target && <StatCard label="Time to target" value={`~${Math.round(s.weeks_to_target)}`} unit="weeks" estimate hint={`${t.expected_kg_per_week} kg/week`} />}
      </GridBox>
      <Stack spacing={1} sx={{ mt: 3 }}>
        {s.warnings.map((w) => <Alert key={w} severity="warning">{w}</Alert>)}
        <Alert severity="info" icon={<EstimateBadge />}>{s.disclaimer}</Alert>
      </Stack>
      <Button variant="contained" size="large" sx={{ mt: 3 }} onClick={onDone}>Go to my dashboard</Button>
    </Container>
  )
}
