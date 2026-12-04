import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

export type ToastTone = 'success' | 'error' | 'warning' | 'info' | 'pending'

export type ToastAction = {
  label: string
  href?: string
  onClick?: () => void
}

export type ToastInput = {
  tone: ToastTone
  title: string
  description?: string
  action?: ToastAction
  /** Stable operation key used to collapse duplicate feedback. */
  dedupeKey?: string
}

type ToastRecord = ToastInput & { id: string }

type ToastApi = {
  show: (input: ToastInput) => string
  success: (title: string, description?: string, options?: Omit<ToastInput, 'tone' | 'title' | 'description'>) => string
  error: (title: string, description?: string, options?: Omit<ToastInput, 'tone' | 'title' | 'description'>) => string
  warning: (title: string, description?: string, options?: Omit<ToastInput, 'tone' | 'title' | 'description'>) => string
  info: (title: string, description?: string, options?: Omit<ToastInput, 'tone' | 'title' | 'description'>) => string
  pending: (title: string, description?: string, options?: Omit<ToastInput, 'tone' | 'title' | 'description'>) => string
  dismiss: (id: string) => void
  flash: (input: ToastInput) => void
}

const ToastContext = createContext<ToastApi | null>(null)
const FLASH_KEY = 'selleros.toast.flash'
const MAX_VISIBLE = 3

function makeId() {
  return `toast-${Date.now()}-${Math.random().toString(36).slice(2)}`
}

function readFlash(): ToastInput | null {
  try {
    const raw = sessionStorage.getItem(FLASH_KEY)
    if (!raw) return null
    sessionStorage.removeItem(FLASH_KEY)
    const value = JSON.parse(raw) as Partial<ToastInput>
    if (!value.title || !value.tone || !['success', 'error', 'warning', 'info', 'pending'].includes(value.tone)) return null
    return { tone: value.tone as ToastTone, title: value.title, description: value.description, action: value.action }
  } catch {
    return null
  }
}

function ToastItem({ toast, onDismiss }: { toast: ToastRecord; onDismiss: (id: string) => void }) {
  const [paused, setPaused] = useState(false)
  const duration = toast.tone === 'error' || toast.tone === 'warning' || toast.tone === 'pending' ? 0 : 5000

  useEffect(() => {
    if (!duration || paused) return
    const timer = window.setTimeout(() => onDismiss(toast.id), duration)
    return () => window.clearTimeout(timer)
  }, [duration, onDismiss, paused, toast.id])

  const role = toast.tone === 'error' || toast.tone === 'warning' ? 'alert' : 'status'
  const mark = toast.tone === 'success' ? '✓' : toast.tone === 'error' ? '!' : toast.tone === 'warning' ? '!' : toast.tone === 'pending' ? '…' : 'i'
  return <li className={`toast toast-${toast.tone}`} role={role} onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)} onFocus={() => setPaused(true)} onBlur={() => setPaused(false)}>
    <span className="toast-mark" aria-hidden="true">{mark}</span>
    <div className="toast-copy"><strong>{toast.title}</strong>{toast.description ? <span>{toast.description}</span> : null}{toast.action ? <>{toast.action.href ? <a className="toast-action" href={toast.action.href} onClick={() => onDismiss(toast.id)}>{toast.action.label}</a> : <button className="toast-action" type="button" onClick={() => { toast.action?.onClick?.(); onDismiss(toast.id) }}>{toast.action.label}</button>}</> : null}</div>
    <button className="toast-close" type="button" aria-label="Dismiss notification" onClick={() => onDismiss(toast.id)}>×</button>
  </li>
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastRecord[]>(() => {
    const flash = readFlash()
    return flash ? [{ ...flash, id: makeId() }] : []
  })
  const dismiss = useCallback((id: string) => setToasts(current => current.filter(toast => toast.id !== id)), [])
  const show = useCallback((input: ToastInput) => {
    const id = makeId()
    setToasts(current => {
      const key = input.dedupeKey ?? `${input.tone}:${input.title}:${input.description ?? ''}`
      if (current.some(toast => (toast.dedupeKey ?? `${toast.tone}:${toast.title}:${toast.description ?? ''}`) === key)) return current
      return [...current, { ...input, id }].slice(-MAX_VISIBLE)
    })
    return id
  }, [])
  const simple = useCallback((tone: ToastTone, title: string, description?: string, options?: Omit<ToastInput, 'tone' | 'title' | 'description'>) => show({ ...options, tone, title, description }), [show])
  const flash = useCallback((input: ToastInput) => {
    try { sessionStorage.setItem(FLASH_KEY, JSON.stringify({ tone: input.tone, title: input.title, description: input.description, action: input.action })) } catch { /* storage can be unavailable */ }
  }, [])
  const api = useMemo<ToastApi>(() => ({ show, success: (title, description, options) => simple('success', title, description, options), error: (title, description, options) => simple('error', title, description, options), warning: (title, description, options) => simple('warning', title, description, options), info: (title, description, options) => simple('info', title, description, options), pending: (title, description, options) => simple('pending', title, description, options), dismiss, flash }), [dismiss, flash, show, simple])
  return <ToastContext.Provider value={api}>{children}<div className="toast-viewport" aria-label="Operation feedback"><ul>{toasts.map(toast => <ToastItem key={toast.id} toast={toast} onDismiss={dismiss} />)}</ul></div></ToastContext.Provider>
}

export function useToast() {
  const value = useContext(ToastContext)
  if (!value) throw new Error('useToast must be used inside ToastProvider')
  return value
}
