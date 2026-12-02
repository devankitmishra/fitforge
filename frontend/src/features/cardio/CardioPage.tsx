import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined'
import DirectionsWalkIcon from '@mui/icons-material/DirectionsWalk'
import {
  Alert, Box, Button, IconButton, MenuItem, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ReferenceLine, Tooltip, XAxis, YAxis } from 'recharts'
import { api, errorMessage } from '../../api/client'
import type { Cardio } from '../../api/types'
import { ChartBox, useChartStyle } from '../../components/charts'
import { useToast } from '../../components/Toast'
import { EmptyState, EstimateBadge, LoadingState, PageHeader, SectionCard } from '../../components/ui'
import { n0, n1, titleCase, today } from '../../format'
import { chartColors } from '../../theme'

const ACTIVITIES = ['walking', 'running', 'cycling', 'skipping', 'treadmill', 'other'] as const

export default function CardioPage() {
  return (
    <>
      <PageHeader title="Cardio & steps" subtitle="Calories burned are estimates from activity type, duration and your weight (MET method)." />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1.3fr 1fr' }, alignItems: 'start' }}>
        <LogCardio />
        <Steps />
      </Box>
      <Box sx={{ mt: 2 }}><CardioHistory /></Box>
    </>
  )
}

function LogCardio() {
  const qc = useQueryClient()
  const toast = useToast()
  const [f, setF] = useState({ performed_on: today(), activity: 'walking' as (typeof ACTIVITIES)[number], intensity: 'moderate', duration_min: '30', distance_km: '', steps: '', reps: '', notes: '' })
  const set = (k: keyof typeof f, v: string) => setF({ ...f, [k]: v })
  const num = (v: string) => (v === '' ? null : Number(v))
  const m = useMutation({
    mutationFn: async () => (await api.post<Cardio>('/cardio', { ...f, duration_min: Number(f.duration_min), distance_km: num(f.distance_km), steps: num(f.steps), reps: num(f.reps), notes: f.notes || null })).data,
    onSuccess: (c) => { qc.invalidateQueries({ queryKey: ['cardio'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); toast(`Logged. About ${n0(c.kcal_estimated)} kcal burned (estimate)`) },
  })
  const showDistance = ['walking', 'running', 'cycling', 'treadmill'].includes(f.activity)
  return (
    <SectionCard title="Log cardio">
      <Stack spacing={2}>
        <ToggleButtonGroup exclusive size="small" value={f.activity} onChange={(_, v) => v && set('activity', v)} sx={{ flexWrap: 'wrap' }}>
          {ACTIVITIES.map((a) => <ToggleButton key={a} value={a}>{titleCase(a)}</ToggleButton>)}
        </ToggleButtonGroup>
        <Box sx={{ display: 'grid', gap: 1.5, gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))' }}>
          <TextField label="Date" type="date" value={f.performed_on} onChange={(e) => set('performed_on', e.target.value)} />
          <TextField label="Duration (min)" type="number" value={f.duration_min} onChange={(e) => set('duration_min', e.target.value)} />
          <TextField select label="Intensity" value={f.intensity} onChange={(e) => set('intensity', e.target.value)}>
            <MenuItem value="light">Light</MenuItem><MenuItem value="moderate">Moderate</MenuItem><MenuItem value="vigorous">Vigorous</MenuItem>
          </TextField>
          {showDistance && <TextField label="Distance (km)" type="number" value={f.distance_km} onChange={(e) => set('distance_km', e.target.value)} helperText="Improves the estimate" />}
          {['walking', 'running', 'treadmill'].includes(f.activity) && <TextField label="Steps" type="number" value={f.steps} onChange={(e) => set('steps', e.target.value)} />}
          {f.activity === 'skipping' && <TextField label="Skips (reps)" type="number" value={f.reps} onChange={(e) => set('reps', e.target.value)} />}
        </Box>
        <TextField label="Notes" value={f.notes} onChange={(e) => set('notes', e.target.value)} />
        {m.isError && <Alert severity="error">{errorMessage(m.error)}</Alert>}
        <Box><Button variant="contained" disabled={!(Number(f.duration_min) > 0)} loading={m.isPending} onClick={() => m.mutate()}>Save activity</Button></Box>
      </Stack>
    </SectionCard>
  )
}

function Steps() {
  const qc = useQueryClient()
  const s = useChartStyle()
  const start = dayjs().subtract(13, 'day').format('YYYY-MM-DD')
  const q = useQuery({ queryKey: ['steps'], queryFn: async () => (await api.get<{ day: string; steps: number }[]>('/metrics/steps', { params: { start, end: today() } })).data })
  const [day, setDay] = useState(today())
  const [steps, setSteps] = useState('')
  const m = useMutation({
    mutationFn: () => api.put('/metrics/steps', { day, steps: Number(steps) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['steps'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); setSteps('') },
  })
  const byDay = new Map((q.data ?? []).map((x) => [x.day, x.steps]))
  const data = Array.from({ length: 14 }, (_, i) => { const d = dayjs(start).add(i, 'day'); return { day: d.format('D'), steps: byDay.get(d.format('YYYY-MM-DD')) ?? 0 } })
  return (
    <SectionCard title="Daily steps" action={<DirectionsWalkIcon color="primary" />}>
      <Alert severity="info" sx={{ mb: 2 }}>
        Web browsers can't read your phone's step counter, so enter the number from your phone's health app or watch.
        Automatic sync with Android Health Connect and Apple HealthKit is planned for a mobile version.
      </Alert>
      <Stack direction="row" sx={{ gap: 1 }}>
        <TextField label="Date" type="date" value={day} onChange={(e) => setDay(e.target.value)} />
        <TextField label="Steps" type="number" value={steps} onChange={(e) => setSteps(e.target.value)} />
        <Button variant="outlined" disabled={steps === ''} loading={m.isPending} onClick={() => m.mutate()}>Save</Button>
      </Stack>
      <Box sx={{ mt: 2 }}>
        <ChartBox height={180}>
          <BarChart data={data} margin={{ left: -12, right: 4, top: 8 }}>
            <CartesianGrid {...s.grid} />
            <XAxis dataKey="day" {...s.axis} />
            <YAxis {...s.axis} />
            <Tooltip {...s.tooltip} formatter={(v) => [n0(v as number), 'steps']} />
            <ReferenceLine y={8000} stroke={chartColors.carbs} strokeDasharray="4 4" />
            <Bar dataKey="steps" fill={chartColors.kcal} radius={[4, 4, 0, 0]} />
          </BarChart>
        </ChartBox>
      </Box>
    </SectionCard>
  )
}

function CardioHistory() {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['cardio'], queryFn: async () => (await api.get<Cardio[]>('/cardio')).data })
  const del = useMutation({ mutationFn: (id: number) => api.delete(`/cardio/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ['cardio'] }) })
  return (
    <SectionCard title="Recent cardio" subtitle="Last 90 days" action={<EstimateBadge title="Calories use MET values: MET × weight × hours. Individual error can be 20-30%." />}>
      {q.isLoading ? <LoadingState rows={2} /> : !q.data?.length ? <EmptyState title="No cardio logged yet" /> : (
        <Box sx={{ overflowX: 'auto' }}>
          <Table size="small">
            <TableHead><TableRow>
              <TableCell>Date</TableCell><TableCell>Activity</TableCell><TableCell align="right">Time</TableCell><TableCell align="right">Distance</TableCell>
              <TableCell align="right">Pace / speed</TableCell><TableCell align="right">Steps / reps</TableCell><TableCell align="right">kcal (est.)</TableCell><TableCell />
            </TableRow></TableHead>
            <TableBody>
              {q.data.map((c) => (
                <TableRow key={c.id} hover>
                  <TableCell>{dayjs(c.performed_on).format('D MMM')}</TableCell>
                  <TableCell>{titleCase(c.activity)} <Typography component="span" variant="caption" sx={{ color: 'text.secondary' }}>{c.intensity}</Typography></TableCell>
                  <TableCell align="right">{n0(c.duration_min)} min</TableCell>
                  <TableCell align="right">{c.distance_km ? `${n1(c.distance_km)} km` : '—'}</TableCell>
                  <TableCell align="right">{c.pace_min_per_km ? `${Math.floor(c.pace_min_per_km)}:${String(Math.round((c.pace_min_per_km % 1) * 60)).padStart(2, '0')} /km · ${n1(c.avg_speed_kmh)} km/h` : '—'}</TableCell>
                  <TableCell align="right">{c.steps ? n0(c.steps) : c.reps ? `${n0(c.reps)} reps` : '—'}</TableCell>
                  <TableCell align="right">{n0(c.kcal_estimated)}</TableCell>
                  <TableCell><IconButton size="small" aria-label="Delete" onClick={() => del.mutate(c.id)}><DeleteOutlineIcon fontSize="small" /></IconButton></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Box>
      )}
    </SectionCard>
  )
}
