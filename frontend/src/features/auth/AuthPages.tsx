import FitnessCenterIcon from '@mui/icons-material/FitnessCenter'
import { Alert, Box, Button, Card, CardContent, Link, Stack, TextField, Typography } from '@mui/material'
import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Navigate, Link as RouterLink, useNavigate } from 'react-router-dom'
import { api, errorMessage } from '../../api/client'
import type { TokenOut } from '../../api/types'
import { Spinner } from '../../components/ui'
import { signedIn, useAppDispatch, useAppSelector } from '../../store'

function AuthLayout({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <Box sx={{ minHeight: '100vh', display: 'grid', placeItems: 'center', p: 2, bgcolor: 'background.default',
      backgroundImage: (t) => `radial-gradient(circle at 20% 10%, ${t.palette.primary.main}22, transparent 40%)` }}>
      <Card sx={{ width: '100%', maxWidth: 420 }}>
        <CardContent sx={{ p: 4 }}>
          <Stack direction="row" sx={{ alignItems: 'center', gap: 1.2, mb: 3 }}>
            <Box sx={{ width: 36, height: 36, borderRadius: 2, bgcolor: 'primary.main', display: 'grid', placeItems: 'center', color: '#fff' }}>
              <FitnessCenterIcon fontSize="small" />
            </Box>
            <Typography variant="h6">FitForge</Typography>
          </Stack>
          <Typography variant="h5">{title}</Typography>
          <Typography sx={{ color: 'text.secondary', mb: 3 }}>{subtitle}</Typography>
          {children}
        </CardContent>
      </Card>
    </Box>
  )
}

function useAuthSubmit(path: '/auth/login' | '/auth/register') {
  const dispatch = useAppDispatch()
  const navigate = useNavigate()
  return useMutation({
    mutationFn: async (body: Record<string, string>) => (await api.post<TokenOut>(path, body)).data,
    onSuccess: (d) => {
      dispatch(signedIn({ accessToken: d.access_token, user: d.user }))
      navigate(d.user.onboarding_complete ? '/' : '/onboarding', { replace: true })
    },
  })
}

export function LoginPage() {
  const status = useAppSelector((s) => s.auth.status)
  const [form, setForm] = useState({ email: '', password: '' })
  const m = useAuthSubmit('/auth/login')
  if (status === 'unknown') return <Spinner />
  if (status === 'authenticated') return <Navigate to="/" replace />
  const submit = (e: FormEvent) => { e.preventDefault(); m.mutate(form) }
  return (
    <AuthLayout title="Welcome back" subtitle="Log in to continue your progress.">
      <Stack component="form" spacing={2} onSubmit={submit} noValidate>
        {m.isError && <Alert severity="error">{errorMessage(m.error)}</Alert>}
        <TextField label="Email" type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <TextField label="Password" type="password" autoComplete="current-password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        <Button type="submit" variant="contained" size="large" loading={m.isPending}>Log in</Button>
        <Typography variant="body2" sx={{ textAlign: 'center' }}>
          New here? <Link component={RouterLink} to="/register">Create an account</Link>
        </Typography>
      </Stack>
    </AuthLayout>
  )
}

export function RegisterPage() {
  const status = useAppSelector((s) => s.auth.status)
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const m = useAuthSubmit('/auth/register')
  if (status === 'authenticated') return <Navigate to="/" replace />
  const weak = form.password.length > 0 && (form.password.length < 8 || /^\d+$/.test(form.password) || /^[a-z]+$/i.test(form.password))
  const submit = (e: FormEvent) => { e.preventDefault(); m.mutate(form) }
  return (
    <AuthLayout title="Create your account" subtitle="Takes about 3 minutes, including your fitness profile.">
      <Stack component="form" spacing={2} onSubmit={submit} noValidate>
        {m.isError && <Alert severity="error">{errorMessage(m.error)}</Alert>}
        <TextField label="Name" autoComplete="name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <TextField label="Email" type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <TextField label="Password" type="password" autoComplete="new-password" required value={form.password}
          error={weak} helperText="At least 8 characters, mixing letters and numbers" onChange={(e) => setForm({ ...form, password: e.target.value })} />
        <Button type="submit" variant="contained" size="large" loading={m.isPending} disabled={!form.name || !form.email || weak}>Create account</Button>
        <Typography variant="body2" sx={{ textAlign: 'center' }}>
          Already have an account? <Link component={RouterLink} to="/login">Log in</Link>
        </Typography>
      </Stack>
    </AuthLayout>
  )
}
