import AddIcon from '@mui/icons-material/Add'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined'
import TimerOutlinedIcon from '@mui/icons-material/TimerOutlined'
import { Alert, Autocomplete, Box, Button, Card, CardContent, Chip, IconButton, MenuItem, Stack, TextField, Typography } from '@mui/material'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api, errorMessage } from '../../api/client'
import type { Exercise } from '../../api/types'
import { useToast } from '../../components/Toast'
import { EmptyState, SectionCard } from '../../components/ui'
import { today } from '../../format'
import { useExercises } from './PlanTab'

export type WorkoutDraft = { key: string; name: string; plan_day_id: number | null; items: { exercise_id: number; name: string; sets: number; reps: string }[] }
type SetRow = { weight_kg: string; reps: string }
type Block = { exercise_id: number; name: string; target: string; sets: SetRow[] }

const firstNumber = (reps: string) => reps.match(/\d+/)?.[0] ?? ''

function RestTimer() {
  const [left, setLeft] = useState(0)
  useEffect(() => {
    if (left <= 0) return
    const id = setTimeout(() => setLeft(left - 1), 1000)
    return () => clearTimeout(id)
  }, [left])
  return (
    <Stack direction="row" sx={{ gap: 1, alignItems: 'center' }}>
      <TimerOutlinedIcon fontSize="small" color={left ? 'primary' : 'disabled'} />
      {left > 0 ? <Typography sx={{ fontVariantNumeric: 'tabular-nums', fontWeight: 600 }}>{Math.floor(left / 60)}:{String(left % 60).padStart(2, '0')}</Typography>
        : <Typography variant="body2" sx={{ color: 'text.secondary' }}>Rest timer</Typography>}
      {[60, 90, 120].map((s) => <Chip key={s} size="small" label={`${s}s`} onClick={() => setLeft(s)} />)}
      {left > 0 && <Button size="small" onClick={() => setLeft(0)}>Stop</Button>}
    </Stack>
  )
}

export default function LogWorkoutTab({ initial, onSaved }: { initial: WorkoutDraft | null; onSaved: () => void }) {
  const exercises = useExercises()
  const qc = useQueryClient()
  const toast = useToast()
  const [startedAt] = useState(() => Date.now())
  const [name, setName] = useState(initial?.name ?? 'Workout')
  const [day, setDay] = useState(today())
  const [duration, setDuration] = useState('')
  const [intensity, setIntensity] = useState('moderate')
  const [notes, setNotes] = useState('')
  const [blocks, setBlocks] = useState<Block[]>(
    () => initial?.items.map((i) => ({ exercise_id: i.exercise_id, name: i.name, target: `${i.sets} × ${i.reps}`,
      sets: Array.from({ length: i.sets }, () => ({ weight_kg: '', reps: firstNumber(i.reps) })) })) ?? [],
  )
  const [picker, setPicker] = useState<Exercise | null>(null)

  const elapsedMin = () => Math.max(1, Math.round((Date.now() - startedAt) / 60000))
  const setRow = (b: number, s: number, patch: Partial<SetRow>) =>
    setBlocks(blocks.map((x, i) => (i === b ? { ...x, sets: x.sets.map((r, j) => (j === s ? { ...r, ...patch } : r)) } : x)))

  const filledSets = blocks.flatMap((b) => b.sets.map((s, i) => ({ b, s, i }))).filter(({ s }) => Number(s.reps) > 0)
  const save = useMutation({
    mutationFn: () => api.post('/workouts', {
      performed_on: day, name, plan_day_id: initial?.plan_day_id ?? null, duration_min: Number(duration) || elapsedMin(), intensity, notes: notes || null,
      sets: filledSets.map(({ b, s, i }) => ({ exercise_id: b.exercise_id, set_number: i + 1, weight_kg: Number(s.weight_kg) || 0, reps: Number(s.reps) })),
    }),
    onSuccess: () => {
      for (const k of ['workouts', 'dashboard', 'progress', 'records']) qc.invalidateQueries({ queryKey: [k] })
      toast('Workout saved. Nice work!')
      onSaved()
    },
  })

  return (
    <Stack spacing={2}>
      <SectionCard>
        <Box sx={{ display: 'grid', gap: 1.5, gridTemplateColumns: { xs: '1fr 1fr', md: '2fr 1fr 1fr 1fr' } }}>
          <TextField label="Workout name" value={name} onChange={(e) => setName(e.target.value)} sx={{ gridColumn: { xs: '1 / -1', md: 'auto' } }} />
          <TextField label="Date" type="date" value={day} onChange={(e) => setDay(e.target.value)} />
          <TextField label="Duration (min)" type="number" placeholder="auto" value={duration} onChange={(e) => setDuration(e.target.value)} helperText="Blank = time since you opened this" />
          <TextField select label="Effort" value={intensity} onChange={(e) => setIntensity(e.target.value)}>
            <MenuItem value="light">Light</MenuItem><MenuItem value="moderate">Moderate</MenuItem><MenuItem value="vigorous">Hard</MenuItem>
          </TextField>
        </Box>
        <Box sx={{ mt: 2 }}><RestTimer /></Box>
      </SectionCard>

      {blocks.length === 0 && <Card><EmptyState title="Add your first exercise" body="Or start a workout from your plan or a template." /></Card>}
      {blocks.map((b, bi) => (
        <Card key={bi}>
          <CardContent>
            <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 1 }}>
              <Box><Typography variant="subtitle1">{b.name}</Typography>{b.target && <Typography variant="caption" sx={{ color: 'text.secondary' }}>Target {b.target}</Typography>}</Box>
              <IconButton aria-label="Remove exercise" onClick={() => setBlocks(blocks.filter((_, i) => i !== bi))}><DeleteOutlineIcon /></IconButton>
            </Stack>
            <Stack spacing={1}>
              {b.sets.map((s, si) => (
                <Stack key={si} direction="row" sx={{ gap: 1, alignItems: 'center' }}>
                  <Typography sx={{ width: 44, color: 'text.secondary' }}>Set {si + 1}</Typography>
                  <TextField label="kg" type="number" value={s.weight_kg} onChange={(e) => setRow(bi, si, { weight_kg: e.target.value })} sx={{ maxWidth: 100 }} slotProps={{ htmlInput: { inputMode: 'decimal', step: 0.5 } }} />
                  <TextField label="Reps" type="number" value={s.reps} onChange={(e) => setRow(bi, si, { reps: e.target.value })} sx={{ maxWidth: 90 }} slotProps={{ htmlInput: { inputMode: 'numeric' } }} />
                  {b.sets.length > 1 && <IconButton size="small" aria-label="Remove set" onClick={() => setBlocks(blocks.map((x, i) => (i === bi ? { ...x, sets: x.sets.filter((_, j) => j !== si) } : x)))}><DeleteOutlineIcon fontSize="small" /></IconButton>}
                </Stack>
              ))}
            </Stack>
            <Button size="small" startIcon={<AddIcon />} sx={{ mt: 1 }}
              onClick={() => setBlocks(blocks.map((x, i) => (i === bi ? { ...x, sets: [...x.sets, { ...x.sets[x.sets.length - 1] ?? { weight_kg: '', reps: '' } }] } : x)))}>Add set</Button>
          </CardContent>
        </Card>
      ))}

      <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1 }}>
        <Autocomplete sx={{ flex: 1 }} options={exercises.data ?? []} value={picker} onChange={(_, v) => setPicker(v)} getOptionLabel={(o) => o.name}
          groupBy={(o) => o.category} isOptionEqualToValue={(a, b) => a.id === b.id} renderInput={(p) => <TextField {...p} label="Add exercise" />} />
        <Button variant="outlined" disabled={!picker} onClick={() => { setBlocks([...blocks, { exercise_id: picker!.id, name: picker!.name, target: '', sets: [{ weight_kg: '', reps: '' }] }]); setPicker(null) }}>Add</Button>
      </Stack>
      <TextField label="Notes (optional)" multiline minRows={2} value={notes} onChange={(e) => setNotes(e.target.value)} />
      {save.isError && <Alert severity="error">{errorMessage(save.error)}</Alert>}
      <Box><Button variant="contained" size="large" disabled={!filledSets.length} loading={save.isPending} onClick={() => save.mutate()}>Finish & save ({filledSets.length} sets)</Button></Box>
    </Stack>
  )
}
