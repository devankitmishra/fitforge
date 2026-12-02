import { alpha, createTheme } from '@mui/material/styles'

const brand = { main: '#0F9D7A', light: '#3DBB98', dark: '#0B7A5E' } // calm teal-green
const accent = '#F2994A'

export function buildTheme(mode: 'light' | 'dark') {
  const dark = mode === 'dark'
  return createTheme({
    palette: {
      mode,
      primary: { ...brand, contrastText: '#fff' },
      secondary: { main: accent },
      background: dark ? { default: '#0E1214', paper: '#161B1E' } : { default: '#F6F8F7', paper: '#FFFFFF' },
      divider: dark ? 'rgba(255,255,255,0.08)' : 'rgba(15,23,20,0.08)',
      text: dark ? { primary: '#E8ECEA', secondary: '#9AA5A0' } : { primary: '#14201B', secondary: '#5C6B65' },
    },
    shape: { borderRadius: 12 },
    typography: {
      fontFamily: '"Inter", system-ui, -apple-system, "Segoe UI", sans-serif',
      h4: { fontWeight: 700, letterSpacing: -0.4 },
      h5: { fontWeight: 700, letterSpacing: -0.3 },
      h6: { fontWeight: 650 },
      subtitle1: { fontWeight: 600 },
      subtitle2: { fontWeight: 600 },
      button: { textTransform: 'none', fontWeight: 600 },
      overline: { fontWeight: 600, letterSpacing: 0.8 },
    },
    components: {
      MuiCard: {
        defaultProps: { elevation: 0 },
        styleOverrides: { root: ({ theme }) => ({ border: `1px solid ${theme.palette.divider}`, backgroundImage: 'none' }) },
      },
      MuiPaper: { styleOverrides: { root: { backgroundImage: 'none' } } },
      MuiButton: { defaultProps: { disableElevation: true }, styleOverrides: { root: { borderRadius: 10 } } },
      MuiChip: { styleOverrides: { root: { fontWeight: 500 } } },
      MuiTextField: { defaultProps: { size: 'small', fullWidth: true } },
      MuiSelect: { defaultProps: { size: 'small' } },
      MuiListItemButton: {
        styleOverrides: {
          root: ({ theme }) => ({
            borderRadius: 10,
            '&.Mui-selected': { backgroundColor: alpha(theme.palette.primary.main, 0.12), color: theme.palette.primary.main },
            '&.Mui-selected .MuiListItemIcon-root': { color: theme.palette.primary.main },
          }),
        },
      },
      MuiTooltip: { defaultProps: { arrow: true } },
    },
  })
}

export const chartColors = { kcal: brand.main, protein: '#4C7EF3', carbs: accent, fat: '#C26DD8', target: '#9AA5A0', danger: '#E5484D' }
