import { useMemo } from 'react'

type PaginationProps = {
  count: number
  page: number
  pageSize: number
  loading?: boolean
  onPageChange: (page: number) => void
  onPageSizeChange?: (pageSize: number) => void
  label?: string
}

export function Pagination({ count, page, pageSize, loading = false, onPageChange, onPageSizeChange, label = 'records' }: PaginationProps) {
  const pageCount = Math.max(1, Math.ceil(Math.max(count, 0) / pageSize))
  const current = Math.min(Math.max(page, 1), pageCount)
  const start = count === 0 ? 0 : (current - 1) * pageSize + 1
  const end = Math.min(current * pageSize, count)
  const pages = useMemo(() => {
    if (pageCount <= 7) return Array.from({ length: pageCount }, (_, index) => index + 1)
    const values: Array<number | 'ellipsis'> = [1]
    const from = Math.max(2, current - 1)
    const to = Math.min(pageCount - 1, current + 1)
    if (from > 2) values.push('ellipsis')
    for (let value = from; value <= to; value += 1) values.push(value)
    if (to < pageCount - 1) values.push('ellipsis')
    values.push(pageCount)
    return values
  }, [current, pageCount])
  const move = (next: number) => { if (!loading && next >= 1 && next <= pageCount && next !== current) onPageChange(next) }
  return <nav className="pagination" aria-label={`${label} pagination`}>
    <div className="pagination-summary">Showing {start}–{end} of {count} {label} · Page {count === 0 ? 0 : current} of {count === 0 ? 0 : pageCount}</div>
    <div className="pagination-controls">
      <button className="pagination-button" type="button" onClick={() => move(1)} disabled={loading || count === 0 || current === 1} aria-label="First page">«</button>
      <button className="pagination-button" type="button" onClick={() => move(current - 1)} disabled={loading || count === 0 || current === 1} aria-label="Previous page">‹</button>
      {pages.map((item, index) => item === 'ellipsis' ? <span className="pagination-ellipsis" key={`ellipsis-${index}`}>…</span> : <button className={`pagination-button ${item === current ? 'pagination-button-active' : ''}`} type="button" key={item} onClick={() => move(item)} disabled={loading} aria-current={item === current ? 'page' : undefined}>{item}</button>)}
      <button className="pagination-button" type="button" onClick={() => move(current + 1)} disabled={loading || count === 0 || current === pageCount} aria-label="Next page">›</button>
      <button className="pagination-button" type="button" onClick={() => move(pageCount)} disabled={loading || count === 0 || current === pageCount} aria-label="Last page">»</button>
      {onPageSizeChange ? <label className="pagination-size">Rows <select className="input" value={pageSize} onChange={event => onPageSizeChange(Number(event.target.value))} disabled={loading}><option value={10}>10</option><option value={20}>20</option><option value={50}>50</option><option value={100}>100</option></select></label> : null}
    </div>
  </nav>
}
