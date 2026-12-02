import AddIcon from '@mui/icons-material/Add'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined'
import NotificationsActiveOutlinedIcon from '@mui/icons-material/NotificationsActiveOutlined'
import {
  Alert, Box, Button, Card, Chip, Dialog, DialogActions, DialogContent, DialogTitle, IconButton, List, ListItem, ListItemText, MenuItem, Stack,
  Switch, TextField, ToggleButton, ToggleButtonGroup,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, errorMessage } from '../../api/client'
import type { Reminder } from '../../api/types'
import { EmptyState, LoadingState, PageHeader } from '../../components/ui'
import { titleCase, weekdayShort } from '../../format'

const KINDS = ['meal', 'water', 'workout', 'activity', 'weight', 'weekly_review']

export default function RemindersPage() {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['reminders'], queryFn: async () => (await api.get<Reminder[]>('/reminders')).data })
  const invalidate = () => qc.invalidateQueries({ queryKey: ['reminders'] })
  const toggle = useMutation({ mutationFn: (r: Reminder) => api.put(`/reminders/${r.id}`, { ...r, enabled: !r.enabled }), onSuccess: invalidate })
  const del = useMutation({ mutationFn: (id: number) => api.delete(`/reminders/${id}`), onSuccess: invalidate })
  const defaults = useMutation({ mutationFn: () => api.post('/reminders/defaults'), onSuccess: invalidate })
  const [open, setOpen] = useState<Partial<Reminder> | null>(null)
  const [perm, setPerm] = useState(typeof Notification !== 'undefined' ? Notification.permission : 'denied')

  return (
    <>
      <PageHeader title="Reminders" subtitle="Meals, water, workouts, weigh-ins and weekly reviews."
        action={<Button variant="contained" startIcon={<AddIcon />} onClick={() => setOpen({ kind: 'meal', label: '', time: '13:00', days: [0, 1, 2, 3, 4, 5, 6], enabled: true })}>New reminder</Button>} />
      {perm !== 'granted' && typeof Notification !== 'undefined' && (
        <Alert severity="info" sx={{ mb: 2 }} action={perm === 'default' && <Button color="inherit" startIcon={<NotificationsActiveOutlinedIcon />} onClick={async () => setPerm(await Notification.requestPermission())}>Allow</Button>}>
          {perm === 'denied' ? 'Notifications are blocked in your browser settings, so reminders will show inside the app instead.' : 'Allow notifications to get reminders even when this tab is in the background.'}
        </Alert>
      )}
      <Alert severity="warning" variant="outlined" sx={{ mb: 2 }}>Reminders fire while FitForge is open in a browser tab. Push notifications when the app is closed are planned.</Alert>
      {q.isLoading ? <LoadingState /> : q.data?.length === 0 ? (
        <Card><EmptyState title="No reminders yet" body="Start with suggestions based on your daily schedule." action={<Button variant="outlined" loading={defaults.isPending} onClick={() => defaults.mutate()}>Add suggested reminders</Button>} /></Card>
      ) : (
        <Card>
          <List>
            {q.data?.map((r) => (
              <ListItem key={r.id} divider secondaryAction={
                <Stack direction="row" sx={{ alignItems: 'center' }}>
                  <Switch checked={r.enabled} onChange={() => toggle.mutate(r)} slotProps={{ input: { 'aria-label': `Enable ${r.label}` } }} />
                  <IconButton aria-label="Delete" onClick={() => del.mutate(r.id)}><DeleteOutlineIcon /></IconButton>
                </Stack>
              } sx={{ pr: 14, opacity: r.enabled ? 1 : 0.55 }}>
                <ListItemText
                  primary={<Box component="span" sx={{ cursor: 'pointer' }} onClick={() => setOpen(r)}><b>{r.time}</b> · {r.label}</Box>}
                  slotProps={{ secondary: { component: 'div' } }}
                  secondary={<><Chip size="small" label={titleCase(r.kind)} sx={{ mr: 1, height: 20 }} />{r.days.length === 7 ? 'Every day' : r.days.map(weekdayShort).join(', ')}</>}
                />
              </ListItem>
            ))}
          </List>
        </Card>
      )}
      {open && <ReminderDialog initial={open} onClose={() => setOpen(null)} />}
    </>
  )
}

function ReminderDialog({ initial, onClose }: { initial: Partial<Reminder>; onClose: () => void }) {
  const qc = useQueryClient()
  const [r, setR] = useState(initial)
  const save = useMutation({
    mutationFn: () => (r.id ? api.put(`/reminders/${r.id}`, r) : api.post('/reminders', r)),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['reminders'] }); onClose() },
  })
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="xs">
      <DialogTitle>{r.id ? 'Edit reminder' : 'New reminder'}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          <TextField select label="Type" value={r.kind} onChange={(e) => setR({ ...r, kind: e.target.value })}>{KINDS.map((k) => <MenuItem key={k} value={k}>{titleCase(k)}</MenuItem>)}</TextField>
          <TextField label="Message" value={r.label} onChange={(e) => setR({ ...r, label: e.target.value })} />
          <TextField label="Time" type="time" value={r.time} onChange={(e) => setR({ ...r, time: e.target.value })} />
          <ToggleButtonGroup size="small" value={r.days} onChange={(_, v: number[]) => v.length && setR({ ...r, days: v.sort() })}>
            {[0, 1, 2, 3, 4, 5, 6].map((d) => <ToggleButton key={d} value={d}>{weekdayShort(d)}</ToggleButton>)}
          </ToggleButtonGroup>
          {save.isError && <Alert severity="error">{errorMessage(save.error)}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Cancel</Button><Button variant="contained" disabled={!r.label} loading={save.isPending} onClick={() => save.mutate()}>Save</Button></DialogActions>
    </Dialog>
  )
}
