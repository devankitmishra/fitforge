import AddIcon from '@mui/icons-material/Add'
import LocalDrinkOutlinedIcon from '@mui/icons-material/LocalDrinkOutlined'
import ShowChartIcon from '@mui/icons-material/ShowChart'
import { Alert, Box, Button, Chip, Divider, IconButton, LinearProgress, Stack, Tooltip as MuiTooltip, Typography } from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { Link as RouterLink } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ComposedChart, Line, ReferenceLine, Scatter, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../../api/client'
import type { Dashboard } from '../../api/types'
import { ChartBox, useChartStyle } from '../../components/charts'
import { EmptyState, ErrorState, EstimateBadge, GridBox, LoadingState, MacroBar, PageHeader, SectionCard, StatCard } from '../../components/ui'
import { fmtDay, GOAL_LABEL, n0, n1, signed, titleCase, today } from '../../format'
import { useAppSelector } from '../../store'
import { chartColors } from '../../theme'

export const useDashboard = () => useQuery({ queryKey: ['dashboard'], queryFn: async () => (await api.get<Dashboard>('/dashboard')).data })

export default function DashboardPage() {
  const name = useAppSelector((s) => s.auth.user?.name)
  const q = useDashboard()
  const qc = useQueryClient()
  const water = useMutation({
    mutationFn: (ml: number) => api.post('/metrics/water', { day: today(), add_ml: ml }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dashboard'] }),
  })
  const hour = dayjs().hour()
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'

  if (q.isLoading) return <LoadingState rows={6} />
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  const d = q.data
  const t = d.summary.targets
  const nt = d.nutrition_today
  const kcalPct = (nt.kcal / t.calorie_target) * 100

  return (
    <>
      <PageHeader title={`${greeting}, ${name?.split(' ')[0] ?? ''}`} subtitle={`${dayjs().format('dddd, D MMMM')} · Goal: ${GOAL_LABEL[d.profile.name_goal]}`}
        action={<Button component={RouterLink} to="/diary" variant="contained" startIcon={<AddIcon />}>Log food</Button>} />

      {d.summary.warnings.length > 0 && <Alert severity="warning" sx={{ mb: 2 }}>{d.summary.warnings[0]}</Alert>}

      <Typography variant="overline" sx={{ color: 'text.secondary' }}>Body metrics</Typography>
      <GridBox min={150}>
        <StatCard label="Weight" value={n1(d.profile.weight_kg)} unit="kg" hint={d.profile.target_weight_kg ? `Target ${d.profile.target_weight_kg} kg` : 'No target set'} />
        <StatCard label="BMI" value={d.summary.bmi} hint={titleCase(d.summary.bmi_category)} />
        <StatCard label="Body fat" estimate value={d.summary.body_fat ? `${d.summary.body_fat.low}–${d.summary.body_fat.high}` : '—'} unit={d.summary.body_fat ? '%' : undefined}
          hint={d.summary.body_fat ? 'Range, not a measurement' : 'Add sex & waist in Settings'} />
        <StatCard label="Maintenance" estimate value={n0(t.tdee)} unit="kcal" hint={`BMR ${n0(t.bmr)}`} />
        <StatCard label="Calorie target" value={n0(t.calorie_target)} unit="kcal" hint={`${signed(t.calorie_adjustment)} kcal/day ${t.calorie_adjustment < 0 ? 'deficit' : t.calorie_adjustment > 0 ? 'surplus' : ''}`} />
        <StatCard label="Water" value={(d.water.ml / 1000).toFixed(2)} unit={`/ ${(d.water.target_ml / 1000).toFixed(1)} L`} progress={(d.water.ml / d.water.target_ml) * 100}
          hint={<Stack direction="row" sx={{ gap: 1, mt: -0.5 }}>
            <Button size="small" startIcon={<LocalDrinkOutlinedIcon />} onClick={() => water.mutate(250)} loading={water.isPending} sx={{ whiteSpace: "nowrap" }}>+250 ml</Button>
            <Button size="small" onClick={() => water.mutate(-250)} disabled={d.water.ml <= 0}>Undo</Button>
          </Stack>} />
      </GridBox>

      <Box sx={{ display: 'grid', gap: 2, mt: 3, gridTemplateColumns: { xs: '1fr', lg: '1.2fr 1fr' } }}>
        <SectionCard title="Today's nutrition" action={<Button component={RouterLink} to="/diary" size="small">Open diary</Button>}>
          <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 3, alignItems: { sm: 'center' } }}>
            <Box sx={{ minWidth: 180 }}>
              <Typography variant="h4">{n0(nt.kcal)}<Typography component="span" sx={{ color: 'text.secondary' }}> / {n0(t.calorie_target)} kcal</Typography></Typography>
              <LinearProgress variant="determinate" value={Math.min(kcalPct, 100)} color={kcalPct > 110 ? 'error' : 'primary'} sx={{ height: 10, borderRadius: 5, my: 1 }} />
              <Typography variant="body2" sx={{ color: 'text.secondary' }}>
                {nt.remaining >= 0 ? `${n0(nt.remaining)} kcal remaining` : `${n0(-nt.remaining)} kcal over target`}
              </Typography>
            </Box>
            <Stack spacing={1.5} sx={{ flex: 1 }}>
              <MacroBar label="Protein" value={nt.protein} target={t.protein_g} color={chartColors.protein} />
              <MacroBar label="Carbs" value={nt.carbs} target={t.carbs_g} color={chartColors.carbs} />
              <MacroBar label="Fat" value={nt.fat} target={t.fat_g} color={chartColors.fat} />
              <MacroBar label="Fibre" value={nt.fiber} target={t.fiber_g} color={chartColors.kcal} overIsBad={false} />
            </Stack>
          </Stack>
        </SectionCard>

        <SectionCard title="Today's activity" action={<Button component={RouterLink} to="/cardio" size="small">Log activity</Button>}>
          <GridBox min={130} gap={1.5}>
            <Mini label="Steps" value={n0(d.activity_today.steps)} note={d.activity_today.steps_source ? 'manual entry' : 'not logged'} />
            <Mini label="Workout" value={`${d.activity_today.workout_minutes} min`} note={`${d.activity_today.strength_sets_today} sets`} />
            <Mini label="Cardio" value={`${d.activity_today.cardio_minutes} min`} />
            <Mini label="Burned (exercise)" value={`${n0(d.activity_today.burned.exercise_kcal_estimated)} kcal`} estimate />
            <Mini label="Burned (steps)" value={`${n0(d.activity_today.burned.steps_kcal_estimated)} kcal`} estimate />
            <Mini label="Measured burn" value="—" note="no wearable connected" />
          </GridBox>
          <Typography variant="caption" sx={{ color: 'text.secondary', display: 'block', mt: 1.5 }}>{d.activity_today.burned.note}</Typography>
        </SectionCard>
      </Box>

      <Typography variant="overline" sx={{ color: 'text.secondary', display: 'block', mt: 3 }}>Progress</Typography>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
        <WeightChart d={d} />
        <IntakeChart d={d} />
        <WeeklyBalanceChart d={d} />
        <ConsistencyChart d={d} />
        <SectionCard title="Body measurement changes" subtitle="Last 90 days">
          {Object.entries(d.measurement_changes_90d).filter(([, v]) => v).length === 0 ? (
            <EmptyState title="Not enough measurements yet" body="Log weight and waist weekly to see changes here." action={<Button component={RouterLink} to="/body">Log measurements</Button>} />
          ) : (
            <Stack divider={<Divider flexItem />} spacing={1}>
              {Object.entries(d.measurement_changes_90d).filter(([, v]) => v).map(([k, v]) => (
                <Stack key={k} direction="row" sx={{ justifyContent: 'space-between' }}>
                  <Typography>{titleCase(k.replace(/_(kg|cm)$/, ''))}</Typography>
                  <Typography sx={{ color: 'text.secondary' }}>{v!.first} → {v!.last} <Chip size="small" label={signed(v!.change, 1)} color={v!.change < 0 ? 'success' : 'default'} sx={{ ml: 1 }} /></Typography>
                </Stack>
              ))}
            </Stack>
          )}
        </SectionCard>
        <SectionCard title="Strength progress" subtitle="Last 8 weeks, most-trained lifts">
          {d.recent_strength.length === 0 ? (
            <EmptyState title="No workouts logged yet" action={<Button component={RouterLink} to="/workouts">Start a workout</Button>} />
          ) : (
            <Stack divider={<Divider flexItem />} spacing={1}>
              {d.recent_strength.map((s) => (
                <Stack key={s.exercise_id} direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
                  <Box><Typography>{s.exercise_name}</Typography><Typography variant="caption" sx={{ color: 'text.secondary' }}>{s.sessions} sessions · {s.metric}</Typography></Box>
                  <Typography sx={{ fontWeight: 600 }}>{s.first} → {s.last}{s.change_pct !== null && <Chip size="small" sx={{ ml: 1 }} color={s.change_pct > 0 ? 'success' : 'default'} label={`${signed(s.change_pct, 1)}%`} />}</Typography>
                </Stack>
              ))}
            </Stack>
          )}
        </SectionCard>
      </Box>
      <Typography variant="caption" sx={{ color: 'text.secondary', display: 'block', mt: 3 }}>{d.summary.disclaimer}</Typography>
    </>
  )
}

function Mini({ label, value, note, estimate }: { label: string; value: string; note?: string; estimate?: boolean }) {
  return (
    <Box sx={{ p: 1.5, borderRadius: 2, bgcolor: 'action.hover' }}>
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="caption" sx={{ color: 'text.secondary' }}>{label}</Typography>
        {estimate && <EstimateBadge />}
      </Stack>
      <Typography sx={{ fontWeight: 650 }}>{value}</Typography>
      {note && <Typography variant="caption" sx={{ color: 'text.secondary' }}>{note}</Typography>}
    </Box>
  )
}

function WeightChart({ d }: { d: Dashboard }) {
  const s = useChartStyle()
  const w = d.charts.weight
  const data = w.entries.map((e, i) => ({ day: fmtDay(e.day), weight: e.weight_kg, trend: w.trend[i]?.trend }))
  return (
    <SectionCard title="Weight" subtitle={w.kg_per_week !== null ? `7-day trend: ${signed(w.kg_per_week, 2)} kg/week` : 'Dots are weigh-ins; the line is the 7-day average'}
      action={<MuiTooltip title="Log weight"><IconButton component={RouterLink} to="/body" size="small"><AddIcon /></IconButton></MuiTooltip>}>
      {data.length < 2 ? (
        <EmptyState icon={<ShowChartIcon />} title="Log a few weigh-ins" body="Weigh yourself 3-7 mornings a week. The trend line smooths out daily water swings." />
      ) : (
        <ChartBox>
          <ComposedChart data={data} margin={{ left: -12, right: 8, top: 8 }}>
            <CartesianGrid {...s.grid} />
            <XAxis dataKey="day" {...s.axis} minTickGap={24} />
            <YAxis {...s.axis} domain={['dataMin - 1', 'dataMax + 1']} tickFormatter={(v: number) => v.toFixed(0)} />
            <Tooltip {...s.tooltip} />
            {d.profile.target_weight_kg && <ReferenceLine y={d.profile.target_weight_kg} stroke={chartColors.target} strokeDasharray="4 4" label={{ value: 'target', fill: s.text, fontSize: 11 }} />}
            <Scatter dataKey="weight" name="Weigh-in" fill={chartColors.protein} />
            <Line dataKey="trend" name="7-day average" stroke={chartColors.kcal} strokeWidth={2.5} dot={false} type="monotone" />
          </ComposedChart>
        </ChartBox>
      )}
    </SectionCard>
  )
}

function IntakeChart({ d }: { d: Dashboard }) {
  const s = useChartStyle()
  const data = d.charts.intake_vs_target.map((x) => ({ day: fmtDay(x.day), kcal: x.kcal ?? 0, logged: x.kcal !== null }))
  const any = data.some((x) => x.logged)
  return (
    <SectionCard title="Calories vs target" subtitle="Last 14 days">
      {!any ? <EmptyState title="No food logged yet" body="Your daily intake will appear here." /> : (
        <ChartBox>
          <BarChart data={data} margin={{ left: -12, right: 8, top: 8 }}>
            <CartesianGrid {...s.grid} />
            <XAxis dataKey="day" {...s.axis} minTickGap={16} />
            <YAxis {...s.axis} />
            <Tooltip {...s.tooltip} formatter={(v) => [`${n0(v as number)} kcal`, 'Intake']} />
            <ReferenceLine y={d.summary.targets.calorie_target} stroke={chartColors.carbs} strokeDasharray="4 4" />
            <Bar dataKey="kcal" fill={chartColors.kcal} radius={[6, 6, 0, 0]} maxBarSize={28} />
          </BarChart>
        </ChartBox>
      )}
    </SectionCard>
  )
}

function WeeklyBalanceChart({ d }: { d: Dashboard }) {
  const s = useChartStyle()
  const data = d.charts.weekly.map((w) => ({ week: fmtDay(w.week_start), balance: w.avg_balance_vs_maintenance }))
  const any = data.some((x) => x.balance !== null)
  return (
    <SectionCard title="Weekly deficit / surplus" subtitle="Average daily intake vs estimated maintenance (completed days only)">
      {!any ? <EmptyState title="Log food for a week to see this" /> : (
        <ChartBox>
          <BarChart data={data} margin={{ left: -8, right: 8, top: 8 }}>
            <CartesianGrid {...s.grid} />
            <XAxis dataKey="week" {...s.axis} />
            <YAxis {...s.axis} domain={[(min: number) => Math.min(min, 0), (max: number) => Math.max(max, 0)]} />
            <Tooltip {...s.tooltip} formatter={(v) => [`${signed(v as number)} kcal/day`, 'Balance (est.)']} />
            <ReferenceLine y={0} stroke={s.text} />
            <Bar dataKey="balance" fill={chartColors.protein} radius={[6, 6, 6, 6]} maxBarSize={28} />
          </BarChart>
        </ChartBox>
      )}
    </SectionCard>
  )
}

function ConsistencyChart({ d }: { d: Dashboard }) {
  const s = useChartStyle()
  const data = d.charts.weekly.map((w) => ({ week: fmtDay(w.week_start), workouts: w.workouts, planned: w.planned }))
  return (
    <SectionCard title="Workout consistency" subtitle="Sessions per week vs plan">
      <ChartBox>
        <BarChart data={data} margin={{ left: -20, right: 8, top: 8 }}>
          <CartesianGrid {...s.grid} />
          <XAxis dataKey="week" {...s.axis} />
          <YAxis {...s.axis} allowDecimals={false} />
          <Tooltip {...s.tooltip} />
          <ReferenceLine y={data[0]?.planned ?? 0} stroke={chartColors.carbs} strokeDasharray="4 4" label={{ value: 'plan', fill: s.text, fontSize: 11, position: 'insideTopRight' }} />
          <Bar dataKey="workouts" name="Workouts" fill={chartColors.kcal} radius={[6, 6, 0, 0]} maxBarSize={28} />
        </BarChart>
      </ChartBox>
    </SectionCard>
  )
}
