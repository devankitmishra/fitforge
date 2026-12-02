import { Alert, Autocomplete, Box, Button, Chip, FormControlLabel, MenuItem, Stack, Switch, TextField, Typography } from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, errorMessage } from '../../api/client'
import type { Food, Profile } from '../../api/types'
import { useToast } from '../../components/Toast'
import { ErrorState, LoadingState, PageHeader, SectionCard } from '../../components/ui'
import { EQUIPMENT_LABEL, GOAL_LABEL, titleCase } from '../../format'
import { toggleTheme, useAppDispatch, useAppSelector } from '../../store'

export default function SettingsPage() {
  const q = useQuery({ queryKey: ['profile'], queryFn: async () => (await api.get<Profile>('/profile')).data })
  const foods = useQuery({ queryKey: ['foods', 'all'], queryFn: async () => (await api.get<Food[]>('/foods', { params: { limit: 200 } })).data })
  const [p, setP] = useState<Profile | null>(null)
  useEffect(() => { if (q.data) setP(q.data) }, [q.data])
  const qc = useQueryClient()
  const toast = useToast()
  const navigate = useNavigate()
  const dispatch = useAppDispatch()
  const mode = useAppSelector((s) => s.ui.themeMode)
  const save = useMutation({
    mutationFn: () => api.patch('/profile', {
      target_weight_kg: p!.target_weight_kg, activity_level: p!.activity_level, occupation: p!.occupation, experience: p!.experience, equipment: p!.equipment,
      goal: p!.goal, workout_days_per_week: p!.workout_days_per_week, session_minutes: p!.session_minutes, dietary_pattern: p!.dietary_pattern,
      allergies: p!.allergies, restrictions: p!.restrictions, available_foods: p!.available_foods, disliked_foods: p!.disliked_foods, meals_per_day: p!.meals_per_day,
    }),
    onSuccess: () => { ['profile', 'dashboard', 'diary', 'budget'].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); toast('Saved. Regenerate your plans to apply the changes.') },
  })
  if (q.isLoading || !p) return <LoadingState />
  if (q.isError) return <ErrorState error={q.error} />
  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => setP({ ...p, [k]: v })
  const sel = (foods.data ?? []).filter((f) => p.available_foods.includes(f.slug))

  return (
    <>
      <PageHeader title="Settings" subtitle="Changes update your targets straight away. Regenerate your meal and workout plans afterwards to use them." />
      <Stack spacing={2}>
        <SectionCard title="Goal & training">
          <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr', md: 'repeat(3, 1fr)' } }}>
            <TextField select label="Goal" value={p.goal} onChange={(e) => set('goal', e.target.value as Profile['goal'])}>{Object.entries(GOAL_LABEL).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}</TextField>
            <TextField label="Target weight (kg)" type="number" value={p.target_weight_kg ?? ''} onChange={(e) => set('target_weight_kg', e.target.value ? Number(e.target.value) : null)} />
            <TextField select label="Activity level" value={p.activity_level} onChange={(e) => set('activity_level', e.target.value as Profile['activity_level'])}>
              {['sedentary', 'light', 'moderate', 'active', 'very_active'].map((x) => <MenuItem key={x} value={x}>{titleCase(x)}</MenuItem>)}
            </TextField>
            <TextField select label="Experience" value={p.experience} onChange={(e) => set('experience', e.target.value as Profile['experience'])}>
              {['beginner', 'intermediate', 'advanced'].map((x) => <MenuItem key={x} value={x}>{titleCase(x)}</MenuItem>)}
            </TextField>
            <TextField select label="Workout days/week" value={p.workout_days_per_week} onChange={(e) => set('workout_days_per_week', Number(e.target.value))}>{[1, 2, 3, 4, 5, 6].map((x) => <MenuItem key={x} value={x}>{x}</MenuItem>)}</TextField>
            <TextField label="Session minutes" type="number" value={p.session_minutes} onChange={(e) => set('session_minutes', Number(e.target.value))} />
          </Box>
          <Typography variant="subtitle2" sx={{ mt: 2, mb: 1 }}>Equipment</Typography>
          <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1 }}>
            {Object.entries(EQUIPMENT_LABEL).map(([k, v]) => {
              const on = p.equipment.includes(k)
              return <Chip key={k} label={v} color={on ? 'primary' : 'default'} variant={on ? 'filled' : 'outlined'} onClick={() => set('equipment', on ? p.equipment.filter((x) => x !== k) : [...p.equipment, k])} />
            })}
          </Stack>
        </SectionCard>
        <SectionCard title="Food">
          <Stack spacing={2}>
            <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' } }}>
              <TextField select label="Diet" value={p.dietary_pattern} onChange={(e) => set('dietary_pattern', e.target.value as Profile['dietary_pattern'])}>
                {['non_vegetarian', 'eggetarian', 'vegetarian', 'pescatarian', 'vegan'].map((x) => <MenuItem key={x} value={x}>{titleCase(x)}</MenuItem>)}
              </TextField>
              <TextField select label="Meals per day" value={p.meals_per_day} onChange={(e) => set('meals_per_day', Number(e.target.value))}>{[2, 3, 4, 5, 6].map((x) => <MenuItem key={x} value={x}>{x}</MenuItem>)}</TextField>
            </Box>
            <Autocomplete multiple options={foods.data ?? []} value={sel} getOptionLabel={(o) => o.name} groupBy={(o) => titleCase(o.category)} isOptionEqualToValue={(a, b) => a.slug === b.slug}
              onChange={(_, v) => set('available_foods', v.map((x) => x.slug))} renderInput={(params) => <TextField {...params} label="Available foods" />} />
            <Autocomplete multiple freeSolo options={['milk', 'egg', 'peanut', 'tree_nut', 'gluten', 'soy', 'fish', 'shellfish']} value={p.allergies}
              onChange={(_, v) => set('allergies', v as string[])} renderInput={(params) => <TextField {...params} label="Allergies" />} />
            <Autocomplete multiple freeSolo options={[] as string[]} value={p.disliked_foods} onChange={(_, v) => set('disliked_foods', v as string[])} renderInput={(params) => <TextField {...params} label="Disliked foods" helperText="Press Enter after each" />} />
          </Stack>
        </SectionCard>
        {save.isError && <Alert severity="error">{errorMessage(save.error)}</Alert>}
        <Stack direction="row" sx={{ gap: 1 }}>
          <Button variant="contained" loading={save.isPending} onClick={() => save.mutate()}>Save changes</Button>
          <Button onClick={() => navigate('/onboarding')}>Redo full onboarding</Button>
        </Stack>
        <SectionCard title="Appearance">
          <FormControlLabel control={<Switch checked={mode === 'dark'} onChange={() => dispatch(toggleTheme())} />} label="Dark theme" />
        </SectionCard>
      </Stack>
    </>
  )
}
