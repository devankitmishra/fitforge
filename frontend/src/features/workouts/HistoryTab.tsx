import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined'
import EmojiEventsOutlinedIcon from '@mui/icons-material/EmojiEventsOutlined'
import {
  Accordion, AccordionDetails, AccordionSummary, Box, Chip, IconButton, MenuItem, Pagination, Stack, Table, TableBody, TableCell, TableHead,
  TableRow, TextField, Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { CartesianGrid, Line, LineChart, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../../api/client'
import type { ExerciseProgress, Session } from '../../api/types'
import { ChartBox, useChartStyle } from '../../components/charts'
import { EmptyState, ErrorState, GridBox, LoadingState, SectionCard, StatCard } from '../../components/ui'
import { fmtDay, n0 } from '../../format'
import { chartColors } from '../../theme'

type Rec = { exercise_id: number; exercise_name: string; max_weight_kg: number; max_reps: number; total_sets: number }

export default function HistoryTab() {
  const records = useQuery({ queryKey: ['records'], queryFn: async () => (await api.get<Rec[]>('/progress/records')).data })
  const [exId, setExId] = useState<number | ''>('')
  const selected = exId || records.data?.[0]?.exercise_id
  return (
    <Stack spacing={2}>
      {records.data?.length === 0 ? <SectionCard><EmptyState icon={<EmojiEventsOutlinedIcon />} title="No workouts logged yet" body="Log a workout to start tracking personal records and strength progression." /></SectionCard> : (
        <SectionCard title="Strength progression" action={records.data && records.data.length > 0 &&
          <TextField select size="small" label="Exercise" value={selected ?? ''} onChange={(e) => setExId(Number(e.target.value))} sx={{ minWidth: 220 }}>
            {records.data?.map((r) => <MenuItem key={r.exercise_id} value={r.exercise_id}>{r.exercise_name}</MenuItem>)}
          </TextField>
        }>
          {selected ? <ExerciseChart id={selected} /> : <LoadingState rows={1} />}
        </SectionCard>
      )}
      <Sessions />
    </Stack>
  )
}

function ExerciseChart({ id }: { id: number }) {
  const s = useChartStyle()
  const q = useQuery({ queryKey: ['progress', id], queryFn: async () => (await api.get<ExerciseProgress>(`/progress/exercises/${id}`)).data })
  if (q.isLoading) return <LoadingState rows={1} />
  if (q.isError || !q.data) return <ErrorState error={q.error} />
  const p = q.data
  const data = p.history.map((h) => ({ day: fmtDay(h.day), best: h.best_weight, e1rm: h.e1rm, reps: h.best_reps, volume: h.volume, label: `${h.best_weight} kg × ${h.best_reps}` }))
  return (
    <>
      <GridBox min={150}>
        {!p.is_bodyweight || p.personal_records.max_weight > 0 ? (
          <>
            <StatCard label="Heaviest set" value={p.personal_records.max_weight} unit="kg" />
            <StatCard label="Best est. 1RM" value={p.personal_records.best_e1rm} unit="kg" estimate />
            <StatCard label="Best session volume" value={n0(p.personal_records.max_session_volume)} unit="kg" />
          </>
        ) : null}
        <StatCard label="Most reps" value={p.personal_records.max_reps} />
      </GridBox>
      <Box sx={{ mt: 2 }}>
        {data.length < 2 ? <Typography variant="body2" sx={{ color: 'text.secondary' }}>Log this exercise in at least two sessions to see a trend.</Typography> : (
          <ChartBox height={260}>
            <LineChart data={data} margin={{ left: -8, right: 12, top: 8 }}>
              <CartesianGrid {...s.grid} />
              <XAxis dataKey="day" {...s.axis} />
              <YAxis {...s.axis} />
              <Tooltip {...s.tooltip} formatter={(v, n) => [n === 'Best set' ? `${v} kg` : `${v}`, n]} labelFormatter={(l, pl) => `${l}: ${(pl?.[0]?.payload as { label?: string })?.label ?? ''}`} />
              {p.is_bodyweight && p.personal_records.max_weight === 0
                ? <Line dataKey="reps" name="Best reps" stroke={chartColors.kcal} strokeWidth={2.5} />
                : <>
                    <Line dataKey="best" name="Best set" stroke={chartColors.kcal} strokeWidth={2.5} />
                    <Line dataKey="e1rm" name="Est. 1RM" stroke={chartColors.protein} strokeDasharray="4 4" />
                  </>}
            </LineChart>
          </ChartBox>
        )}
      </Box>
    </>
  )
}

function Sessions() {
  const [page, setPage] = useState(1)
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['workouts', page], queryFn: async () => (await api.get<{ items: Session[]; total: number; page_size: number }>('/workouts', { params: { page, page_size: 8 } })).data })
  const del = useMutation({ mutationFn: (id: number) => api.delete(`/workouts/${id}`), onSuccess: () => { qc.invalidateQueries({ queryKey: ['workouts'] }); qc.invalidateQueries({ queryKey: ['records'] }); qc.invalidateQueries({ queryKey: ['progress'] }) } })
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data) return <ErrorState error={q.error} />
  if (q.data.total === 0) return null
  return (
    <SectionCard title="Workout history" subtitle={`${q.data.total} sessions`}>
      {q.data.items.map((s) => {
        const byEx = new Map<string, typeof s.sets>()
        s.sets.forEach((x) => byEx.set(x.exercise_name, [...(byEx.get(x.exercise_name) ?? []), x]))
        return (
          <Accordion key={s.id} disableGutters elevation={0} sx={{ border: 1, borderColor: 'divider', mb: 1, '&:before': { display: 'none' }, borderRadius: '10px !important' }}>
            <AccordionSummary>
              <Stack direction="row" sx={{ flex: 1, justifyContent: 'space-between', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
                <Box><Typography sx={{ fontWeight: 600 }}>{s.name}</Typography><Typography variant="caption" sx={{ color: 'text.secondary' }}>{dayjs(s.performed_on).format('ddd D MMM')} · {s.duration_min} min · {s.sets.length} sets</Typography></Box>
                <Stack direction="row" sx={{ gap: 1 }}>
                  <Chip size="small" label={`${n0(s.total_volume_kg)} kg volume`} />
                  <Chip size="small" variant="outlined" label={`~${n0(s.kcal_estimated)} kcal est.`} />
                </Stack>
              </Stack>
            </AccordionSummary>
            <AccordionDetails>
              <Table size="small">
                <TableHead><TableRow><TableCell>Exercise</TableCell><TableCell>Sets</TableCell></TableRow></TableHead>
                <TableBody>
                  {[...byEx.entries()].map(([name, sets]) => (
                    <TableRow key={name}><TableCell>{name}</TableCell><TableCell>{sets.map((x) => `${x.weight_kg ? `${x.weight_kg}×` : ''}${x.reps}`).join(', ')}</TableCell></TableRow>
                  ))}
                </TableBody>
              </Table>
              {s.notes && <Typography variant="body2" sx={{ mt: 1, color: 'text.secondary' }}>{s.notes}</Typography>}
              <Box sx={{ textAlign: 'right' }}><IconButton aria-label="Delete workout" onClick={() => del.mutate(s.id)}><DeleteOutlineIcon /></IconButton></Box>
            </AccordionDetails>
          </Accordion>
        )
      })}
      {q.data.total > q.data.page_size && <Pagination sx={{ mt: 1 }} page={page} count={Math.ceil(q.data.total / q.data.page_size)} onChange={(_, p) => setPage(p)} />}
    </SectionCard>
  )
}
