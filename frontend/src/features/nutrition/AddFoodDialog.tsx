import AddPhotoAlternateOutlinedIcon from '@mui/icons-material/AddPhotoAlternateOutlined'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined'
import QrCodeScannerIcon from '@mui/icons-material/QrCodeScanner'
import {
  Alert, Box, Button, Checkbox, Chip, Dialog, DialogActions, DialogContent, DialogTitle, Divider, FormControlLabel, IconButton, List,
  ListItem, ListItemText, MenuItem, Stack, Tab, Tabs, TextField, Typography, useMediaQuery, useTheme,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, errorMessage } from '../../api/client'
import type { DraftItem, Food, FoodEstimate, FoodImageDraft, Recipe } from '../../api/types'
import { useToast } from '../../components/Toast'
import { EmptyState, EstimateBadge } from '../../components/ui'
import { MEALS, n0, titleCase } from '../../format'
import { FoodSearch, gramsFor, macrosFor, unitOptions } from './FoodSearch'

type Entry = { food: Food; quantity: number; unit: string }

export default function AddFoodDialog({ open, onClose, day, defaultMeal }: { open: boolean; onClose: () => void; day: string; defaultMeal: string }) {
  const theme = useTheme()
  const fullScreen = useMediaQuery(theme.breakpoints.down('sm'))
  const [tab, setTab] = useState(0)
  const [meal, setMeal] = useState(defaultMeal)
  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm" fullScreen={fullScreen}>
      <DialogTitle>Add food</DialogTitle>
      <Box sx={{ px: 3 }}>
        <TextField select label="Meal" value={meal} onChange={(e) => setMeal(e.target.value)} sx={{ mb: 1 }}>
          {MEALS.map((m) => <MenuItem key={m} value={m}>{titleCase(m)}</MenuItem>)}
        </TextField>
        <Tabs value={tab} onChange={(_, v) => setTab(v)} variant="scrollable">
          <Tab label="Search" />
          <Tab label="AI estimate" />
          <Tab label="Photo" />
          <Tab label="Saved & recipes" />
          <Tab label="Barcode" />
        </Tabs>
      </Box>
      <Divider />
      {tab === 0 && <ManualTab day={day} meal={meal} onDone={onClose} />}
      {tab === 1 && <EstimateTab day={day} meal={meal} onDone={onClose} />}
      {tab === 2 && <PhotoTab day={day} meal={meal} onDone={onClose} />}
      {tab === 3 && <SavedTab day={day} meal={meal} onDone={onClose} />}
      {tab === 4 && <BarcodeTab day={day} meal={meal} onDone={onClose} />}
    </Dialog>
  )
}

function useInvalidateDiary() {
  const qc = useQueryClient()
  return () => {
    qc.invalidateQueries({ queryKey: ['diary'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    qc.invalidateQueries({ queryKey: ['budget'] })
  }
}

/** Food + quantity + unit picker that appends to a list. Reused by manual logging, photo (known items) and recipes. */
export function EntryBuilder({ entries, setEntries, compact }: { entries: Entry[]; setEntries: (e: Entry[]) => void; compact?: boolean }) {
  const [food, setFood] = useState<Food | null>(null)
  const [qty, setQty] = useState('100')
  const [unit, setUnit] = useState('g')
  const pick = (f: Food | null) => {
    setFood(f)
    const u = f && Object.keys(f.units).find((k) => ['piece', 'katori', 'medium', 'slice', 'scoop'].includes(k))
    setUnit(u ?? 'g')
    setQty(u ? '1' : '100')
  }
  const grams = food ? gramsFor(food, Number(qty) || 0, unit) : 0
  const m = food ? macrosFor(food, grams) : null
  return (
    <Stack spacing={1.5}>
      <FoodSearch value={food} onChange={pick} />
      <Stack direction="row" sx={{ gap: 1 }}>
        <TextField label="Quantity" type="number" value={qty} onChange={(e) => setQty(e.target.value)} sx={{ maxWidth: 120 }} slotProps={{ htmlInput: { min: 0, step: 'any' } }} />
        <TextField select label="Unit" value={unit} onChange={(e) => setUnit(e.target.value)} sx={{ maxWidth: 160 }}>
          {unitOptions(food).map((u) => <MenuItem key={u} value={u}>{u}{food && food.units[u] && u !== 'ml' ? ` (${food.units[u]} g)` : ''}</MenuItem>)}
        </TextField>
        <Button variant="outlined" disabled={!food || !(Number(qty) > 0)} onClick={() => { setEntries([...entries, { food: food!, quantity: Number(qty), unit }]); setFood(null) }}>Add</Button>
      </Stack>
      {m && !compact && (
        <Typography variant="body2" sx={{ color: 'text.secondary' }}>
          {n0(grams)} g → {n0(m.kcal)} kcal · P {m.protein.toFixed(1)} g · C {m.carbs.toFixed(1)} g · F {m.fat.toFixed(1)} g
        </Typography>
      )}
      {entries.length > 0 && (
        <List dense disablePadding sx={{ border: 1, borderColor: 'divider', borderRadius: 2 }}>
          {entries.map((e, i) => {
            const g = gramsFor(e.food, e.quantity, e.unit)
            return (
              <ListItem key={i} secondaryAction={<IconButton edge="end" aria-label="Remove" onClick={() => setEntries(entries.filter((_, j) => j !== i))}><DeleteOutlineIcon /></IconButton>}>
                <ListItemText primary={`${e.quantity} ${e.unit} ${e.food.name}`} secondary={`${n0(macrosFor(e.food, g).kcal)} kcal · ${n0(macrosFor(e.food, g).protein)} g protein`} />
              </ListItem>
            )
          })}
        </List>
      )}
    </Stack>
  )
}

function ManualTab({ day, meal, onDone }: { day: string; meal: string; onDone: () => void }) {
  const [entries, setEntries] = useState<Entry[]>([])
  const [social, setSocial] = useState(false)
  const toast = useToast()
  const invalidate = useInvalidateDiary()
  const save = useMutation({
    mutationFn: () => api.post('/diary', { logged_on: day, meal, is_social_event: social, entries: entries.map((e) => ({ food_id: e.food.id, quantity: e.quantity, unit: e.unit })) }),
    onSuccess: () => { invalidate(); toast(`Added ${entries.length} item(s) to ${meal}`); onDone() },
  })
  return (
    <>
      <DialogContent>
        <EntryBuilder entries={entries} setEntries={setEntries} />
        <FormControlLabel sx={{ mt: 1 }} control={<Checkbox checked={social} onChange={(e) => setSocial(e.target.checked)} />} label="Social event / special meal (shown in your weekly budget)" />
        {save.isError && <Alert severity="error">{errorMessage(save.error)}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={onDone}>Cancel</Button>
        <Button variant="contained" disabled={!entries.length} loading={save.isPending} onClick={() => save.mutate()}>Save {entries.length || ''} item(s)</Button>
      </DialogActions>
    </>
  )
}

function EstimateTab({ day, meal, onDone }: { day: string; meal: string; onDone: () => void }) {
  const [name, setName] = useState('')
  const [preparation, setPreparation] = useState('')
  const [grams, setGrams] = useState('100')
  const [social, setSocial] = useState(false)
  const [draft, setDraft] = useState<FoodEstimate | null>(null)
  const toast = useToast()
  const invalidate = useInvalidateDiary()
  const estimate = useMutation({
    mutationFn: async () => (await api.post<FoodEstimate>('/ai/food-estimate', {
      name, preparation, grams: Number(grams),
    })).data,
    onSuccess: setDraft,
  })
  const save = useMutation({
    mutationFn: (estimated: FoodEstimate) => api.post('/diary/estimated', {
      ...estimated, logged_on: day, meal, is_social_event: social,
    }),
    onSuccess: () => { invalidate(); toast('Added AI estimate to your diary'); onDone() },
  })

  return (
    <>
      <DialogContent>
        <Stack spacing={2}>
          {!draft ? (
            <>
              <Alert severity="info">
                Use this for foods that aren’t in the catalogue. AI will estimate nutrition for the portion; review it before adding.
              </Alert>
              <TextField label="Food item" value={name} onChange={(e) => setName(e.target.value)}
                placeholder="e.g. homemade poha, restaurant biryani" slotProps={{ htmlInput: { maxLength: 160 } }} />
              <TextField label="Preparation details (optional)" value={preparation} onChange={(e) => setPreparation(e.target.value)}
                placeholder="e.g. cooked with vegetables and 1 tsp oil" multiline minRows={2} slotProps={{ htmlInput: { maxLength: 300 } }} />
              <TextField label="Portion (grams)" type="number" value={grams} onChange={(e) => setGrams(e.target.value)}
                slotProps={{ htmlInput: { min: 1, max: 5000, step: 1 } }} />
              <FormControlLabel control={<Checkbox checked={social} onChange={(e) => setSocial(e.target.checked)} />}
                label="Social event / special meal (shown in your weekly budget)" />
              {estimate.isError && <Alert severity="error">{errorMessage(estimate.error)}</Alert>}
            </>
          ) : (
            <>
              <Alert severity="warning" icon={<EstimateBadge title="AI-generated nutrition estimate; it may be substantially inaccurate." />}>
                {draft.disclaimer}
              </Alert>
              <Box>
                <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>{draft.name} · {n0(draft.grams)} g</Typography>
                <Typography variant="h6">{n0(draft.kcal)} kcal</Typography>
                <Typography variant="body2" sx={{ color: 'text.secondary' }}>
                  Likely range: {n0(draft.kcal_low)}–{n0(draft.kcal_high)} kcal
                </Typography>
                <Typography variant="body2" sx={{ color: 'text.secondary', mt: 1 }}>
                  Protein {n0(draft.protein)} g · Carbs {n0(draft.carbs)} g · Fat {n0(draft.fat)} g · Fibre {n0(draft.fiber)} g
                </Typography>
                {draft.notes && <Typography variant="body2" sx={{ mt: 1 }}>{draft.notes}</Typography>}
              </Box>
              <Alert severity="info">This is saved as an estimated diary entry, not as a verified catalogue food.</Alert>
              {save.isError && <Alert severity="error">{errorMessage(save.error)}</Alert>}
            </>
          )}
        </Stack>
      </DialogContent>
      <DialogActions>
        {!draft ? (
          <>
            <Button onClick={onDone}>Cancel</Button>
            <Button variant="contained" disabled={name.trim().length < 2 || !(Number(grams) > 0) || Number(grams) > 5000}
              loading={estimate.isPending} onClick={() => estimate.mutate()}>Estimate</Button>
          </>
        ) : (
          <>
            <Button onClick={() => { setDraft(null); save.reset() }}>Edit details</Button>
            <Button variant="contained" loading={save.isPending} onClick={() => save.mutate(draft)}>Add to diary</Button>
          </>
        )}
      </DialogActions>
    </>
  )
}

function PhotoTab({ day, meal, onDone }: { day: string; meal: string; onDone: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [known, setKnown] = useState<Entry[]>([])
  const [draft, setDraft] = useState<(DraftItem & { keep: boolean; base: number })[] | null>(null)
  const [meta, setMeta] = useState<FoodImageDraft | null>(null)
  const toast = useToast()
  const invalidate = useInvalidateDiary()

  const analyze = useMutation({
    mutationFn: async () => {
      const form = new FormData()
      form.append('image', file!)
      form.append('known_items', JSON.stringify(known.map((k) => ({ food_id: k.food.id, quantity: k.quantity, unit: k.unit }))))
      return (await api.post<FoodImageDraft>('/ai/food-image', form)).data
    },
    onSuccess: (d) => { setMeta(d); setDraft(d.items.map((i) => ({ ...i, keep: true, base: i.grams }))) },
  })
  const confirm = useMutation({
    mutationFn: () => api.post('/ai/food-image/confirm', {
      logged_on: day, meal, method: known.length ? 'combined' : 'image',
      items: draft!.filter((i) => i.keep).map((i) => ({ food_id: i.food_id, grams: i.grams, is_estimate: i.is_estimate, grams_low: i.grams_low, grams_high: i.grams_high })),
    }),
    onSuccess: () => { invalidate(); toast('Meal saved to your diary'); onDone() },
  })

  const kept = draft?.filter((i) => i.keep) ?? []
  const total = kept.reduce((s, i) => s + i.kcal * (i.grams / Math.max(i.base, 1)), 0)
  return (
    <>
      <DialogContent>
        {!draft ? (
          <Stack spacing={2}>
            <Button component="label" variant="outlined" startIcon={<AddPhotoAlternateOutlinedIcon />} sx={{ py: 3, borderStyle: 'dashed' }}>
              {file ? file.name : 'Choose or take a photo'}
              <input hidden type="file" accept="image/*" capture="environment" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            </Button>
            <Typography variant="subtitle2">Know some exact quantities? (optional)</Typography>
            <Typography variant="body2" sx={{ color: 'text.secondary', mt: -1.5 }}>
              e.g. "oats 50 g, milk 150 ml". These replace the photo's guesses for those foods.
            </Typography>
            <EntryBuilder entries={known} setEntries={setKnown} compact />
            {analyze.isError && <Alert severity="error">{errorMessage(analyze.error)}</Alert>}
          </Stack>
        ) : (
          <Stack spacing={2}>
            {meta?.mock && <Alert severity="info">{meta.notes}</Alert>}
            <Alert severity="warning" icon={<EstimateBadge />}>{meta?.disclaimer}</Alert>
            <Typography variant="body2">
              Photo estimate: <b>{meta?.total_kcal_low}–{meta?.total_kcal_high} kcal</b>. Check each item and adjust the grams.
            </Typography>
            {draft.map((it, idx) => (
              <Box key={idx} sx={{ p: 1.5, border: 1, borderColor: 'divider', borderRadius: 2, opacity: it.keep ? 1 : 0.5 }}>
                <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', gap: 1 }}>
                  <Box>
                    <Typography sx={{ fontWeight: 600 }}>{it.name}</Typography>
                    <Typography variant="caption" sx={{ color: 'text.secondary' }}>
                      {it.source === 'user' ? 'Your quantity' : `Detected as "${it.detected_name}" · ${it.portion_description ?? ''} · range ${it.grams_low}–${it.grams_high} g`}
                    </Typography>
                  </Box>
                  <Chip size="small" label={it.source === 'user' ? 'exact' : `${Math.round(it.confidence * 100)}% sure`} color={it.source === 'user' ? 'success' : 'default'} />
                </Stack>
                <Stack direction="row" sx={{ mt: 1, gap: 1, alignItems: 'center' }}>
                  <TextField label="Grams" type="number" value={it.grams} sx={{ maxWidth: 120 }}
                    onChange={(e) => setDraft(draft.map((d, j) => (j === idx ? { ...d, grams: Number(e.target.value), is_estimate: d.source === 'image' && Number(e.target.value) === d.base } : d)))} />
                  <Typography variant="body2" sx={{ color: 'text.secondary', flex: 1 }}>≈ {n0(it.kcal * (it.grams / Math.max(it.base, 1)))} kcal</Typography>
                  <Button size="small" onClick={() => setDraft(draft.map((d, j) => (j === idx ? { ...d, keep: !d.keep } : d)))}>{it.keep ? 'Remove' : 'Keep'}</Button>
                </Stack>
              </Box>
            ))}
            {meta && meta.unmatched.length > 0 && (
              <Alert severity="info">Couldn't match: {meta.unmatched.join(', ')}. Use the AI estimate tab to estimate an unmatched item by name and portion.</Alert>
            )}
            <Typography sx={{ fontWeight: 600 }}>Total to save: about {n0(total)} kcal</Typography>
            {confirm.isError && <Alert severity="error">{errorMessage(confirm.error)}</Alert>}
          </Stack>
        )}
      </DialogContent>
      <DialogActions>
        {draft ? <Button onClick={() => setDraft(null)}>Start over</Button> : <Button onClick={onDone}>Cancel</Button>}
        {!draft
          ? <Button variant="contained" disabled={!file} loading={analyze.isPending} onClick={() => analyze.mutate()}>Analyse photo</Button>
          : <Button variant="contained" disabled={!kept.length} loading={confirm.isPending} onClick={() => confirm.mutate()}>Save {kept.length} item(s)</Button>}
      </DialogActions>
    </>
  )
}

function SavedTab({ day, meal, onDone }: { day: string; meal: string; onDone: () => void }) {
  const q = useQuery({ queryKey: ['recipes'], queryFn: async () => (await api.get<Recipe[]>('/recipes')).data })
  const [servings, setServings] = useState<Record<number, number>>({})
  const toast = useToast()
  const invalidate = useInvalidateDiary()
  const log = useMutation({
    mutationFn: (r: Recipe) => api.post(`/recipes/${r.id}/log`, { logged_on: day, meal, servings: servings[r.id] ?? 1 }),
    onSuccess: () => { invalidate(); toast('Added to your diary'); onDone() },
  })
  return (
    <DialogContent>
      {q.data?.length === 0 && <EmptyState title="No saved meals or recipes yet" body="Save a meal from a meal plan, or create a recipe from the diary page." />}
      <List>
        {q.data?.map((r) => (
          <ListItem key={r.id} divider secondaryAction={
            <Stack direction="row" sx={{ gap: 1, alignItems: 'center' }}>
              <TextField type="number" size="small" label="Serv." value={servings[r.id] ?? 1} sx={{ width: 76 }}
                onChange={(e) => setServings({ ...servings, [r.id]: Number(e.target.value) })} />
              <Button size="small" variant="outlined" onClick={() => log.mutate(r)} loading={log.isPending && log.variables?.id === r.id}>Add</Button>
            </Stack>
          }>
            <ListItemText primary={r.name} secondary={`${r.kind === 'saved_meal' ? 'Saved meal' : 'Recipe'} · ${n0(r.per_serving.kcal)} kcal, ${n0(r.per_serving.protein)} g protein per serving`} sx={{ pr: 18 }} />
          </ListItem>
        ))}
      </List>
      {log.isError && <Alert severity="error">{errorMessage(log.error)}</Alert>}
    </DialogContent>
  )
}

function BarcodeTab({ day, meal, onDone }: { day: string; meal: string; onDone: () => void }) {
  const [code, setCode] = useState('')
  const [entries, setEntries] = useState<Entry[]>([])
  const toast = useToast()
  const invalidate = useInvalidateDiary()
  const lookup = useMutation({
    mutationFn: async () => (await api.get<Food>(`/foods/barcode/${code.trim()}`)).data,
    onSuccess: (f) => setEntries([{ food: f, quantity: 100, unit: 'g' }]),
  })
  const save = useMutation({
    mutationFn: () => api.post('/diary', { logged_on: day, meal, entries: entries.map((e) => ({ food_id: e.food.id, quantity: e.quantity, unit: e.unit })) }),
    onSuccess: () => { invalidate(); toast('Added to your diary'); onDone() },
  })
  const e = entries[0]
  return (
    <>
      <DialogContent>
        <Stack spacing={2}>
          <Typography variant="body2" sx={{ color: 'text.secondary' }}>Type the number under a packaged food's barcode. Data comes from Open Food Facts.</Typography>
          <Stack direction="row" sx={{ gap: 1 }}>
            <TextField label="Barcode" value={code} onChange={(ev) => setCode(ev.target.value.replace(/\D/g, ''))} slotProps={{ htmlInput: { inputMode: 'numeric' } }} />
            <Button variant="outlined" startIcon={<QrCodeScannerIcon />} disabled={code.length < 8} loading={lookup.isPending} onClick={() => lookup.mutate()}>Look up</Button>
          </Stack>
          {lookup.isError && <Alert severity="error">{errorMessage(lookup.error)}</Alert>}
          {e && (
            <Box>
              <Typography sx={{ fontWeight: 600 }}>{e.food.name}</Typography>
              <Typography variant="body2" sx={{ color: 'text.secondary', mb: 1 }}>per 100 g: {n0(e.food.kcal)} kcal · P {e.food.protein} g</Typography>
              <TextField label="Grams" type="number" value={e.quantity} sx={{ maxWidth: 140 }} onChange={(ev) => setEntries([{ ...e, quantity: Number(ev.target.value) }])} />
            </Box>
          )}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onDone}>Cancel</Button>
        <Button variant="contained" disabled={!e || !(e.quantity > 0)} loading={save.isPending} onClick={() => save.mutate()}>Save</Button>
      </DialogActions>
    </>
  )
}
