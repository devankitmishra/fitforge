import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward'
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward'
import { Alert, Box, Button, Chip, Divider, IconButton, Stack, Tab, Table, TableBody, TableCell, TableHead, TableRow, Tabs, TextField, Typography } from '@mui/material'
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft'
import ChevronRightIcon from '@mui/icons-material/ChevronRight'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { api } from '../../api/client'
import type { Report } from '../../api/types'
import { ErrorState, GridBox, LoadingState, PageHeader, SectionCard, StatCard } from '../../components/ui'
import { n0, n1, signed } from '../../format'

export default function ReportsPage() {
  const [tab, setTab] = useState(0)
  return (
    <>
      <PageHeader title="Reports" subtitle="Weekly and monthly summaries, plus side-by-side comparisons of any two periods." />
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2 }}><Tab label="Weekly" /><Tab label="Monthly" /><Tab label="Compare" /></Tabs>
      {tab === 0 && <PeriodReport period="week" />}
      {tab === 1 && <PeriodReport period="month" />}
      {tab === 2 && <Compare />}
    </>
  )
}

function PeriodReport({ period }: { period: 'week' | 'month' }) {
  const [anchor, setAnchor] = useState(dayjs())
  const q = useQuery({ queryKey: ['report', period, anchor.format('YYYY-MM-DD')], queryFn: async () => (await api.get<Report>('/reports', { params: { period, anchor: anchor.format('YYYY-MM-DD') } })).data })
  const atNow = anchor.isSame(dayjs(), period)
  return (
    <>
      <Stack direction="row" sx={{ alignItems: 'center', gap: 1, mb: 2 }}>
        <IconButton aria-label="Previous" onClick={() => setAnchor(anchor.subtract(1, period))}><ChevronLeftIcon /></IconButton>
        <Typography sx={{ fontWeight: 600, minWidth: 200, textAlign: 'center' }}>
          {q.data ? `${dayjs(q.data.start).format('D MMM')} – ${dayjs(q.data.end).format('D MMM YYYY')}` : '…'}
        </Typography>
        <IconButton aria-label="Next" disabled={atNow} onClick={() => setAnchor(anchor.add(1, period))}><ChevronRightIcon /></IconButton>
      </Stack>
      {q.isLoading && <LoadingState rows={4} />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && <ReportBody r={q.data} />}
    </>
  )
}

function ReportBody({ r }: { r: Report }) {
  return (
    <Stack spacing={2}>
      <GridBox min={180}>
        <StatCard label="Weight change" value={r.weight.change_kg !== null ? signed(r.weight.change_kg, 1) : '—'} unit="kg" hint={r.weight.entries ? `${n1(r.weight.start)} → ${n1(r.weight.end)} kg · ${r.weight.entries} weigh-ins` : 'No weigh-ins'} />
        <StatCard label="Body fat (est.)" estimate value={r.body_fat_estimate.start && r.body_fat_estimate.end ? signed(r.body_fat_estimate.end - r.body_fat_estimate.start, 1) : '—'} unit="pts" hint={r.body_fat_estimate.note} />
        <StatCard label="Avg calories" value={n0(r.nutrition.avg_kcal)} unit="kcal" hint={`Target ${n0(r.nutrition.kcal_target)} · ${r.nutrition.logged_days} day(s) logged`} />
        <StatCard label="Avg protein" value={n0(r.nutrition.avg_protein_g)} unit="g" hint={`Target ${r.nutrition.protein_target} g`} progress={r.nutrition.avg_protein_g ? (r.nutrition.avg_protein_g / r.nutrition.protein_target) * 100 : 0} />
        <StatCard label="Workout consistency" value={`${r.training.consistency_pct}%`} progress={r.training.consistency_pct} hint={`${r.training.sessions} of ${r.training.planned_sessions} planned · ${r.training.minutes} min`} />
        <StatCard label="Cardio" value={r.cardio.minutes} unit="min" hint={`${r.cardio.sessions} sessions · ${n1(r.cardio.distance_km)} km · ~${n0(r.cardio.kcal_estimated)} kcal est.`} />
        <StatCard label="Avg steps" value={n0(r.steps.avg)} hint={`${r.steps.days_logged} day(s) logged`} />
        <StatCard label="Goal completion" value={r.goal_completion_pct !== null ? `${r.goal_completion_pct}%` : '—'} progress={r.goal_completion_pct ?? undefined} hint="Progress from your starting weight to your target" />
      </GridBox>
      <SectionCard title="Strength progression" subtitle="Change in estimated 1RM (or reps for bodyweight moves) within this period">
        {r.training.strength.length === 0 ? <Typography variant="body2" sx={{ color: 'text.secondary' }}>No strength sessions in this period.</Typography> : (
          <Table size="small">
            <TableHead><TableRow><TableCell>Exercise</TableCell><TableCell align="right">Sessions</TableCell><TableCell align="right">First</TableCell><TableCell align="right">Last</TableCell><TableCell align="right">Change</TableCell></TableRow></TableHead>
            <TableBody>
              {r.training.strength.map((s) => (
                <TableRow key={s.exercise_id}>
                  <TableCell>{s.exercise_name}</TableCell><TableCell align="right">{s.sessions}</TableCell><TableCell align="right">{s.first}</TableCell><TableCell align="right">{s.last}</TableCell>
                  <TableCell align="right">{s.change_pct !== null ? <Chip size="small" color={s.change_pct > 0 ? 'success' : 'default'} label={`${signed(s.change_pct, 1)}%`} /> : '—'}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </SectionCard>
      {r.nutrition.logged_days < Math.min(r.days, 7) * 0.7 && <Alert severity="info">You logged food on {r.nutrition.logged_days} of {r.days} days. More complete logs make these averages more reliable.</Alert>}
    </Stack>
  )
}

function Compare() {
  const [a, setA] = useState({ start: dayjs().subtract(13, 'day').format('YYYY-MM-DD'), end: dayjs().subtract(7, 'day').format('YYYY-MM-DD') })
  const [b, setB] = useState({ start: dayjs().subtract(6, 'day').format('YYYY-MM-DD'), end: dayjs().format('YYYY-MM-DD') })
  const [params, setParams] = useState({ a, b })
  type Cmp = { a: Report; b: Report; delta: Record<string, number | null> }
  const q = useQuery({
    queryKey: ['compare', params],
    queryFn: async () => (await api.get<Cmp>('/reports/compare', { params: { a_start: params.a.start, a_end: params.a.end, b_start: params.b.start, b_end: params.b.end } })).data,
  })
  const rows: [string, (r: Report) => number | null, string, boolean][] = [
    ['Avg calories', (r) => r.nutrition.avg_kcal, 'kcal', false],
    ['Avg protein', (r) => r.nutrition.avg_protein_g, 'g', true],
    ['Workouts', (r) => r.training.sessions, '', true],
    ['Consistency', (r) => r.training.consistency_pct, '%', true],
    ['Cardio', (r) => r.cardio.minutes, 'min', true],
    ['Avg steps', (r) => r.steps.avg, '', true],
    ['Weight change', (r) => r.weight.change_kg, 'kg', false],
  ]
  return (
    <SectionCard>
      <Stack direction={{ xs: 'column', md: 'row' }} sx={{ gap: 2, alignItems: { md: 'flex-end' } }}>
        {([['Period A', a, setA], ['Period B', b, setB]] as const).map(([label, v, set]) => (
          <Box key={label}>
            <Typography variant="subtitle2" sx={{ mb: 1 }}>{label}</Typography>
            <Stack direction="row" sx={{ gap: 1 }}>
              <TextField type="date" label="From" value={v.start} onChange={(e) => set({ ...v, start: e.target.value })} />
              <TextField type="date" label="To" value={v.end} onChange={(e) => set({ ...v, end: e.target.value })} />
            </Stack>
          </Box>
        ))}
        <Button variant="contained" onClick={() => setParams({ a, b })}>Compare</Button>
      </Stack>
      <Divider sx={{ my: 2 }} />
      {q.isLoading && <LoadingState rows={2} />}
      {q.isError && <ErrorState error={q.error} />}
      {q.data && (
        <Table size="small">
          <TableHead><TableRow><TableCell /><TableCell align="right">Period A</TableCell><TableCell align="right">Period B</TableCell><TableCell align="right">Change</TableCell></TableRow></TableHead>
          <TableBody>
            {rows.map(([label, get, unit, higherIsBetter]) => {
              const va = get(q.data!.a), vb = get(q.data!.b)
              const d = va !== null && vb !== null ? vb - va : null
              const good = d !== null && higherIsBetter && d > 0
              return (
                <TableRow key={label}>
                  <TableCell>{label}</TableCell>
                  <TableCell align="right">{va ?? '—'} {va !== null && unit}</TableCell>
                  <TableCell align="right">{vb ?? '—'} {vb !== null && unit}</TableCell>
                  <TableCell align="right">
                    {d === null ? '—' : (
                      <Stack direction="row" sx={{ justifyContent: 'flex-end', alignItems: 'center', gap: 0.5, color: good ? 'success.main' : 'text.primary' }}>
                        {d > 0 ? <ArrowUpwardIcon fontSize="inherit" /> : d < 0 ? <ArrowDownwardIcon fontSize="inherit" /> : null}{n1(Math.abs(d))} {unit}
                      </Stack>
                    )}
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      )}
    </SectionCard>
  )
}
