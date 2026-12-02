import { useTheme } from '@mui/material'
import type { ReactElement } from 'react'
import { ResponsiveContainer } from 'recharts'

/** Shared axis/tooltip styling so every chart matches the theme in light and dark mode. */
export function useChartStyle() {
  const t = useTheme()
  return {
    axis: { stroke: t.palette.text.secondary, fontSize: 12, tickLine: false, axisLine: false },
    grid: { stroke: t.palette.divider, strokeDasharray: '3 3', vertical: false },
    tooltip: {
      contentStyle: { background: t.palette.background.paper, border: `1px solid ${t.palette.divider}`, borderRadius: 10, fontSize: 13 },
      labelStyle: { color: t.palette.text.primary, fontWeight: 600 },
      itemStyle: { color: t.palette.text.primary },
    },
    text: t.palette.text.secondary,
  }
}

export function ChartBox({ height = 240, children }: { height?: number; children: ReactElement }) {
  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer>
    </div>
  )
}
