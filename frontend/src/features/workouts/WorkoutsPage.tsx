import { Tab, Tabs } from '@mui/material'
import { useState } from 'react'
import { PageHeader } from '../../components/ui'
import HistoryTab from './HistoryTab'
import LogWorkoutTab, { type WorkoutDraft } from './LogWorkoutTab'
import PlanTab from './PlanTab'
import TemplatesTab from './TemplatesTab'

export default function WorkoutsPage() {
  const [tab, setTab] = useState(0)
  const [draft, setDraft] = useState<WorkoutDraft | null>(null)
  const start = (d: WorkoutDraft) => { setDraft(d); setTab(1) }
  return (
    <>
      <PageHeader title="Workouts" subtitle="Your plan, workout logging and strength progress." />
      <Tabs value={tab} onChange={(_, v) => setTab(v)} variant="scrollable" sx={{ mb: 2 }}>
        <Tab label="My plan" /><Tab label="Log workout" /><Tab label="Progress & history" /><Tab label="Templates" />
      </Tabs>
      {tab === 0 && <PlanTab onStart={start} />}
      {tab === 1 && <LogWorkoutTab key={draft?.key ?? 'blank'} initial={draft} onSaved={() => { setDraft(null); setTab(2) }} />}
      {tab === 2 && <HistoryTab />}
      {tab === 3 && <TemplatesTab onStart={start} />}
    </>
  )
}
