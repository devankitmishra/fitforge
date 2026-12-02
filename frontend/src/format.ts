import dayjs from 'dayjs'

export const today = () => dayjs().format('YYYY-MM-DD')
export const fmtDay = (d: string) => dayjs(d).format('D MMM')
export const weekdayShort = (i: number) => ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][i]
export const n0 = (v: number | null | undefined) => (v === null || v === undefined ? '—' : Math.round(v).toLocaleString('en-IN'))
export const n1 = (v: number | null | undefined) => (v === null || v === undefined ? '—' : (Math.round(v * 10) / 10).toLocaleString('en-IN'))
export const signed = (v: number | null | undefined, digits = 0) =>
  v === null || v === undefined ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(digits)}`
export const titleCase = (s: string) => s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

export const GOAL_LABEL: Record<string, string> = {
  weight_loss: 'Weight loss',
  fat_loss: 'Fat loss (keep muscle)',
  muscle_gain: 'Muscle gain',
  maintenance: 'Weight maintenance',
  general_fitness: 'General fitness',
  strength: 'Strength',
  endurance: 'Endurance',
}
export const EQUIPMENT_LABEL: Record<string, string> = {
  none: 'No equipment', dumbbells: 'Dumbbells', barbell: 'Barbell', bench: 'Bench', machines: 'Gym machines', cables: 'Cable machine',
  pullup_bar: 'Pull-up bar', resistance_bands: 'Resistance bands', kettlebell: 'Kettlebell', treadmill: 'Treadmill',
  stationary_bike: 'Exercise bike', skipping_rope: 'Skipping rope', full_gym: 'Full gym access',
}
export const MEALS = ['breakfast', 'lunch', 'dinner', 'snack'] as const
