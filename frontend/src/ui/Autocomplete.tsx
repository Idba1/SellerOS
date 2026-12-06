import { useCallback, useEffect, useId, useRef, useState, type FocusEvent, type ReactNode } from 'react'

type AutocompleteProps<T> = {
  value: string
  onChange: (value: string) => void
  onSelect: (item: T) => void
  loadSuggestions: (query: string, signal: AbortSignal) => Promise<T[]>
  getLabel: (item: T) => string
  getKey?: (item: T) => string
  placeholder: string
  ariaLabel: string
  renderSuggestion?: (item: T) => ReactNode
  loadOnFocus?: boolean
  noResultsMessage?: string | ((query: string) => ReactNode)
  onError?: (error: unknown) => void
}

export function Autocomplete<T>({ value, onChange, onSelect, loadSuggestions, getLabel, getKey = getLabel, placeholder, ariaLabel, renderSuggestion, loadOnFocus = false, noResultsMessage = 'No matching records', onError }: AutocompleteProps<T>) {
  const [suggestions, setSuggestions] = useState<T[]>([])
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [active, setActive] = useState(0)
  const listId = useId()
  const rootRef = useRef<HTMLDivElement>(null)
  const request = useRef<AbortController | null>(null)
  const timer = useRef<number | null>(null)
  const requestVersion = useRef(0)
  const suppressNextSearch = useRef(false)

  const cancelPending = useCallback(() => {
    if (timer.current !== null) window.clearTimeout(timer.current)
    timer.current = null
    request.current?.abort()
    request.current = null
  }, [])

  const dismiss = useCallback(() => {
    cancelPending()
    requestVersion.current += 1
    setOpen(false)
    setLoading(false)
    setActive(0)
  }, [cancelPending])

  const runSearch = useCallback((query: string) => {
    cancelPending()
    const controller = new AbortController()
    const version = ++requestVersion.current
    request.current = controller
    setLoading(true)
    setOpen(true)
    void loadSuggestions(query, controller.signal).then(items => {
      if (!controller.signal.aborted && version === requestVersion.current) {
        setSuggestions(items)
        setActive(0)
      }
    }).catch(error => {
      if (!controller.signal.aborted && version === requestVersion.current) {
        setSuggestions([])
        onError?.(error)
      }
    }).finally(() => {
      if (!controller.signal.aborted && version === requestVersion.current) setLoading(false)
    })
  }, [cancelPending, loadSuggestions, onError])

  useEffect(() => {
    if (suppressNextSearch.current) {
      suppressNextSearch.current = false
      cancelPending()
      setSuggestions([])
      setLoading(false)
      return
    }
    if (timer.current !== null) window.clearTimeout(timer.current)
    request.current?.abort()
    request.current = null
    const query = value.trim()
    if (!query) {
      if (!loadOnFocus) { setSuggestions([]); setOpen(false) }
      setLoading(false)
      return
    }
    timer.current = window.setTimeout(() => runSearch(query), 275)
    return () => { if (timer.current !== null) window.clearTimeout(timer.current); request.current?.abort() }
  }, [cancelPending, loadOnFocus, runSearch, value])

  useEffect(() => {
    function handleOutsidePointer(event: PointerEvent) {
      if (!rootRef.current?.contains(event.target as Node)) dismiss()
    }
    document.addEventListener('pointerdown', handleOutsidePointer)
    return () => document.removeEventListener('pointerdown', handleOutsidePointer)
  }, [dismiss])

  function choose(item: T) {
    suppressNextSearch.current = true
    dismiss()
    setSuggestions([])
    onSelect(item)
  }

  function blur(event: FocusEvent<HTMLInputElement>) {
    const next = event.relatedTarget as Node | null
    if (!next || !rootRef.current?.contains(next)) dismiss()
  }

  const emptyState = typeof noResultsMessage === 'function' ? noResultsMessage(value.trim()) : noResultsMessage
  return <div className="autocomplete" ref={rootRef} onSubmitCapture={dismiss}>
    <input className="input" role="combobox" aria-label={ariaLabel} aria-autocomplete="list" aria-expanded={open} aria-controls={listId} aria-activedescendant={open && suggestions[active] ? `${listId}-option-${active}` : undefined} value={value} placeholder={placeholder} onChange={event => { suppressNextSearch.current = false; onChange(event.target.value); setActive(0); setOpen(true) }} onFocus={() => { if (loadOnFocus && !value.trim()) runSearch(''); else if (suggestions.length > 0) setOpen(true) }} onBlur={blur} onKeyDown={event => { if (event.key === 'Escape') { event.preventDefault(); dismiss(); return } if (!open || suggestions.length === 0) return; if (event.key === 'ArrowDown') { event.preventDefault(); setActive(index => Math.min(index + 1, suggestions.length - 1)) } else if (event.key === 'ArrowUp') { event.preventDefault(); setActive(index => Math.max(index - 1, 0)) } else if (event.key === 'Enter') { event.preventDefault(); choose(suggestions[active]) } }} />
    {open ? <div className="autocomplete-menu" role="listbox" id={listId}>{loading ? <div className="autocomplete-status">Searching…</div> : suggestions.length ? suggestions.map((item, index) => <button type="button" role="option" id={`${listId}-option-${index}`} aria-selected={index === active} className="autocomplete-option" key={getKey(item)} onMouseDown={event => event.preventDefault()} onClick={() => choose(item)}>{renderSuggestion ? renderSuggestion(item) : getLabel(item)}</button>) : <div className="autocomplete-status">{emptyState}</div>}</div> : null}
  </div>
}
