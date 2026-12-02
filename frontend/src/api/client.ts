import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { signedIn, signedOut, store } from '../store'
import type { TokenOut } from './types'

export const api = axios.create({ baseURL: '/api', withCredentials: true })

api.interceptors.request.use((config) => {
  const token = store.getState().auth.accessToken
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// One shared refresh promise so parallel 401s trigger a single /auth/refresh.
let refreshing: Promise<string | null> | null = null

export function refreshSession(): Promise<string | null> {
  refreshing ??= axios
    .post<TokenOut>('/api/auth/refresh', null, { withCredentials: true })
    .then((r) => {
      store.dispatch(signedIn({ accessToken: r.data.access_token, user: r.data.user }))
      return r.data.access_token
    })
    .catch(() => {
      store.dispatch(signedOut())
      return null
    })
    .finally(() => {
      refreshing = null
    })
  return refreshing
}

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined
    const isAuthCall = original?.url?.startsWith('/auth/')
    if (error.response?.status === 401 && original && !original._retried && !isAuthCall) {
      original._retried = true
      const token = await refreshSession()
      if (token) {
        original.headers.Authorization = `Bearer ${token}`
        return api(original)
      }
    }
    return Promise.reject(error)
  },
)

type ApiErrorBody = { error?: { code?: string; message?: string; details?: { field: string; message: string }[] } }

/** Human-readable message from any API error. */
export function errorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const body = err.response?.data as ApiErrorBody | undefined
    const e = body?.error
    if (e?.details?.length) return e.details.map((d) => (d.field ? `${d.field}: ${d.message}` : d.message)).join('; ')
    if (e?.message) return e.message
    if (!err.response) return 'Cannot reach the server. Check your connection.'
  }
  return 'Something went wrong. Please try again.'
}

export function errorCode(err: unknown): string | undefined {
  return axios.isAxiosError(err) ? (err.response?.data as ApiErrorBody | undefined)?.error?.code : undefined
}
