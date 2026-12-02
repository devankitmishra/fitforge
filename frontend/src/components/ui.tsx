import ChevronLeftIcon from '@mui/icons-material/ChevronLeft'
import ChevronRightIcon from '@mui/icons-material/ChevronRight'
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutlineOutlined'
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined'
import {
  Alert, Box, Button, Card, CardContent, Chip, CircularProgress, IconButton, LinearProgress, Skeleton, Stack, Tooltip, Typography,
} from '@mui/material'
import dayjs from 'dayjs'
import type { ReactNode } from 'react'
import { errorMessage } from '../api/client'

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ mb: 3, gap: 2, justifyContent: 'space-between', alignItems: { sm: 'flex-end' } }}>
      <Box>
        <Typography variant="h5">{title}</Typography>
        {subtitle && <Typography sx={{ color: 'text.secondary', mt: 0.5 }}>{subtitle}</Typography>}
      </Box>
      {action}
    </Stack>
  )
}

export function SectionCard({ title, action, children, subtitle }: { title?: string; subtitle?: string; action?: ReactNode; children: ReactNode }) {
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent sx={{ p: { xs: 2, md: 2.5 }, '&:last-child': { pb: { xs: 2, md: 2.5 } } }}>
        {(title || action) && (
          <Stack direction="row" sx={{ mb: 2, alignItems: 'center', justifyContent: 'space-between', gap: 1 }}>
            <Box>
              {title && <Typography variant="subtitle1">{title}</Typography>}
              {subtitle && <Typography variant="body2" sx={{ color: 'text.secondary' }}>{subtitle}</Typography>}
            </Box>
            {action}
          </Stack>
        )}
        {children}
      </CardContent>
    </Card>
  )
}

export function StatCard({ label, value, unit, hint, estimate, progress, color }: {
  label: string; value: ReactNode; unit?: string; hint?: ReactNode; estimate?: boolean; progress?: number; color?: string
}) {
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent sx={{ p: 2, '&:last-child': { pb: 2 } }}>
        <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 0.5 }}>
          <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6 }}>{label}</Typography>
          {estimate && <EstimateBadge />}
        </Stack>
        <Typography variant="h5" sx={{ color }}>
          {value}
          {unit && <Typography component="span" sx={{ ml: 0.5, color: 'text.secondary', fontWeight: 500 }}>{unit}</Typography>}
        </Typography>
        {progress !== undefined && (
          <LinearProgress variant="determinate" value={Math.max(0, Math.min(100, progress))} sx={{ mt: 1.5, height: 6, borderRadius: 3 }} />
        )}
        {hint && <Typography component="div" variant="body2" sx={{ color: 'text.secondary', mt: 1 }}>{hint}</Typography>}
      </CardContent>
    </Card>
  )
}

export function EstimateBadge({ title = 'Estimated from formulas, not measured. May be off by 10% or more.' }: { title?: string }) {
  return (
    <Tooltip title={title}>
      <Chip size="small" variant="outlined" icon={<InfoOutlinedIcon />} label="est." sx={{ height: 22, '& .MuiChip-label': { px: 0.75 } }} />
    </Tooltip>
  )
}

export function LoadingState({ rows = 3 }: { rows?: number }) {
  return (
    <Stack spacing={1.5} aria-busy="true">
      {Array.from({ length: rows }).map((_, i) => <Skeleton key={i} variant="rounded" height={72} />)}
    </Stack>
  )
}

export function Spinner() {
  return <Box sx={{ display: 'grid', placeItems: 'center', py: 6 }}><CircularProgress size={28} /></Box>
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <Alert severity="error" icon={<ErrorOutlineIcon />} action={onRetry && <Button color="inherit" size="small" onClick={onRetry}>Retry</Button>}>
      {errorMessage(error)}
    </Alert>
  )
}

export function EmptyState({ title, body, action, icon }: { title: string; body?: string; action?: ReactNode; icon?: ReactNode }) {
  return (
    <Stack sx={{ alignItems: 'center', textAlign: 'center', py: 5, px: 2, gap: 1 }}>
      {icon && <Box sx={{ color: 'text.secondary', '& svg': { fontSize: 40 } }}>{icon}</Box>}
      <Typography variant="subtitle1">{title}</Typography>
      {body && <Typography variant="body2" sx={{ color: 'text.secondary', maxWidth: 420 }}>{body}</Typography>}
      {action && <Box sx={{ mt: 1 }}>{action}</Box>}
    </Stack>
  )
}

export function MacroBar({ label, value, target, color, unit = 'g', overIsBad = true }: { label: string; value: number; target: number; color: string; unit?: string; overIsBad?: boolean }) {
  const pct = target > 0 ? (value / target) * 100 : 0
  return (
    <Box>
      <Stack direction="row" sx={{ justifyContent: 'space-between', mb: 0.5 }}>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>{label}</Typography>
        <Typography variant="body2" sx={{ color: 'text.secondary' }}>{Math.round(value)} / {Math.round(target)} {unit}</Typography>
      </Stack>
      <LinearProgress
        variant="determinate"
        value={Math.min(pct, 100)}
        sx={{ height: 8, borderRadius: 4, bgcolor: 'action.hover', '& .MuiLinearProgress-bar': { bgcolor: overIsBad && pct > 110 ? 'error.main' : color, borderRadius: 4 } }}
      />
    </Box>
  )
}

export function DateNav({ value, onChange }: { value: string; onChange: (d: string) => void }) {
  const d = dayjs(value)
  const isToday = d.isSame(dayjs(), 'day')
  return (
    <Stack direction="row" sx={{ alignItems: 'center', gap: 0.5 }}>
      <IconButton aria-label="Previous day" onClick={() => onChange(d.subtract(1, 'day').format('YYYY-MM-DD'))}><ChevronLeftIcon /></IconButton>
      <Typography sx={{ minWidth: 150, textAlign: 'center', fontWeight: 600 }}>{isToday ? 'Today' : d.format('ddd, D MMM YYYY')}</Typography>
      <IconButton aria-label="Next day" disabled={isToday} onClick={() => onChange(d.add(1, 'day').format('YYYY-MM-DD'))}><ChevronRightIcon /></IconButton>
      {!isToday && <Button size="small" onClick={() => onChange(dayjs().format('YYYY-MM-DD'))}>Today</Button>}
    </Stack>
  )
}

/** Responsive CSS-grid container. cols = min column width in px. */
export function GridBox({ min = 240, gap = 2, children }: { min?: number; gap?: number; children: ReactNode }) {
  return <Box sx={{ display: 'grid', gap, gridTemplateColumns: { xs: min <= 200 ? 'repeat(2, minmax(0, 1fr))' : '1fr', sm: `repeat(auto-fill, minmax(${min}px, 1fr))` } }}>{children}</Box>
}
