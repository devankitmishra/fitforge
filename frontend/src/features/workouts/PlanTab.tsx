import AddIcon from '@mui/icons-material/Add'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined'
import EditOutlinedIcon from '@mui/icons-material/EditOutlined'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import {
  Alert, Autocomplete, Box, Button, Card, CardContent, Chip, Dialog, DialogActions, DialogContent, DialogTitle, Divider, IconButton, List,
  ListItem, ListItemText, MenuItem, Stack, TextField, Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { api, errorMessage } from '../../api/client'
import type { Exercise, PlanDay, PlanExercise, WorkoutPlan } from '../../api/types'
import { useToast } from '../../components/Toast'
import { EmptyState, ErrorState, LoadingState, SectionCard } from '../../components/ui'
import { titleCase, weekdayShort } from '../../format'
import type { WorkoutDraft } from './LogWorkoutTab'

export const useExercises = () => useQuery({ queryKey: ['exercises'], queryFn: async () => (await api.get<Exercise[]>('/exercises')).data, staleTime: Infinity })

export default function PlanTab({ onStart }: { onStart: (d: WorkoutDraft) => void }) {
  const qc = useQueryClient()
  const toast = useToast()
  const plan = useQuery({ queryKey: ['workout-plan'], queryFn: async () => (await api.get<WorkoutPlan | null>('/plans/active')).data })
  const types = useQuery({ queryKey: ['plan-types'], queryFn: async () => (await api.get<{ plan_type: string; name: string; summary: string }[]>('/plans/types')).data })
  const [type, setType] = useState('')
  const [editing, setEditing] = useState<PlanDay | null>(null)
  const generate = useMutation({
    mutationFn: () => api.post('/plans', type ? { plan_type: type } : {}),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['workout-plan'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); toast('New plan created. Your previous plan was archived.') },
  })

  if (plan.isLoading) return <LoadingState />
  if (plan.isError) return <ErrorState error={plan.error} onRetry={() => plan.refetch()} />
  const p = plan.data
  const todayIdx = (dayjs().day() + 6) % 7

  const switcher = (
    <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1 }}>
      <TextField select label={p ? 'Switch to plan' : 'Plan type'} value={type} onChange={(e) => setType(e.target.value)} sx={{ minWidth: 260 }}>
        <MenuItem value="">Recommended for my goal</MenuItem>
        {types.data?.map((t) => <MenuItem key={t.plan_type} value={t.plan_type}>{t.name}</MenuItem>)}
      </TextField>
      <Button variant={p ? 'outlined' : 'contained'} loading={generate.isPending} onClick={() => generate.mutate()}>{p ? 'Switch plan' : 'Create plan'}</Button>
    </Stack>
  )

  if (!p) return <Card><EmptyState title="No workout plan yet" body="We'll build one from your goal, equipment, experience and schedule." action={switcher} /></Card>

  return (
    <Stack spacing={2}>
      <SectionCard title={p.name} subtitle={`${p.params.days_per_week} days/week · ~${p.params.session_minutes} min · ${p.params.experience} · ${p.params.equipment.map(titleCase).join(', ')}`}>
        <Typography sx={{ mb: 2 }}>{p.summary}</Typography>
        {switcher}
      </SectionCard>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr', xl: '1fr 1fr 1fr' } }}>
        {p.days.map((d) => (
          <Card key={d.id} sx={{ borderColor: d.weekday === todayIdx ? 'primary.main' : undefined, borderWidth: d.weekday === todayIdx ? 2 : 1 }}>
            <CardContent>
              <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
                <Box>
                  <Typography variant="overline" sx={{ color: 'text.secondary' }}>{weekdayShort(d.weekday)}{d.weekday === todayIdx ? ' · today' : ''}</Typography>
                  <Typography variant="subtitle1">{d.title}</Typography>
                </Box>
                <Stack direction="row" sx={{ alignItems: 'center' }}>
                  {d.est_minutes > 0 && <Chip size="small" label={`~${d.est_minutes} min`} />}
                  <IconButton size="small" aria-label="Edit day" onClick={() => setEditing(d)}><EditOutlinedIcon fontSize="small" /></IconButton>
                </Stack>
              </Stack>
              {d.exercises.length > 0 ? (
                <List dense disablePadding>
                  {d.exercises.map((e, i) => (
                    <ListItem key={i} disableGutters>
                      <ListItemText primary={e.name} secondary={`${e.sets} × ${e.reps} · rest ${e.rest_s}s${e.notes ? ` · ${e.notes}` : ''}`} />
                    </ListItem>
                  ))}
                </List>
              ) : (
                <Typography variant="body2" sx={{ color: 'text.secondary', mt: 1 }}>{d.cardio}</Typography>
              )}
              {d.exercises.length > 0 && (
                <Button sx={{ mt: 1 }} size="small" variant={d.weekday === todayIdx ? 'contained' : 'outlined'} startIcon={<PlayArrowIcon />}
                  onClick={() => onStart({ key: `day-${d.id}-${Date.now()}`, name: d.title, plan_day_id: d.id, items: d.exercises.map((e) => ({ exercise_id: e.exercise_id, name: e.name, sets: e.sets, reps: e.reps })) })}>
                  Start workout
                </Button>
              )}
            </CardContent>
          </Card>
        ))}
      </Box>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
        <SectionCard title="How to progress">
          <Stack component="ul" spacing={1} sx={{ pl: 2, m: 0 }}>{p.progression.map((x) => <Typography component="li" key={x} variant="body2">{x}</Typography>)}</Stack>
        </SectionCard>
        <SectionCard title="Cardio & recovery">
          <Stack component="ul" spacing={1} sx={{ pl: 2, m: 0 }}>{p.cardio.map((x) => <Typography component="li" key={x} variant="body2">{x}</Typography>)}</Stack>
        </SectionCard>
      </Box>
      {editing && <EditDayDialog day={editing} onClose={() => setEditing(null)} />}
    </Stack>
  )
}

function EditDayDialog({ day, onClose }: { day: PlanDay; onClose: () => void }) {
  const exercises = useExercises()
  const qc = useQueryClient()
  const [items, setItems] = useState<PlanExercise[]>(day.exercises)
  const [title, setTitle] = useState(day.title)
  const byId = new Map((exercises.data ?? []).map((e) => [e.id, e]))
  const save = useMutation({
    mutationFn: () => api.put(`/plans/days/${day.id}`, { title, exercises: items }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['workout-plan'] }); onClose() },
  })
  const update = (i: number, patch: Partial<PlanExercise>) => setItems(items.map((x, j) => (j === i ? { ...x, ...patch } : x)))
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="md">
      <DialogTitle>Customise {weekdayShort(day.weekday)}</DialogTitle>
      <DialogContent>
        <TextField label="Day name" value={title} onChange={(e) => setTitle(e.target.value)} sx={{ mt: 1, mb: 2, maxWidth: 300 }} />
        <Stack spacing={1.5} divider={<Divider flexItem />}>
          {items.map((it, i) => {
            const current = byId.get(it.exercise_id)
            const sameMove = (exercises.data ?? []).filter((e) => current && e.pattern === current.pattern)
            return (
              <Stack key={i} direction={{ xs: 'column', md: 'row' }} sx={{ gap: 1, alignItems: { md: 'center' } }}>
                <Autocomplete sx={{ flex: 2 }} options={exercises.data ?? []} value={current ?? null} getOptionLabel={(o) => o.name}
                  groupBy={(o) => (sameMove.includes(o) ? 'Same movement' : titleCase(o.category))}
                  isOptionEqualToValue={(a, b) => a.id === b.id}
                  onChange={(_, v) => v && update(i, { exercise_id: v.id, name: v.name, slug: v.slug })}
                  renderInput={(p) => <TextField {...p} label="Exercise" />} />
                <TextField label="Sets" type="number" value={it.sets} onChange={(e) => update(i, { sets: Number(e.target.value) })} sx={{ maxWidth: 80 }} />
                <TextField label="Reps" value={it.reps} onChange={(e) => update(i, { reps: e.target.value })} sx={{ maxWidth: 110 }} />
                <TextField label="Rest (s)" type="number" value={it.rest_s} onChange={(e) => update(i, { rest_s: Number(e.target.value) })} sx={{ maxWidth: 100 }} />
                <IconButton aria-label="Remove" onClick={() => setItems(items.filter((_, j) => j !== i))}><DeleteOutlineIcon /></IconButton>
              </Stack>
            )
          })}
        </Stack>
        <Button startIcon={<AddIcon />} sx={{ mt: 2 }} disabled={!exercises.data}
          onClick={() => { const e = exercises.data![0]; setItems([...items, { exercise_id: e.id, slug: e.slug, name: e.name, sets: 3, reps: '8-12', rest_s: 90, notes: '' }]) }}>
          Add exercise
        </Button>
        {save.isError && <Alert severity="error" sx={{ mt: 2 }}>{errorMessage(save.error)}</Alert>}
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Cancel</Button><Button variant="contained" loading={save.isPending} onClick={() => save.mutate()}>Save day</Button></DialogActions>
    </Dialog>
  )
}
