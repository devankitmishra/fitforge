import AddIcon from '@mui/icons-material/Add'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import {
  Alert, Autocomplete, Box, Button, Card, CardActions, CardContent, Dialog, DialogActions, DialogContent, DialogTitle, IconButton, Stack, TextField, Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, errorMessage } from '../../api/client'
import type { Exercise, Template } from '../../api/types'
import { EmptyState, LoadingState } from '../../components/ui'
import type { WorkoutDraft } from './LogWorkoutTab'
import { useExercises } from './PlanTab'

export default function TemplatesTab({ onStart }: { onStart: (d: WorkoutDraft) => void }) {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['templates'], queryFn: async () => (await api.get<Template[]>('/templates')).data })
  const del = useMutation({ mutationFn: (id: number) => api.delete(`/templates/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ['templates'] }) })
  const [open, setOpen] = useState(false)
  if (q.isLoading) return <LoadingState />
  return (
    <>
      <Button variant="contained" startIcon={<AddIcon />} onClick={() => setOpen(true)} sx={{ mb: 2 }}>New template</Button>
      {q.data?.length === 0 && <Card><EmptyState title="No templates yet" body="Save routines you repeat, like 'Home push day', and start them with one tap." /></Card>}
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
        {q.data?.map((t) => (
          <Card key={t.id}>
            <CardContent>
              <Typography variant="subtitle1">{t.name}</Typography>
              {t.items.map((i, k) => <Typography key={k} variant="body2" sx={{ color: 'text.secondary' }}>{i.exercise_name}: {i.sets} × {i.reps}</Typography>)}
            </CardContent>
            <CardActions sx={{ justifyContent: 'space-between', px: 2, pb: 2 }}>
              <Button size="small" variant="contained" startIcon={<PlayArrowIcon />}
                onClick={() => onStart({ key: `tpl-${t.id}-${Date.now()}`, name: t.name, plan_day_id: null, items: t.items.map((i) => ({ exercise_id: i.exercise_id, name: i.exercise_name, sets: i.sets, reps: i.reps })) })}>Start</Button>
              <IconButton aria-label="Delete template" onClick={() => del.mutate(t.id)}><DeleteOutlineIcon /></IconButton>
            </CardActions>
          </Card>
        ))}
      </Box>
      {open && <NewTemplate onClose={() => setOpen(false)} />}
    </>
  )
}

function NewTemplate({ onClose }: { onClose: () => void }) {
  const ex = useExercises()
  const qc = useQueryClient()
  const [name, setName] = useState('')
  const [items, setItems] = useState<{ ex: Exercise; sets: number; reps: string }[]>([])
  const [pick, setPick] = useState<Exercise | null>(null)
  const save = useMutation({
    mutationFn: () => api.post('/templates', { name, items: items.map((i) => ({ exercise_id: i.ex.id, sets: i.sets, reps: i.reps, rest_s: 90 })) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['templates'] }); onClose() },
  })
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>New workout template</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          <TextField label="Template name" value={name} onChange={(e) => setName(e.target.value)} />
          {items.map((i, k) => (
            <Stack key={k} direction="row" sx={{ gap: 1, alignItems: 'center' }}>
              <Typography sx={{ flex: 1 }}>{i.ex.name}</Typography>
              <TextField label="Sets" type="number" value={i.sets} sx={{ maxWidth: 80 }} onChange={(e) => setItems(items.map((x, j) => (j === k ? { ...x, sets: Number(e.target.value) } : x)))} />
              <TextField label="Reps" value={i.reps} sx={{ maxWidth: 100 }} onChange={(e) => setItems(items.map((x, j) => (j === k ? { ...x, reps: e.target.value } : x)))} />
              <IconButton onClick={() => setItems(items.filter((_, j) => j !== k))}><DeleteOutlineIcon /></IconButton>
            </Stack>
          ))}
          <Stack direction="row" sx={{ gap: 1 }}>
            <Autocomplete sx={{ flex: 1 }} options={ex.data ?? []} value={pick} onChange={(_, v) => setPick(v)} getOptionLabel={(o) => o.name} groupBy={(o) => o.category}
              isOptionEqualToValue={(a, b) => a.id === b.id} renderInput={(p) => <TextField {...p} label="Exercise" />} />
            <Button variant="outlined" disabled={!pick} onClick={() => { setItems([...items, { ex: pick!, sets: 3, reps: '8-12' }]); setPick(null) }}>Add</Button>
          </Stack>
          {save.isError && <Alert severity="error">{errorMessage(save.error)}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Cancel</Button><Button variant="contained" disabled={name.length < 2 || !items.length} loading={save.isPending} onClick={() => save.mutate()}>Save</Button></DialogActions>
    </Dialog>
  )
}
