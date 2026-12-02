import { Alert, Snackbar } from '@mui/material'
import { createContext, useCallback, useContext, useState, type ReactNode } from 'react'

type Toast = { message: string; severity: 'success' | 'error' | 'info' | 'warning'; key: number }
const ToastCtx = createContext<(message: string, severity?: Toast['severity']) => void>(() => {})

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<Toast | null>(null)
  const show = useCallback((message: string, severity: Toast['severity'] = 'success') => setToast({ message, severity, key: Date.now() }), [])
  return (
    <ToastCtx.Provider value={show}>
      {children}
      <Snackbar
        key={toast?.key}
        open={!!toast}
        autoHideDuration={4000}
        onClose={() => setToast(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      >
        <Alert variant="filled" severity={toast?.severity} onClose={() => setToast(null)} sx={{ width: '100%' }}>
          {toast?.message}
        </Alert>
      </Snackbar>
    </ToastCtx.Provider>
  )
}

export const useToast = () => useContext(ToastCtx)
