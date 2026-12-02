import { Autocomplete, Box, TextField, Typography } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api } from '../../api/client'
import type { Food } from '../../api/types'

function useDebounced<T>(value: T, ms = 250) {
  const [v, setV] = useState(value)
  useEffect(() => {
    const id = setTimeout(() => setV(value), ms)
    return () => clearTimeout(id)
  }, [value, ms])
  return v
}

export function FoodSearch({ value, onChange, label = 'Search food' }: { value: Food | null; onChange: (f: Food | null) => void; label?: string }) {
  const [input, setInput] = useState('')
  const q = useDebounced(input)
  const results = useQuery({
    queryKey: ['foods', 'search', q],
    queryFn: async () => (await api.get<Food[]>('/foods', { params: { q, limit: 25 } })).data,
    staleTime: 5 * 60_000,
  })
  // Never show results for a different query than what's typed (avoids picking a stale option mid-typing).
  const settled = q === input && !results.isFetching
  return (
    <Autocomplete
      value={value}
      options={settled ? results.data ?? [] : []}
      loading={!settled}
      loadingText="Searching…"
      filterOptions={(x) => x} // server-side fuzzy search
      getOptionLabel={(o) => o.name}
      isOptionEqualToValue={(a, b) => a.id === b.id}
      onChange={(_, v) => onChange(v)}
      onInputChange={(_, v) => setInput(v)}
      renderOption={(props, o) => {
        const { key, ...rest } = props
        return (
          <Box component="li" key={key} {...rest} sx={{ display: 'block !important' }}>
            <Typography>{o.name}</Typography>
            <Typography variant="caption" sx={{ color: 'text.secondary' }}>
              per 100 g: {Math.round(o.kcal)} kcal · P {o.protein} · C {o.carbs} · F {o.fat}{o.source !== 'curated' ? ` · ${o.source}` : ''}
            </Typography>
          </Box>
        )
      }}
      renderInput={(params) => <TextField {...params} label={label} placeholder="e.g. oats, dal, egg" />}
    />
  )
}

export function unitOptions(food: Food | null): string[] {
  if (!food) return ['g']
  return ['g', ...Object.keys(food.units).filter((u) => u !== 'ml'), ...(food.units.ml ? ['ml'] : [])]
}

export function gramsFor(food: Food, qty: number, unit: string) {
  return unit === 'g' || unit === 'ml' ? qty : qty * (food.units[unit] ?? 0)
}

export function macrosFor(food: Food, grams: number) {
  const f = grams / 100
  return { kcal: food.kcal * f, protein: food.protein * f, carbs: food.carbs * f, fat: food.fat * f }
}
