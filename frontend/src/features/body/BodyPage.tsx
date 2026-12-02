import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined'
import { Alert, Box, Button, IconButton, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, ToggleButton, ToggleButtonGroup } from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { CartesianGrid, Line, LineChart, Tooltip, XAxis, YAxis } from 'recharts'
import { api, errorMessage } from '../../api/client'
import type { BodyMetric } from '../../api/types'
import { ChartBox, useChartStyle } from '../../components/charts'
import { useToast } from '../../components/Toast'
import { EmptyState, LoadingState, PageHeader, SectionCard } from '../../components/ui'
import { fmtDay, today } from '../../format'
import { chartColors } from '../../theme'

const FIELDS = [
  ['weight_kg', 'Weight (kg)'], ['waist_cm', 'Waist (cm)'], ['chest_cm', 'Chest (cm)'], ['hips_cm', 'Hips (cm)'], ['arm_cm', 'Arm (cm)'], ['thigh_cm', 'Thigh (cm)'],
] as const
type Key = (typeof FIELDS)[number][0]

export default function BodyPage() {
  const qc = useQueryClient()
  const toast = useToast()
  const s = useChartStyle()
  const [range, setRange] = useState(90)
  const [form, setForm] = useState<Record<string, string>>({ measured_on: today() })
  const [metric, setMetric] = useState<Key>('weight_kg')
  const q = useQuery({
    queryKey: ['body', range],
    queryFn: async () => (await api.get<BodyMetric[]>('/metrics/body', { params: { start: dayjs().subtract(range, 'day').format('YYYY-MM-DD') } })).data,
  })
  const save = useMutation({
    mutationFn: () => api.post('/metrics/body', Object.fromEntries(Object.entries(form).map(([k, v]) => [k, k === 'measured_on' ? v : v === '' ? null : Number(v)]))),
    onSuccess: () => { ['body', 'dashboard'].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); toast('Saved. Your targets update automatically.'); setForm({ measured_on: today() }) },
  })
  const del = useMutation({ mutationFn: (id: number) => api.delete(`/metrics/body/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ['body'] }) })
  const data = (q.data ?? []).filter((m) => m[metric] !== null).map((m) => ({ day: fmtDay(m.measured_on), v: m[metric] }))

  return (
    <>
      <PageHeader title="Body & weight" subtitle="Weigh in on most mornings, measure your waist weekly. The trend matters more than any single reading." />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1.4fr' }, alignItems: 'start' }}>
        <SectionCard title="Log measurements">
          <Stack spacing={1.5}>
            <TextField label="Date" type="date" value={form.measured_on} onChange={(e) => setForm({ ...form, measured_on: e.target.value })} slotProps={{ htmlInput: { max: today() } }} />
            <Box sx={{ display: 'grid', gap: 1.5, gridTemplateColumns: '1fr 1fr' }}>
              {FIELDS.map(([k, l]) => <TextField key={k} label={l} type="number" value={form[k] ?? ''} onChange={(e) => setForm({ ...form, [k]: e.target.value })} slotProps={{ htmlInput: { step: 0.1 } }} />)}
            </Box>
            {save.isError && <Alert severity="error">{errorMessage(save.error)}</Alert>}
            <Box><Button variant="contained" loading={save.isPending} disabled={!FIELDS.some(([k]) => form[k])} onClick={() => save.mutate()}>Save</Button></Box>
          </Stack>
        </SectionCard>
        <SectionCard title="Trend" action={
          <ToggleButtonGroup size="small" exclusive value={range} onChange={(_, v) => v && setRange(v)}>
            <ToggleButton value={30}>30d</ToggleButton><ToggleButton value={90}>90d</ToggleButton><ToggleButton value={365}>1y</ToggleButton>
          </ToggleButtonGroup>
        }>
          <ToggleButtonGroup size="small" exclusive value={metric} onChange={(_, v) => v && setMetric(v)} sx={{ mb: 2, flexWrap: 'wrap' }}>
            {FIELDS.map(([k, l]) => <ToggleButton key={k} value={k}>{l.split(' ')[0]}</ToggleButton>)}
          </ToggleButtonGroup>
          {q.isLoading ? <LoadingState rows={1} /> : data.length < 2 ? <EmptyState title="Not enough entries yet" body="Log at least two measurements to see a trend." /> : (
            <ChartBox height={260}>
              <LineChart data={data} margin={{ left: -8, right: 8, top: 8 }}>
                <CartesianGrid {...s.grid} />
                <XAxis dataKey="day" {...s.axis} minTickGap={20} />
                <YAxis {...s.axis} domain={['dataMin - 1', 'dataMax + 1']} tickFormatter={(v: number) => v.toFixed(0)} />
                <Tooltip {...s.tooltip} />
                <Line dataKey="v" name={FIELDS.find(([k]) => k === metric)?.[1]} stroke={chartColors.kcal} strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ChartBox>
          )}
        </SectionCard>
      </Box>
      {!!q.data?.length && (
        <Box sx={{ mt: 2 }}>
          <SectionCard title="History">
            <Box sx={{ overflowX: 'auto' }}>
              <Table size="small">
                <TableHead><TableRow><TableCell>Date</TableCell>{FIELDS.map(([k, l]) => <TableCell key={k} align="right">{l}</TableCell>)}<TableCell /></TableRow></TableHead>
                <TableBody>
                  {[...q.data].reverse().map((m) => (
                    <TableRow key={m.id} hover>
                      <TableCell>{dayjs(m.measured_on).format('D MMM YYYY')}</TableCell>
                      {FIELDS.map(([k]) => <TableCell key={k} align="right">{m[k] ?? '—'}</TableCell>)}
                      <TableCell><IconButton size="small" aria-label="Delete" onClick={() => del.mutate(m.id)}><DeleteOutlineIcon fontSize="small" /></IconButton></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Box>
          </SectionCard>
        </Box>
      )}
    </>
  )
}
