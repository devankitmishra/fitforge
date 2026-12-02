import CelebrationOutlinedIcon from '@mui/icons-material/CelebrationOutlined'
import { Alert, Box, Button, Chip, MenuItem, Stack, Tab, Tabs, TextField, Typography } from '@mui/material'
import { useMutation, useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, Tooltip, XAxis, YAxis } from 'recharts'
import { api, errorMessage } from '../../api/client'
import type { MonthOverview, WeekBudget } from '../../api/types'
import { ChartBox, useChartStyle } from '../../components/charts'
import { EmptyState, ErrorState, EstimateBadge, GridBox, LoadingState, PageHeader, SectionCard, StatCard } from '../../components/ui'
import { n0, signed } from '../../format'
import { chartColors } from '../../theme'

export default function BudgetPage() {
  const [tab, setTab] = useState(0)
  return (
    <>
      <PageHeader title="Calorie budget" subtitle="Your week matters more than any single day. One big meal is fine; we'll spread it out sensibly." />
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2 }}><Tab label="This week" /><Tab label="Monthly overview" /></Tabs>
      {tab === 0 ? <Week /> : <Month />}
    </>
  )
}

function Week() {
  const q = useQuery({ queryKey: ['budget', 'week'], queryFn: async () => (await api.get<WeekBudget>('/budget/week')).data })
  const [eventDay, setEventDay] = useState('')
  const [eventKcal, setEventKcal] = useState('2800')
  const sim = useMutation({ mutationFn: async () => (await api.post<WeekBudget>('/budget/week/simulate', { day: eventDay, expected_kcal: Number(eventKcal) })).data })

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  const b = q.data
  const futureDays = b.days.filter((d) => dayjs(d.day).isAfter(dayjs(), 'day'))

  return (
    <Stack spacing={2}>
      <GridBox min={180}>
        <StatCard label="Weekly budget" value={n0(b.weekly_target)} unit="kcal" hint={`${n0(b.daily_target)} kcal × 7`} />
        <StatCard label="Used so far" value={n0(b.spent_or_committed)} unit="kcal" progress={(b.spent_or_committed / b.weekly_target) * 100} />
        <StatCard label="Remaining" value={n0(b.remaining)} unit="kcal" hint={`${b.remaining_days} day(s) left incl. today`} />
        <StatCard label="Suggested per day" value={n0(b.suggested_daily_target)} unit="kcal" color={b.suggested_daily_target < b.daily_target ? 'warning.main' : undefined}
          hint={`Never below ${n0(b.safety_floor)} kcal`} />
      </GridBox>
      <Alert severity={b.suggested_daily_target < b.daily_target ? 'warning' : 'success'}>{b.message}</Alert>
      <WeekChart b={b} />
      <SectionCard title="Planning an event?" subtitle="See how a wedding, party or dinner out fits into your week before it happens.">
        {futureDays.length === 0 ? <Typography variant="body2" sx={{ color: 'text.secondary' }}>No days left this week to plan.</Typography> : (
          <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1.5, alignItems: { sm: 'center' } }}>
            <TextField select label="Day" value={eventDay} onChange={(e) => setEventDay(e.target.value)} sx={{ maxWidth: 200 }}>
              {futureDays.map((d) => <MenuItem key={d.day} value={d.day}>{dayjs(d.day).format('dddd D MMM')}</MenuItem>)}
            </TextField>
            <TextField label="Expected calories that day" type="number" value={eventKcal} onChange={(e) => setEventKcal(e.target.value)} sx={{ maxWidth: 220 }} />
            <Button variant="outlined" startIcon={<CelebrationOutlinedIcon />} disabled={!eventDay} loading={sim.isPending} onClick={() => sim.mutate()}>Preview</Button>
          </Stack>
        )}
        {sim.isError && <Alert severity="error" sx={{ mt: 2 }}>{errorMessage(sim.error)}</Alert>}
        {sim.data && (
          <Box sx={{ mt: 2 }}>
            <Alert severity="info">{sim.data.message}</Alert>
            <Stack direction="row" sx={{ gap: 1, mt: 1.5, flexWrap: 'wrap' }}>
              {sim.data.days.filter((d) => d.suggested_target || d.status === 'planned_event').map((d) => (
                <Chip key={d.day} color={d.status === 'planned_event' ? 'secondary' : 'default'}
                  label={`${dayjs(d.day).format('ddd')}: ${n0(d.status === 'planned_event' ? d.consumed : d.suggested_target)} kcal`} />
              ))}
            </Stack>
            <Typography variant="caption" sx={{ color: 'text.secondary', display: 'block', mt: 1 }}>
              This is only a preview. Log the event's food normally on the day and tick "social event".
            </Typography>
          </Box>
        )}
      </SectionCard>
    </Stack>
  )
}

function WeekChart({ b }: { b: WeekBudget }) {
  const s = useChartStyle()
  const data = b.days.map((d) => ({
    day: dayjs(d.day).format('ddd'),
    value: d.status === 'upcoming' ? d.suggested_target ?? 0 : d.status === 'today' ? Math.max(d.consumed, 0) : d.consumed,
    kind: d.status,
    social: d.social_event,
  }))
  const color = (k: string, social: boolean) =>
    social ? chartColors.carbs : k === 'upcoming' ? chartColors.target : k === 'assumed_on_target' ? chartColors.target : chartColors.kcal
  return (
    <SectionCard title="Day by day" subtitle="Green: logged. Grey: suggested or assumed. Orange: social event. Dashed line: your normal target.">
      <ChartBox height={260}>
        <BarChart data={data} margin={{ left: -8, right: 8, top: 8 }}>
          <CartesianGrid {...s.grid} />
          <XAxis dataKey="day" {...s.axis} />
          <YAxis {...s.axis} />
          <Tooltip {...s.tooltip} formatter={(v, _n, p) => [`${n0(v as number)} kcal`, (p.payload as { kind: string }).kind.replace(/_/g, ' ')]} />
          <ReferenceLine y={b.daily_target} stroke={chartColors.carbs} strokeDasharray="4 4" />
          <Bar dataKey="value" radius={[6, 6, 0, 0]} maxBarSize={40}>
            {data.map((d, i) => <Cell key={i} fill={color(d.kind, d.social)} fillOpacity={d.kind === 'upcoming' || d.kind === 'assumed_on_target' ? 0.45 : 1} />)}
          </Bar>
        </BarChart>
      </ChartBox>
      {b.days.some((d) => d.status === 'assumed_on_target') && (
        <Typography variant="caption" sx={{ color: 'text.secondary' }}>Days you didn't log are assumed to be on target, not counted as zero.</Typography>
      )}
    </SectionCard>
  )
}

function Month() {
  const [month, setMonth] = useState(dayjs().format('YYYY-MM'))
  const s = useChartStyle()
  const q = useQuery({ queryKey: ['budget', 'month', month], queryFn: async () => (await api.get<MonthOverview>('/budget/month', { params: { month } })).data })
  const months = Array.from({ length: 6 }, (_, i) => dayjs().subtract(i, 'month').format('YYYY-MM'))
  return (
    <Stack spacing={2}>
      <TextField select label="Month" value={month} onChange={(e) => setMonth(e.target.value)} sx={{ maxWidth: 220 }}>
        {months.map((m) => <MenuItem key={m} value={m}>{dayjs(m + '-01').format('MMMM YYYY')}</MenuItem>)}
      </TextField>
      {q.isLoading && <LoadingState />}
      {q.isError && <ErrorState error={q.error} />}
      {q.data && (q.data.logged_days === 0 ? <EmptyState title="Nothing logged this month" /> : (
        <>
          <GridBox min={180}>
            <StatCard label="Logged days" value={`${q.data.logged_days}/${q.data.total_days}`} />
            <StatCard label="Average intake" value={n0(q.data.average_intake)} unit="kcal" />
            <StatCard label="Days within ±10%" value={q.data.days_within_10pct} hint={`${q.data.social_events} social event day(s)`} />
            <StatCard label="Net vs maintenance" estimate value={signed(q.data.estimated_total_balance)} unit="kcal" hint={`≈ ${signed(q.data.estimated_weight_effect_kg, 2)} kg of body weight (logged days only)`} />
          </GridBox>
          <SectionCard title="Surplus / deficit history" subtitle="Each logged day vs your target" action={<EstimateBadge />}>
            <ChartBox height={240}>
              <BarChart data={q.data.days.map((d) => ({ day: dayjs(d.day).format('D'), v: d.vs_target, social: d.social_event }))} margin={{ left: -8, right: 8, top: 8 }}>
                <CartesianGrid {...s.grid} />
                <XAxis dataKey="day" {...s.axis} />
                <YAxis {...s.axis} />
                <Tooltip {...s.tooltip} formatter={(v) => [`${signed(v as number)} kcal`, 'vs target']} />
                <ReferenceLine y={0} stroke={s.text} />
                <Bar dataKey="v" maxBarSize={18} radius={[4, 4, 4, 4]}>
                  {q.data.days.map((d, i) => <Cell key={i} fill={d.social_event ? chartColors.carbs : d.vs_target > 0 ? chartColors.danger : chartColors.kcal} />)}
                </Bar>
              </BarChart>
            </ChartBox>
          </SectionCard>
        </>
      ))}
    </Stack>
  )
}
