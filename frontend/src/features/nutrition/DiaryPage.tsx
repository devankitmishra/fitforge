import AddIcon from '@mui/icons-material/Add'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined'
import EditOutlinedIcon from '@mui/icons-material/EditOutlined'
import MenuBookOutlinedIcon from '@mui/icons-material/MenuBookOutlined'
import RestaurantIcon from '@mui/icons-material/Restaurant'
import {
  Alert, Box, Button, Card, CardContent, Chip, Dialog, DialogActions, DialogContent, DialogTitle, Divider, IconButton, List, ListItem,
  ListItemText, Stack, TextField, Tooltip, Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, errorMessage } from '../../api/client'
import type { Diary, FoodLog } from '../../api/types'
import { useToast } from '../../components/Toast'
import { DateNav, ErrorState, EstimateBadge, LoadingState, MacroBar, PageHeader, SectionCard } from '../../components/ui'
import { n0, titleCase, today } from '../../format'
import { chartColors } from '../../theme'
import AddFoodDialog, { EntryBuilder } from './AddFoodDialog'

export default function DiaryPage() {
  const [day, setDay] = useState(today())
  const [adding, setAdding] = useState<string | null>(null)
  const [editing, setEditing] = useState<FoodLog | null>(null)
  const [recipeOpen, setRecipeOpen] = useState(false)
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery({ queryKey: ['diary', day], queryFn: async () => (await api.get<Diary>(`/diary/${day}`)).data })
  const del = useMutation({
    mutationFn: (id: number) => api.delete(`/diary/entries/${id}`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['diary'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); toast('Entry removed', 'info') },
  })

  return (
    <>
      <PageHeader title="Food diary" subtitle="Log meals by search, AI estimate, photo, saved meal or barcode."
        action={<Stack direction="row" sx={{ gap: 1 }}>
          <Button variant="outlined" startIcon={<MenuBookOutlinedIcon />} onClick={() => setRecipeOpen(true)}>New recipe</Button>
          <Button variant="contained" startIcon={<AddIcon />} onClick={() => setAdding('breakfast')}>Add food</Button>
        </Stack>} />
      <Box sx={{ mb: 2 }}><DateNav value={day} onChange={setDay} /></Box>

      {q.isLoading && <LoadingState rows={4} />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && (
        <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '2fr 1fr' }, alignItems: 'start' }}>
          <Stack spacing={2}>
            {q.data.meals.map((g) => (
              <Card key={g.meal}>
                <CardContent sx={{ pb: '8px !important' }}>
                  <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
                    <Box>
                      <Typography variant="subtitle1">{titleCase(g.meal)}</Typography>
                      <Typography variant="body2" sx={{ color: 'text.secondary' }}>{n0(g.totals.kcal)} kcal · P {n0(g.totals.protein)} g · C {n0(g.totals.carbs)} g · F {n0(g.totals.fat)} g</Typography>
                    </Box>
                    <Button size="small" startIcon={<AddIcon />} onClick={() => setAdding(g.meal)}>Add</Button>
                  </Stack>
                  {g.entries.length === 0 ? (
                    <Typography variant="body2" sx={{ color: 'text.secondary', py: 1.5 }}>Nothing logged yet.</Typography>
                  ) : (
                    <List dense>
                      {g.entries.map((e) => (
                        <ListItem key={e.id} divider secondaryAction={
                          <Stack direction="row">
                            {(e.food_id || e.method === 'ai_estimate') && <Tooltip title="Edit quantity"><IconButton size="small" onClick={() => setEditing(e)}><EditOutlinedIcon fontSize="small" /></IconButton></Tooltip>}
                            <Tooltip title="Delete"><IconButton size="small" onClick={() => del.mutate(e.id)}><DeleteOutlineIcon fontSize="small" /></IconButton></Tooltip>
                          </Stack>
                        } sx={{ pr: 10 }}>
                          <ListItemText
                            slotProps={{ primary: { component: 'div' } }}
                            primary={<Stack direction="row" sx={{ gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
                              <span>{e.name}</span>
                              {e.is_estimate && <EstimateBadge title={`${e.method === 'ai_estimate' ? 'AI' : 'Photo'} estimate: ${n0(e.kcal_low)}–${n0(e.kcal_high)} kcal`} />}
                              {e.method !== 'manual' && <Chip size="small" variant="outlined" label={e.method} sx={{ height: 20 }} />}
                              {e.is_social_event && <Chip size="small" color="secondary" label="event" sx={{ height: 20 }} />}
                            </Stack>}
                            secondary={`${e.quantity} ${e.unit}${e.unit !== 'g' ? ` (${n0(e.grams)} g)` : ''} · ${n0(e.kcal)} kcal${e.is_estimate && e.kcal_low !== null ? ` (range ${n0(e.kcal_low)}–${n0(e.kcal_high)} kcal)` : ''} · P ${n0(e.protein)} g`}
                          />
                        </ListItem>
                      ))}
                    </List>
                  )}
                </CardContent>
              </Card>
            ))}
          </Stack>

          <Box sx={{ position: { md: 'sticky' }, top: { md: 88 } }}>
            <SectionCard title="Daily summary">
              <Typography variant="h4">{n0(q.data.totals.kcal)} <Typography component="span" sx={{ color: 'text.secondary' }}>/ {n0(q.data.targets.kcal)} kcal</Typography></Typography>
              <Typography variant="body2" sx={{ color: q.data.remaining.kcal < 0 ? 'error.main' : 'text.secondary', mb: 2 }}>
                {q.data.remaining.kcal >= 0 ? `${n0(q.data.remaining.kcal)} kcal left` : `${n0(-q.data.remaining.kcal)} kcal over. That's fine; your weekly budget will balance it.`}
              </Typography>
              <Stack spacing={1.5}>
                <MacroBar label="Protein" value={q.data.totals.protein} target={q.data.targets.protein} color={chartColors.protein} />
                <MacroBar label="Carbs" value={q.data.totals.carbs} target={q.data.targets.carbs} color={chartColors.carbs} />
                <MacroBar label="Fat" value={q.data.totals.fat} target={q.data.targets.fat} color={chartColors.fat} />
                <MacroBar label="Fibre" value={q.data.totals.fiber} target={q.data.targets.fiber} color={chartColors.kcal} overIsBad={false} />
              </Stack>
              {q.data.has_estimates && <Alert severity="info" sx={{ mt: 2 }}>Some entries are estimates, so today's total is approximate.</Alert>}
            </SectionCard>
          </Box>
        </Box>
      )}
      {q.data && q.data.totals.kcal === 0 && (
        <Stack sx={{ alignItems: 'center', mt: 3, color: 'text.secondary', gap: 1 }}><RestaurantIcon /><Typography variant="body2">Tip: generate a meal plan, then log a whole meal with one tap.</Typography></Stack>
      )}

      {adding && <AddFoodDialog open day={day} defaultMeal={adding} onClose={() => setAdding(null)} />}
      {editing && <EditEntryDialog entry={editing} onClose={() => setEditing(null)} />}
      {recipeOpen && <RecipeDialog onClose={() => setRecipeOpen(false)} />}
    </>
  )
}

function EditEntryDialog({ entry, onClose }: { entry: FoodLog; onClose: () => void }) {
  const [qty, setQty] = useState(String(entry.quantity))
  const qc = useQueryClient()
  const m = useMutation({
    mutationFn: () => api.patch(`/diary/entries/${entry.id}`, { quantity: Number(qty) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['diary'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); onClose() },
  })
  return (
    <Dialog open onClose={onClose} maxWidth="xs" fullWidth>
      <DialogTitle>Edit {entry.name}</DialogTitle>
      <DialogContent>
        <TextField sx={{ mt: 1 }} label={`Quantity (${entry.unit})`} type="number" value={qty} onChange={(e) => setQty(e.target.value)} />
        {entry.is_estimate && <Alert severity="info" sx={{ mt: 2 }}>
          {entry.method === 'ai_estimate'
            ? 'Changing grams scales the existing AI nutrition estimate; the nutrition values remain approximate.'
            : 'Saving an exact quantity turns this photo estimate into a measured entry.'}
        </Alert>}
        {m.isError && <Alert severity="error" sx={{ mt: 2 }}>{errorMessage(m.error)}</Alert>}
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Cancel</Button><Button variant="contained" disabled={!(Number(qty) > 0)} loading={m.isPending} onClick={() => m.mutate()}>Save</Button></DialogActions>
    </Dialog>
  )
}

function RecipeDialog({ onClose }: { onClose: () => void }) {
  const [name, setName] = useState('')
  const [servings, setServings] = useState('2')
  const [instructions, setInstructions] = useState('')
  const [entries, setEntries] = useState<Parameters<typeof EntryBuilder>[0]['entries']>([])
  const qc = useQueryClient()
  const toast = useToast()
  const m = useMutation({
    mutationFn: () => api.post('/recipes', { name, servings: Number(servings), instructions: instructions || null, kind: 'recipe',
      items: entries.map((e) => ({ food_id: e.food.id, quantity: e.quantity, unit: e.unit })) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['recipes'] }); toast('Recipe saved. Log it from Add food > Saved & recipes'); onClose() },
  })
  return (
    <Dialog open onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>New recipe</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          <Stack direction="row" sx={{ gap: 1 }}>
            <TextField label="Recipe name" value={name} onChange={(e) => setName(e.target.value)} />
            <TextField label="Servings" type="number" value={servings} onChange={(e) => setServings(e.target.value)} sx={{ maxWidth: 110 }} />
          </Stack>
          <Divider textAlign="left"><Typography variant="caption">Ingredients (whole recipe)</Typography></Divider>
          <EntryBuilder entries={entries} setEntries={setEntries} />
          <TextField label="Method (optional)" multiline minRows={2} value={instructions} onChange={(e) => setInstructions(e.target.value)} />
          {m.isError && <Alert severity="error">{errorMessage(m.error)}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={name.length < 2 || !entries.length || !(Number(servings) > 0)} loading={m.isPending} onClick={() => m.mutate()}>Save recipe</Button></DialogActions>
    </Dialog>
  )
}
