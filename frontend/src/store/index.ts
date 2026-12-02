import { configureStore, createSlice, type PayloadAction } from '@reduxjs/toolkit'
import { useDispatch, useSelector } from 'react-redux'
import type { User } from '../api/types'

// Redux holds client/session state only. Server data lives in React Query's cache.

type AuthState = { status: 'unknown' | 'authenticated' | 'anonymous'; accessToken: string | null; user: User | null }

const authSlice = createSlice({
  name: 'auth',
  initialState: { status: 'unknown', accessToken: null, user: null } as AuthState,
  reducers: {
    signedIn(state, action: PayloadAction<{ accessToken: string; user: User }>) {
      state.status = 'authenticated'
      state.accessToken = action.payload.accessToken // kept in memory only, never localStorage
      state.user = action.payload.user
    },
    userUpdated(state, action: PayloadAction<Partial<User>>) {
      if (state.user) state.user = { ...state.user, ...action.payload }
    },
    signedOut(state) {
      state.status = 'anonymous'
      state.accessToken = null
      state.user = null
    },
  },
})

const storedMode = (() => {
  try {
    return localStorage.getItem('ff_theme') as 'light' | 'dark' | null
  } catch {
    return null
  }
})()

const uiSlice = createSlice({
  name: 'ui',
  initialState: { themeMode: storedMode ?? 'light', mobileNavOpen: false },
  reducers: {
    toggleTheme(state) {
      state.themeMode = state.themeMode === 'light' ? 'dark' : 'light'
      try {
        localStorage.setItem('ff_theme', state.themeMode)
      } catch {
        /* storage unavailable — preference just isn't remembered */
      }
    },
    setMobileNav(state, action: PayloadAction<boolean>) {
      state.mobileNavOpen = action.payload
    },
  },
})

export const { signedIn, signedOut, userUpdated } = authSlice.actions
export const { toggleTheme, setMobileNav } = uiSlice.actions

export const store = configureStore({ reducer: { auth: authSlice.reducer, ui: uiSlice.reducer } })
export type RootState = ReturnType<typeof store.getState>
export type AppDispatch = typeof store.dispatch
export const useAppDispatch = useDispatch.withTypes<AppDispatch>()
export const useAppSelector = useSelector.withTypes<RootState>()
