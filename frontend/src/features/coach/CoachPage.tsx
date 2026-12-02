import DeleteSweepOutlinedIcon from '@mui/icons-material/DeleteSweepOutlined'
import SendIcon from '@mui/icons-material/Send'
import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined'
import { Alert, Avatar, Box, Card, Chip, CircularProgress, IconButton, Stack, TextField, Tooltip, Typography } from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Fragment, useEffect, useRef, useState, type ReactNode } from 'react'
import { api, errorMessage } from '../../api/client'
import type { CoachMsg } from '../../api/types'
import { ErrorState, LoadingState, PageHeader } from '../../components/ui'

const SUGGESTIONS = [
  'Am I progressing towards my target weight?',
  'What should I eat for dinner to meet my protein target?',
  'How much protein have I consumed today?',
  'How should I distribute my remaining weekly calorie budget?',
  'Why has my weight remained unchanged for two weeks?',
  "Suggest an alternative to today's workout.",
]
const TOOL_LABEL: Record<string, string> = {
  get_profile_and_targets: 'profile', get_nutrition: 'food diary', get_weight_trend: 'weight trend', get_weekly_budget: 'weekly budget',
  get_training_summary: 'workouts', get_plateau_insights: 'plateau analysis', suggest_foods: 'your foods', exercise_alternatives: 'exercise library',
}

/** Minimal, safe markdown: **bold**, _italic_ and "- " bullet lines. No HTML injection. */
function Rich({ text }: { text: string }) {
  const inline = (s: string): ReactNode[] =>
    s.split(/(\*\*[^*]+\*\*|_[^_]+_)/g).map((part, i) =>
      part.startsWith('**') ? <b key={i}>{part.slice(2, -2)}</b> : part.startsWith('_') && part.endsWith('_') && part.length > 2 ? <i key={i}>{part.slice(1, -1)}</i> : <Fragment key={i}>{part}</Fragment>)
  return (
    <>
      {text.split(/\n{2,}/).map((block, bi) => {
        const lines = block.split('\n')
        const bullets = lines.filter((l) => /^\s*[-*] /.test(l))
        if (bullets.length && bullets.length === lines.length - (lines[0] && !/^\s*[-*] /.test(lines[0]) ? 1 : 0)) {
          const head = /^\s*[-*] /.test(lines[0]) ? null : lines[0]
          return (
            <Box key={bi} sx={{ mb: 1 }}>
              {head && <Typography variant="body2">{inline(head)}</Typography>}
              <Box component="ul" sx={{ pl: 2.5, my: 0.5 }}>{bullets.map((l, i) => <Typography component="li" variant="body2" key={i}>{inline(l.replace(/^\s*[-*] /, ''))}</Typography>)}</Box>
            </Box>
          )
        }
        return <Typography key={bi} variant="body2" sx={{ mb: 1, whiteSpace: 'pre-line' }}>{inline(block)}</Typography>
      })}
    </>
  )
}

export default function CoachPage() {
  const qc = useQueryClient()
  const [text, setText] = useState('')
  const bottom = useRef<HTMLDivElement>(null)
  const history = useQuery({ queryKey: ['coach'], queryFn: async () => (await api.get<CoachMsg[]>('/ai/coach/history')).data })
  const send = useMutation({
    mutationFn: async (message: string) => (await api.post<CoachMsg>('/ai/coach', { message })).data,
    onMutate: (message) => {
      qc.setQueryData<CoachMsg[]>(['coach'], (old = []) => [...old, { id: -Date.now(), role: 'user', content: message, tools_used: [], created_at: '' }])
      setText('')
    },
    onSettled: () => qc.invalidateQueries({ queryKey: ['coach'] }),
  })
  const clear = useMutation({ mutationFn: () => api.delete('/ai/coach/history'), onSuccess: () => qc.setQueryData(['coach'], []) })
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth' }) }, [history.data?.length, send.isPending])

  const submit = (m: string) => { if (m.trim() && !send.isPending) send.mutate(m.trim()) }
  const msgs = history.data ?? []

  return (
    <>
      <PageHeader title="AI Coach" subtitle="Answers use your real logs: diary, weight, budget and workouts."
        action={msgs.length > 0 && <Tooltip title="Clear conversation"><IconButton onClick={() => clear.mutate()}><DeleteSweepOutlinedIcon /></IconButton></Tooltip>} />
      <Card sx={{ display: 'flex', flexDirection: 'column', height: { xs: 'calc(100vh - 220px)', md: 'calc(100vh - 240px)' }, minHeight: 420 }}>
        <Box sx={{ flex: 1, overflowY: 'auto', p: { xs: 2, md: 3 } }}>
          {history.isLoading && <LoadingState rows={2} />}
          {history.isError && <ErrorState error={history.error} />}
          {history.isSuccess && msgs.length === 0 && (
            <Stack sx={{ alignItems: 'center', textAlign: 'center', py: 4, gap: 2 }}>
              <Avatar sx={{ bgcolor: 'primary.main', width: 56, height: 56 }}><SmartToyOutlinedIcon /></Avatar>
              <Typography variant="h6">Ask about your progress, food or training</Typography>
              <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1, justifyContent: 'center', maxWidth: 720 }}>
                {SUGGESTIONS.map((s) => <Chip key={s} label={s} variant="outlined" onClick={() => submit(s)} />)}
              </Stack>
            </Stack>
          )}
          <Stack spacing={2}>
            {msgs.map((m) => (
              <Stack key={m.id} direction="row" sx={{ gap: 1.5, justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start' }}>
                {m.role === 'assistant' && <Avatar sx={{ bgcolor: 'primary.main', width: 32, height: 32 }}><SmartToyOutlinedIcon fontSize="small" /></Avatar>}
                <Box sx={{ maxWidth: '80%', px: 2, py: 1.25, borderRadius: 3, bgcolor: m.role === 'user' ? 'primary.main' : 'action.hover', color: m.role === 'user' ? 'primary.contrastText' : 'text.primary' }}>
                  {m.role === 'user' ? <Typography variant="body2">{m.content}</Typography> : <Rich text={m.content} />}
                  {m.tools_used.length > 0 && (
                    <Typography variant="caption" sx={{ color: 'text.secondary', display: 'block', mt: 0.5 }}>Checked: {m.tools_used.map((t) => TOOL_LABEL[t] ?? t).join(', ')}</Typography>
                  )}
                </Box>
              </Stack>
            ))}
            {send.isPending && <Stack direction="row" sx={{ gap: 1.5, alignItems: 'center' }}><CircularProgress size={18} /><Typography variant="body2" sx={{ color: 'text.secondary' }}>Looking at your data…</Typography></Stack>}
            {send.isError && <Alert severity="error">{errorMessage(send.error)}</Alert>}
            <div ref={bottom} />
          </Stack>
        </Box>
        <Box component="form" onSubmit={(e) => { e.preventDefault(); submit(text) }} sx={{ p: 2, borderTop: 1, borderColor: 'divider', display: 'flex', gap: 1 }}>
          <TextField placeholder="Ask your coach…" value={text} onChange={(e) => setText(e.target.value)} slotProps={{ htmlInput: { maxLength: 1000, 'aria-label': 'Message' } }} />
          <IconButton type="submit" color="primary" disabled={!text.trim() || send.isPending} aria-label="Send"><SendIcon /></IconButton>
        </Box>
      </Card>
      <Typography variant="caption" sx={{ color: 'text.secondary', display: 'block', mt: 1 }}>
        The coach gives general fitness guidance, not medical advice. For pain, injury, pregnancy or medical conditions, see a qualified professional.
      </Typography>
    </>
  )
}
