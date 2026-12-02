import AssessmentOutlinedIcon from '@mui/icons-material/AssessmentOutlined'
import AccountBalanceWalletOutlinedIcon from '@mui/icons-material/AccountBalanceWalletOutlined'
import DarkModeOutlinedIcon from '@mui/icons-material/DarkModeOutlined'
import DashboardOutlinedIcon from '@mui/icons-material/DashboardOutlined'
import DirectionsRunIcon from '@mui/icons-material/DirectionsRun'
import FitnessCenterIcon from '@mui/icons-material/FitnessCenter'
import LightModeOutlinedIcon from '@mui/icons-material/LightModeOutlined'
import LogoutIcon from '@mui/icons-material/Logout'
import MenuBookOutlinedIcon from '@mui/icons-material/MenuBookOutlined'
import MenuIcon from '@mui/icons-material/Menu'
import MonitorWeightOutlinedIcon from '@mui/icons-material/MonitorWeightOutlined'
import NotificationsNoneIcon from '@mui/icons-material/NotificationsNone'
import RestaurantMenuIcon from '@mui/icons-material/RestaurantMenu'
import RestaurantIcon from '@mui/icons-material/Restaurant'
import SettingsOutlinedIcon from '@mui/icons-material/SettingsOutlined'
import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined'
import {
  AppBar, Avatar, Box, Divider, Drawer, IconButton, List, ListItemButton, ListItemIcon, ListItemText, ListSubheader, Menu, MenuItem,
  Toolbar, Tooltip, Typography, useMediaQuery, useTheme,
} from '@mui/material'
import { useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { useReminderPoller } from '../features/reminders/useReminderPoller'
import { setMobileNav, signedOut, toggleTheme, useAppDispatch, useAppSelector } from '../store'

const WIDTH = 248
type NavItem = { to: string; label: string; icon: ReactNode }
const SECTIONS: { title: string; items: NavItem[] }[] = [
  { title: 'Overview', items: [
    { to: '/', label: 'Dashboard', icon: <DashboardOutlinedIcon /> },
    { to: '/coach', label: 'AI Coach', icon: <SmartToyOutlinedIcon /> },
  ] },
  { title: 'Nutrition', items: [
    { to: '/diary', label: 'Food diary', icon: <RestaurantIcon /> },
    { to: '/meal-plans', label: 'Meal plans', icon: <RestaurantMenuIcon /> },
    { to: '/budget', label: 'Calorie budget', icon: <AccountBalanceWalletOutlinedIcon /> },
  ] },
  { title: 'Training', items: [
    { to: '/workouts', label: 'Workouts', icon: <FitnessCenterIcon /> },
    { to: '/cardio', label: 'Cardio & steps', icon: <DirectionsRunIcon /> },
    { to: '/lessons', label: 'Lessons', icon: <MenuBookOutlinedIcon /> },
  ] },
  { title: 'Progress', items: [
    { to: '/body', label: 'Body & weight', icon: <MonitorWeightOutlinedIcon /> },
    { to: '/reports', label: 'Reports', icon: <AssessmentOutlinedIcon /> },
    { to: '/reminders', label: 'Reminders', icon: <NotificationsNoneIcon /> },
    { to: '/settings', label: 'Settings', icon: <SettingsOutlinedIcon /> },
  ] },
]

function Brand() {
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.2, px: 2.5, height: 64 }}>
      <Box sx={{ width: 32, height: 32, borderRadius: 2, bgcolor: 'primary.main', display: 'grid', placeItems: 'center', color: '#fff' }}>
        <FitnessCenterIcon fontSize="small" />
      </Box>
      <Typography variant="h6" sx={{ letterSpacing: -0.3 }}>FitForge</Typography>
    </Box>
  )
}

function Nav({ onNavigate }: { onNavigate?: () => void }) {
  const { pathname } = useLocation()
  return (
    <Box sx={{ overflowY: 'auto', pb: 2 }}>
      {SECTIONS.map((s) => (
        <List key={s.title} dense subheader={<ListSubheader sx={{ bgcolor: 'transparent', lineHeight: '32px', fontWeight: 600 }}>{s.title}</ListSubheader>} sx={{ px: 1.5 }}>
          {s.items.map((it) => {
            const selected = it.to === '/' ? pathname === '/' : pathname.startsWith(it.to)
            return (
              <ListItemButton key={it.to} component={NavLink} to={it.to} selected={selected} onClick={onNavigate} sx={{ mb: 0.25 }}>
                <ListItemIcon sx={{ minWidth: 36 }}>{it.icon}</ListItemIcon>
                <ListItemText primary={it.label} slotProps={{ primary: { sx: { fontWeight: selected ? 600 : 500, fontSize: 14 } } }} />
              </ListItemButton>
            )
          })}
        </List>
      ))}
    </Box>
  )
}

export default function AppShell() {
  const theme = useTheme()
  const desktop = useMediaQuery(theme.breakpoints.up('md'))
  const dispatch = useAppDispatch()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { user } = useAppSelector((s) => s.auth)
  const { themeMode, mobileNavOpen } = useAppSelector((s) => s.ui)
  const [menu, setMenu] = useState<HTMLElement | null>(null)
  useReminderPoller()

  const logout = async () => {
    await api.post('/auth/logout').catch(() => undefined)
    dispatch(signedOut())
    qc.clear()
    navigate('/login')
  }

  const drawer = (
    <>
      <Brand />
      <Divider />
      <Nav onNavigate={() => dispatch(setMobileNav(false))} />
    </>
  )

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh', bgcolor: 'background.default' }}>
      {desktop ? (
        <Drawer variant="permanent" sx={{ width: WIDTH, flexShrink: 0, '& .MuiDrawer-paper': { width: WIDTH, boxSizing: 'border-box' } }}>
          {drawer}
        </Drawer>
      ) : (
        <Drawer open={mobileNavOpen} onClose={() => dispatch(setMobileNav(false))} sx={{ '& .MuiDrawer-paper': { width: WIDTH } }}>
          {drawer}
        </Drawer>
      )}
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <AppBar position="sticky" color="inherit" elevation={0} sx={{ borderBottom: 1, borderColor: 'divider', bgcolor: 'background.paper' }}>
          <Toolbar sx={{ gap: 1 }}>
            {!desktop && (
              <IconButton edge="start" aria-label="Open menu" onClick={() => dispatch(setMobileNav(true))}><MenuIcon /></IconButton>
            )}
            <Box sx={{ flex: 1 }} />
            <Tooltip title={themeMode === 'light' ? 'Dark mode' : 'Light mode'}>
              <IconButton aria-label="Toggle theme" onClick={() => dispatch(toggleTheme())}>
                {themeMode === 'light' ? <DarkModeOutlinedIcon /> : <LightModeOutlinedIcon />}
              </IconButton>
            </Tooltip>
            <IconButton aria-label="Account" onClick={(e) => setMenu(e.currentTarget)}>
              <Avatar sx={{ width: 32, height: 32, bgcolor: 'primary.main', fontSize: 14 }}>{user?.name?.[0]?.toUpperCase() ?? '?'}</Avatar>
            </IconButton>
            <Menu anchorEl={menu} open={!!menu} onClose={() => setMenu(null)}>
              <Box sx={{ px: 2, py: 1 }}>
                <Typography variant="subtitle2">{user?.name}</Typography>
                <Typography variant="body2" sx={{ color: 'text.secondary' }}>{user?.email}</Typography>
              </Box>
              <Divider />
              <MenuItem onClick={() => { setMenu(null); navigate('/settings') }}><SettingsOutlinedIcon fontSize="small" sx={{ mr: 1 }} />Settings</MenuItem>
              <MenuItem onClick={logout}><LogoutIcon fontSize="small" sx={{ mr: 1 }} />Log out</MenuItem>
            </Menu>
          </Toolbar>
        </AppBar>
        <Box component="main" sx={{ p: { xs: 2, md: 4 }, maxWidth: 1280, mx: 'auto' }}>
          <Outlet />
        </Box>
      </Box>
    </Box>
  )
}
