import dayjs from 'dayjs'
import { useEffect, useRef } from 'react'
import { api } from '../../api/client'
import type { Reminder } from '../../api/types'
import { useToast } from '../../components/Toast'

/**
 * While the app is open, check once a minute for reminders due at the user's LOCAL time and show a
 * browser notification (or an in-app toast if notifications aren't allowed). Closed-app push is planned.
 */
export function useReminderPoller() {
  const toast = useToast()
  const fired = useRef(new Set<string>())
  useEffect(() => {
    const tick = async () => {
      const now = dayjs()
      const time = now.format('HH:mm')
      const weekday = (now.day() + 6) % 7
      try {
        const { data } = await api.get<Reminder[]>('/reminders/due', { params: { weekday, time } })
        for (const r of data) {
          const key = `${r.id}-${now.format('YYYY-MM-DD HH:mm')}`
          if (fired.current.has(key)) continue
          fired.current.add(key)
          if ('Notification' in window && Notification.permission === 'granted') new Notification('FitForge', { body: r.label, tag: key })
          else toast(`Reminder: ${r.label}`, 'info')
        }
      } catch {
        /* offline or logged out — try again next minute */
      }
    }
    const start = setTimeout(() => { void tick(); id = window.setInterval(() => void tick(), 60_000) }, (60 - dayjs().second()) * 1000)
    let id: number | undefined
    return () => { clearTimeout(start); if (id) clearInterval(id) }
  }, [toast])
}
