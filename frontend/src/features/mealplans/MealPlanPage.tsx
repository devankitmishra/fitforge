import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome'
import BookmarkAddOutlinedIcon from '@mui/icons-material/BookmarkAddOutlined'
import PlaylistAddCheckIcon from '@mui/icons-material/PlaylistAddCheck'
import RestaurantMenuIcon from '@mui/icons-material/RestaurantMenu'
import SwapHorizIcon from '@mui/icons-material/SwapHoriz'
import TuneIcon from '@mui/icons-material/Tune'
import {
  Alert, Box, Button, Card, CardActions, CardContent, Chip, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel,
  List, ListItemButton, ListItemText, Menu, MenuItem, Slider, Stack, Switch, Tab, Tabs, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useEffect, useState } from 'react'
import { api, errorMessage } from '../../api/client'
import type { Job, MealPlan, PlanItem, PlanMeal } from '../../api/types'
import { useToast } from '../../components/Toast'
import { EmptyState, ErrorState, LoadingState, PageHeader } from '../../components/ui'
import { n0, titleCase, today } from '../../format'

const useActivePlan = () => useQuery({ queryKey: ['meal-plan'], queryFn: async () => (await api.get<MealPlan | null>('/meal-plans/active')).data })

export default function MealPlanPage() {
  const plan = useActivePlan()
  const qc = useQueryClient()
  const toast = useToast()
  const [kind, setKind] = useState<'daily' | 'weekly'>('weekly')
  const [useAi, setUseAi] = useState(true)
  const [jobId, setJobId] = useState<number | null>(null)
  const [dayIdx, setDayIdx] = useState(0)

  const gen = useMutation({
    mutationFn: async () => (await api.post<Job>('/meal-plans', { kind, use_ai: useAi })).data,
    onSuccess: (job) => {
      if (job.status === 'done') { qc.invalidateQueries({ queryKey: ['meal-plan'] }); setDayIdx(0); toast('New meal plan ready') }
      else if (job.status === 'failed') toast(job.error ?? 'Generation failed', 'error')
      else setJobId(job.id)
    },
  })
  const job = useQuery({
    queryKey: ['job', jobId],
    enabled: jobId !== null,
    queryFn: async () => (await api.get<Job>(`/ai/jobs/${jobId}`)).data,
    refetchInterval: (q) => (q.state.data && ['done', 'failed'].includes(q.state.data.status) ? false : 1500),
  })
  useEffect(() => {
    if (job.data?.status === 'done') { setJobId(null); setDayIdx(0); qc.invalidateQueries({ queryKey: ['meal-plan'] }); toast('Your AI meal plan is ready') }
    if (job.data?.status === 'failed') { setJobId(null); toast(job.data.error ?? 'Generation failed', 'error') }
  }, [job.data?.status, job.data?.error, qc, toast])

  const generating = gen.isPending || jobId !== null
  const p = plan.data

  return (
    <>
      <PageHeader title="Meal plans" subtitle="Built only from the foods you said you have. Calories and macros come from the food database."
        action={
          <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1, alignItems: { sm: 'center' } }}>
            <ToggleButtonGroup size="small" exclusive value={kind} onChange={(_, v) => v && setKind(v)}>
              <ToggleButton value="daily" sx={{ whiteSpace: "nowrap" }}>Today</ToggleButton><ToggleButton value="weekly" sx={{ whiteSpace: "nowrap" }}>Week</ToggleButton>
            </ToggleButtonGroup>
            <FormControlLabel control={<Switch checked={useAi} onChange={(e) => setUseAi(e.target.checked)} />} label="Use AI" sx={{ whiteSpace: "nowrap" }} />
            <Button variant="contained" startIcon={generating ? <CircularProgress size={16} color="inherit" /> : <AutoAwesomeIcon />} disabled={generating} onClick={() => gen.mutate()}>
              {generating ? 'Generating…' : p ? 'Regenerate' : 'Generate plan'}
            </Button>
          </Stack>
        } />
      {gen.isError && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(gen.error)}</Alert>}
      {plan.isLoading && <LoadingState />}
      {plan.isError && <ErrorState error={plan.error} onRetry={() => plan.refetch()} />}
      {plan.isSuccess && !p && (
        <Card><EmptyState icon={<RestaurantMenuIcon />} title="No meal plan yet" body="Generate a plan that hits your calorie and protein targets using your available foods."
          action={<Button variant="contained" onClick={() => gen.mutate()} loading={gen.isPending}>Generate my first plan</Button>} /></Card>
      )}
      {p && (
        <>
          <Stack direction="row" sx={{ gap: 1, mb: 2, flexWrap: 'wrap' }}>
            <Chip label={p.source === 'ai' ? 'AI-generated' : 'Rule-based planner'} color={p.source === 'ai' ? 'primary' : 'default'} />
            <Chip variant="outlined" label={`Target ${n0(p.targets.kcal)} kcal · ${n0(p.targets.protein)} g protein`} />
          </Stack>
          {p.notes && p.notes.split('\n').map((n) => <Alert key={n} severity={n.startsWith('This plan is within') ? 'success' : 'info'} sx={{ mb: 1 }}>{n}</Alert>)}
          {p.days.length > 1 && (
            <Tabs value={dayIdx} onChange={(_, v) => setDayIdx(v)} variant="scrollable" sx={{ mb: 2 }}>
              {p.days.map((d) => <Tab key={d.day_index} label={dayjs(p.start_date).add(d.day_index, 'day').format('ddd D')} />)}
            </Tabs>
          )}
          {p.days[dayIdx] && (
            <>
              {p.days[dayIdx].totals && (
                <Typography sx={{ mb: 2, color: 'text.secondary' }}>
                  Day total: <b>{n0(p.days[dayIdx].totals!.kcal)} kcal</b> · P {n0(p.days[dayIdx].totals!.protein)} g · C {n0(p.days[dayIdx].totals!.carbs)} g · F {n0(p.days[dayIdx].totals!.fat)} g · fibre {n0(p.days[dayIdx].totals!.fiber)} g
                </Typography>
              )}
              <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
                {p.days[dayIdx].meals.map((m) => <MealCard key={m.id} meal={m} />)}
              </Box>
            </>
          )}
        </>
      )}
    </>
  )
}

function MealCard({ meal }: { meal: PlanMeal }) {
  const qc = useQueryClient()
  const toast = useToast()
  const [altsOpen, setAltsOpen] = useState(false)
  const [scaleOpen, setScaleOpen] = useState(false)
  const [swapFor, setSwapFor] = useState<{ el: HTMLElement; item: PlanItem } | null>(null)
  const refresh = () => qc.invalidateQueries({ queryKey: ['meal-plan'] })

  const log = useMutation({
    mutationFn: () => api.post(`/meal-plans/meals/${meal.id}/log`, { logged_on: today() }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['diary'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); toast('Logged to today\'s diary') },
    onError: (e) => toast(errorMessage(e), 'error'),
  })
  const save = useMutation({
    mutationFn: () => api.post(`/meal-plans/meals/${meal.id}/save`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['recipes'] }); toast('Saved to your meals') },
  })
  const swapOpts = useQuery({
    queryKey: ['swap', meal.id, swapFor?.item.slug],
    enabled: !!swapFor,
    queryFn: async () => (await api.get<{ slug: string; name: string; kcal: number; protein: number }[]>(`/meal-plans/meals/${meal.id}/swap-options`, { params: { slug: swapFor!.item.slug } })).data,
  })
  const swap = useMutation({
    mutationFn: (newSlug: string) => api.post(`/meal-plans/meals/${meal.id}/swap`, { old_slug: swapFor!.item.slug, new_slug: newSlug }),
    onSuccess: () => { setSwapFor(null); refresh(); toast('Ingredient swapped') },
    onError: (e) => toast(errorMessage(e), 'error'),
  })

  return (
    <Card>
      <CardContent>
        <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'flex-start', gap: 1 }}>
          <Box>
            <Typography variant="overline" sx={{ color: 'primary.main' }}>{titleCase(meal.slot)}</Typography>
            <Typography variant="subtitle1">{meal.name}</Typography>
          </Box>
          <Box sx={{ textAlign: 'right' }}>
            <Typography sx={{ fontWeight: 700 }}>{n0(meal.kcal)} kcal</Typography>
            <Typography variant="caption" sx={{ color: 'text.secondary' }}>P {n0(meal.protein)} · C {n0(meal.carbs)} · F {n0(meal.fat)}</Typography>
          </Box>
        </Stack>
        <List dense disablePadding sx={{ mt: 1 }}>
          {meal.items.map((it) => (
            <ListItemButton key={it.slug} onClick={(e) => setSwapFor({ el: e.currentTarget, item: it })} sx={{ px: 1, borderRadius: 1.5 }}>
              <ListItemText primary={`${it.quantity} ${it.unit} ${it.name}`} secondary={`${n0(it.kcal)} kcal · P ${n0(it.protein)} g${it.unit !== 'g' ? ` · ${n0(it.grams)} g` : ''}`} />
              <SwapHorizIcon fontSize="small" sx={{ color: 'text.secondary' }} />
            </ListItemButton>
          ))}
        </List>
        <Menu anchorEl={swapFor?.el} open={!!swapFor} onClose={() => setSwapFor(null)}>
          <MenuItem disabled><Typography variant="caption">Swap {swapFor?.item.name} for…</Typography></MenuItem>
          {swapOpts.isLoading && <MenuItem disabled>Loading…</MenuItem>}
          {swapOpts.data?.length === 0 && <MenuItem disabled>No similar foods in your list</MenuItem>}
          {swapOpts.data?.map((o) => <MenuItem key={o.slug} onClick={() => swap.mutate(o.slug)}>{o.name} <Typography variant="caption" sx={{ ml: 1, color: 'text.secondary' }}>{n0(o.protein)} g P/100 g</Typography></MenuItem>)}
        </Menu>
      </CardContent>
      <CardActions sx={{ px: 2, pb: 2, flexWrap: 'wrap', gap: 0.5 }}>
        <Button size="small" variant="contained" startIcon={<PlaylistAddCheckIcon />} onClick={() => log.mutate()} loading={log.isPending}>I ate this</Button>
        <Button size="small" onClick={() => setAltsOpen(true)}>Replace meal</Button>
        <Button size="small" startIcon={<TuneIcon />} onClick={() => setScaleOpen(true)}>Portion</Button>
        <Button size="small" startIcon={<BookmarkAddOutlinedIcon />} onClick={() => save.mutate()} loading={save.isPending}>Save</Button>
      </CardActions>
      {altsOpen && <AlternativesDialog meal={meal} onClose={() => setAltsOpen(false)} onDone={refresh} />}
      {scaleOpen && <ScaleDialog meal={meal} onClose={() => setScaleOpen(false)} onDone={refresh} />}
    </Card>
  )
}

function AlternativesDialog({ meal, onClose, onDone }: { meal: PlanMeal; onClose: () => void; onDone: () => void }) {
  const q = useQuery({ queryKey: ['alts', meal.id], queryFn: async () => (await api.get<PlanMeal[]>(`/meal-plans/meals/${meal.id}/alternatives`)).data })
  const use = useMutation({
    mutationFn: (alt: PlanMeal) => api.put(`/meal-plans/meals/${meal.id}`, { name: alt.name, items: alt.items.map((i) => ({ slug: i.slug, grams: i.grams })) }),
    onSuccess: () => { onDone(); onClose() },
  })
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>Replace {titleCase(meal.slot).toLowerCase()}</DialogTitle>
      <DialogContent>
        <Typography variant="body2" sx={{ color: 'text.secondary', mb: 2 }}>Current: {n0(meal.kcal)} kcal, {n0(meal.protein)} g protein. These options are close to that.</Typography>
        {q.isLoading && <LoadingState rows={2} />}
        {q.data?.length === 0 && <Alert severity="info">No other combinations fit. Add more foods to your available list in Settings.</Alert>}
        <Stack spacing={1.5}>
          {q.data?.map((a, i) => (
            <Card key={i} variant="outlined">
              <CardContent sx={{ pb: '12px !important' }}>
                <Stack direction="row" sx={{ justifyContent: 'space-between', gap: 1 }}>
                  <Box>
                    <Typography sx={{ fontWeight: 600 }}>{a.name}</Typography>
                    <Typography variant="body2" sx={{ color: 'text.secondary' }}>{a.items.map((it) => `${it.quantity} ${it.unit} ${it.name.split(' (')[0]}`).join(', ')}</Typography>
                    <Typography variant="caption">{n0(a.kcal)} kcal ({a.kcal >= meal.kcal ? '+' : ''}{n0(a.kcal - meal.kcal)}) · P {n0(a.protein)} g ({a.protein >= meal.protein ? '+' : ''}{n0(a.protein - meal.protein)})</Typography>
                  </Box>
                  <Button size="small" variant="outlined" onClick={() => use.mutate(a)} loading={use.isPending && use.variables === a}>Use</Button>
                </Stack>
              </CardContent>
            </Card>
          ))}
        </Stack>
        {use.isError && <Alert severity="error" sx={{ mt: 2 }}>{errorMessage(use.error)}</Alert>}
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Close</Button></DialogActions>
    </Dialog>
  )
}

function ScaleDialog({ meal, onClose, onDone }: { meal: PlanMeal; onClose: () => void; onDone: () => void }) {
  const [f, setF] = useState(1)
  const m = useMutation({ mutationFn: () => api.post(`/meal-plans/meals/${meal.id}/scale`, { factor: f }), onSuccess: () => { onDone(); onClose() } })
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="xs">
      <DialogTitle>Adjust portion</DialogTitle>
      <DialogContent>
        <Typography sx={{ mb: 2 }}>{Math.round(f * 100)}%: about {n0(meal.kcal * f)} kcal, {n0(meal.protein * f)} g protein</Typography>
        <Slider min={0.5} max={2} step={0.1} value={f} onChange={(_, v) => setF(v as number)} marks={[{ value: 0.5, label: '½×' }, { value: 1, label: '1×' }, { value: 2, label: '2×' }]} />
        <Typography variant="caption" sx={{ color: 'text.secondary' }}>Amounts are rounded to practical sizes (whole eggs, whole rotis).</Typography>
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Cancel</Button><Button variant="contained" disabled={f === 1} loading={m.isPending} onClick={() => m.mutate()}>Apply</Button></DialogActions>
    </Dialog>
  )
}
