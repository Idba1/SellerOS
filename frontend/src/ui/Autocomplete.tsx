import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from 'react'

export function Autocomplete<T>({ value, onChange, onSelect, loadSuggestions, getLabel, placeholder, ariaLabel, renderSuggestion, loadOnFocus = false }: {
  value: string
  onChange: (value: string) => void
  onSelect: (item: T) => void
  loadSuggestions: (query: string, signal: AbortSignal) => Promise<T[]>
  getLabel: (item: T) => string
  placeholder: string
  ariaLabel: string
  renderSuggestion?: (item: T) => ReactNode
  loadOnFocus?: boolean
}) {
  const [suggestions, setSuggestions] = useState<T[]>([])
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [active, setActive] = useState(0)
  const listId = useId()
  const request = useRef<AbortController | null>(null)
  const runSearch = useCallback((query: string) => {
    request.current?.abort()
    const controller = new AbortController(); request.current = controller; setLoading(true); setOpen(true)
    void loadSuggestions(query, controller.signal).then(items => {
      if (!controller.signal.aborted) { setSuggestions(items); setActive(0) }
    }).catch(() => undefined).finally(() => { if (!controller.signal.aborted) setLoading(false) })
  }, [loadSuggestions])
  useEffect(() => {
    const query = value.trim()
    request.current?.abort()
    if (!query) { if (!loadOnFocus) { setSuggestions([]); setOpen(false) }; setLoading(false); return }
    const timer = window.setTimeout(() => runSearch(query), 275)
    return () => { window.clearTimeout(timer); request.current?.abort() }
  }, [value, loadOnFocus, runSearch])
  function choose(item: T) { onSelect(item); onChange(getLabel(item)); setOpen(false) }
  return <div className="autocomplete"><input className="input" role="combobox" aria-label={ariaLabel} aria-autocomplete="list" aria-expanded={open} aria-controls={listId} value={value} placeholder={placeholder} onChange={event => { onChange(event.target.value); setOpen(true) }} onFocus={() => { if (loadOnFocus && !value.trim()) runSearch(''); else if (suggestions.length > 0) setOpen(true) }} onKeyDown={event => { if (!open || suggestions.length === 0) return; if (event.key === 'ArrowDown') { event.preventDefault(); setActive(index => Math.min(index + 1, suggestions.length - 1)) } else if (event.key === 'ArrowUp') { event.preventDefault(); setActive(index => Math.max(index - 1, 0)) } else if (event.key === 'Enter') { event.preventDefault(); choose(suggestions[active]) } else if (event.key === 'Escape') setOpen(false) }} />{open ? <div className="autocomplete-menu" role="listbox" id={listId}>{loading ? <div className="autocomplete-status">Searching…</div> : suggestions.length ? suggestions.map((item, index) => <button type="button" role="option" aria-selected={index === active} className="autocomplete-option" key={getLabel(item)} onMouseDown={event => event.preventDefault()} onClick={() => choose(item)}>{renderSuggestion ? renderSuggestion(item) : getLabel(item)}</button>) : <div className="autocomplete-status">No matching records</div>}</div> : null}</div>
}
