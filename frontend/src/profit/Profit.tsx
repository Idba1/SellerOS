import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import { ApiClientError } from '../api/client'
import { getApiClient } from '../api/config'
import { getAuthSession } from '../auth/session'
import { Badge, Card } from '../ui/primitives'
import { decodeProfitSummary, type ProfitSummary } from './contract'

type Summary = ProfitSummary
type DateRange = { start: string; end: string }
type Preset = 'today' | '7d' | '30d' | '90d' | '12m' | 'custom'
type TrendRow = { date: string; label: string; revenue: number; productCost: number | null; deliveryCost: number | null; operatingCost: number; profit: number | null }

const money = new Intl.NumberFormat('en-BD', { style: 'currency', currency: 'BDT', minimumFractionDigits: 2, maximumFractionDigits: 2 })
const dateFormatter = new Intl.DateTimeFormat('en-BD', { dateStyle: 'medium', timeZone: 'Asia/Dhaka' })
const dayMs = 24 * 60 * 60 * 1000

function localToday() { return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(new Date()) }
function shiftDate(value: string, days: number) { const date = new Date(`${value}T00:00:00+06:00`); return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(new Date(date.getTime() + days * dayMs)) }
function rangeFor(preset: Exclude<Preset, 'custom'>, end = localToday()): DateRange { const days = preset === 'today' ? 0 : preset === '7d' ? 6 : preset === '30d' ? 29 : preset === '90d' ? 89 : 364; return { start: shiftDate(end, -days), end } }
function formatDate(value: string) { return dateFormatter.format(new Date(`${value}T00:00:00+06:00`)) }

function failure(error: unknown) {
  if (error instanceof ApiClientError && error.isAuthError) return 'Your session is no longer authorized. Sign in again to continue.'
  if (error instanceof ApiClientError && error.kind === 'network') return 'SellerOS could not reach the service. Check your connection and try again.'
  if (error instanceof Error && error.message.includes('VITE_API_BASE_URL')) return 'Profit data is unavailable until the frontend API URL is configured.'
  if (error instanceof ApiClientError && error.kind === 'protocol') return 'The profit service returned an incomplete or incompatible response. Retry after the service restarts.'
  return 'SellerOS could not load this profit period. Please try again.'
}

export function Profit() {
  const signedIn = Boolean(getAuthSession())
  const initialRange = useMemo(() => rangeFor('12m'), [])
  const [start, setStart] = useState(initialRange.start)
  const [end, setEnd] = useState(initialRange.end)
  const [preset, setPreset] = useState<Preset>('12m')
  const [data, setData] = useState<Summary | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const invalid = Boolean(start && end && start > end)

  async function load(range: DateRange = { start, end }) {
    if (!signedIn || !range.start || !range.end || range.start > range.end) return
    setLoading(true); setError(null)
    try { setData(await getApiClient().request('profit/summary/', { query: { start_date: range.start, end_date: range.end }, decode: decodeProfitSummary }) ?? null) }
    catch (requestError) { setError(failure(requestError)) }
    finally { setLoading(false) }
  }

  useEffect(() => { if (signedIn) void load(initialRange) }, [signedIn])

  function applyPreset(next: Exclude<Preset, 'custom'>) { const nextRange = rangeFor(next); setPreset(next); setStart(nextRange.start); setEnd(nextRange.end); void load(nextRange) }
  function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setPreset('custom'); void load() }

  return <>
    <div className="profit-hero"><div><p className="eyebrow">PROFIT INTELLIGENCE</p><h1>Estimated profit</h1><p className="page-description">A transparent, seller-friendly view of revenue, recorded costs and operational contribution.</p></div><Badge tone="accent">Live calculation</Badge></div>
    {!signedIn ? <State title="Sign in to view profit" description="Profit estimates are available only to an authenticated SellerOS account." /> : <>
      <Card className="profit-controls">
        <div className="profit-presets" aria-label="Profit period presets">{([['today', 'Today'], ['7d', 'Last 7 days'], ['30d', 'Last 30 days'], ['90d', 'Last 90 days'], ['12m', 'Last 12 months']] as const).map(([key, label]) => <button className="profit-preset" type="button" key={key} aria-pressed={preset === key} onClick={() => applyPreset(key)}>{label}</button>)}<span className="profit-custom-label">Custom range</span></div>
        <form className="profit-custom-form" onSubmit={submit}><label>Start date<input className="input" type="date" value={start} onChange={event => { setStart(event.target.value); setPreset('custom') }} required /></label><label>End date<input className="input" type="date" value={end} onChange={event => { setEnd(event.target.value); setPreset('custom') }} aria-invalid={invalid || undefined} required /></label><button className="button" disabled={!start || !end || invalid || loading}>{loading ? 'Calculating…' : 'Calculate profit'}</button></form>
      </Card>
      {invalid ? <p className="date-error" role="alert">Start date must be on or before End date.</p> : null}
      {loading ? <State title="Calculating estimated profit" description="Retrieving authorized period records." /> : null}
      {error ? <State title="Unable to load profit" description={error} action={<button className="button" onClick={() => void load()}>Retry</button>} /> : null}
      {!loading && !error && !data ? <State title="Select a profit period" description="Choose inclusive store-local dates to retrieve the documented estimate." /> : null}
      {data ? <Data data={data} /> : null}
    </>}
  </>
}

function Data({ data }: { data: Summary }) {
  const totals = data.totals
  const value = (amount: string | null) => amount === null ? 'Unavailable' : money.format(Number(amount))
  const trend = useMemo(() => buildTrendRows(data), [data])
  const completeness = data.completeness
  const available = completeness.profit_available
  const kpis: Array<[string, string | null, string]> = [['Net revenue', totals.net_revenue, 'revenue'], ['Product costs', totals.product_cost, 'cost'], ['Delivery costs', totals.seller_delivery_cost, 'cost'], ['Operating expenses', totals.recorded_operating_cost, 'cost'], ['Estimated operational profit', totals.estimated_operational_profit, 'profit'], ['Estimated profit margin', totals.estimated_profit_margin_percent === null ? null : `${totals.estimated_profit_margin_percent}%`, 'margin']]
  return <>
    <div className="profit-period"><strong>{formatDate(data.period.start_date)} – {formatDate(data.period.end_date)}</strong><span>Inclusive store-local dates</span><Badge>{data.period.store_timezone}</Badge></div>
    <section className="profit-kpi-grid" aria-label="Financial overview">{kpis.map(([label, amount, tone]) => <Card className={`profit-kpi profit-kpi-${tone}`} key={label}><span>{label}</span><strong>{amount === null ? 'Unavailable' : tone === 'margin' ? amount : value(amount)}</strong><small>{tone === 'profit' && !available ? 'Requires complete recorded costs' : 'Server-calculated'}</small></Card>)}</section>
    <div className="profit-supporting" aria-label="Supporting metrics"><span><b>{value(totals.gross_revenue_before_reversals)}</b>Gross revenue before reversals</span><span><b>{value(totals.discounts_before_reversals)}</b>Discounts before reversals</span><span><b>{data.activity.delivered_order_count}</b>Delivered orders</span><span><b>{data.activity.delivered_units}</b>Delivered units</span></div>
    {!available ? <MissingCostReview completeness={completeness} /> : null}
    <section className="profit-visual-grid"><Card className="profit-visual-card profit-trend-card"><div className="section-heading"><div><p className="eyebrow">PERIOD TREND</p><h2>Revenue, costs and profit</h2><p>Daily for shorter ranges; monthly rollups for longer periods.</p></div><Badge tone="accent">{trend.length} points</Badge></div><TrendChart rows={trend} /></Card><Card className="profit-visual-card"><div className="section-heading"><div><p className="eyebrow">COST MIX</p><h2>Recorded cost breakdown</h2><p>Unknown components remain unavailable, never zero.</p></div></div><CostBreakdown totals={totals} value={value} /></Card></section>
    <Card className="profit-waterfall-card"><div className="section-heading"><div><p className="eyebrow">PROFIT BRIDGE</p><h2>How the estimate is formed</h2><p>Each step is taken directly from the selected period response.</p></div><Badge tone={available ? 'accent' : 'warning'}>{available ? 'Complete' : 'Unavailable'}</Badge></div><ProfitWaterfall totals={totals} value={value} available={available} /></Card>
    {!available ? <AffectedOrders data={data} /> : null}
    <Card className="profit-basis"><div className="section-heading"><div><p className="eyebrow">METHOD & DISCLOSURES</p><h2>Read the calculation boundary</h2><p>Expand the details when you need the technical basis behind the seller view.</p></div></div><details className="profit-diagnostics"><summary>Show methodology and raw identifiers</summary><p><strong>Formula:</strong> {data.calculation_basis.formula}</p><p>{data.included_records.order_events.length} order-event contributions and {data.included_records.expenses.length} expense records are included.</p><p><strong>Revenue:</strong> {data.calculation_basis.revenue}</p><p><strong>Costs:</strong> {data.calculation_basis.product_cost} {data.calculation_basis.delivery_cost}</p><p><strong>Returns and refunds:</strong> {data.calculation_basis.return_refund}</p><p><strong>Excluded:</strong> {data.calculation_basis.excluded_components.join(', ')}.</p><p className="profit-boundary">This is an estimated operational contribution, not a tax, accounting, payout or cash-flow statement.</p><details><summary>Raw event identifiers</summary><ul className="profit-id-list">{data.included_records.order_events.map(event => <li key={event.event_id}><code>{event.event_id}</code> · {event.contribution_type} · {event.occurred_at}</li>)}</ul></details></details></Card>
  </>
}

function MissingCostReview({ completeness }: { completeness: Summary['completeness'] }) { return <section className="profit-warning" id="profit-cost-review" role="status"><div><p className="eyebrow">REVIEW NEEDED</p><h2>Estimated profit is unavailable for this period</h2><p>SellerOS found {completeness.affected_order_count} affected delivered order(s), including {completeness.missing_product_cost_item_count} missing product-cost snapshot(s) and {completeness.missing_delivery_cost_order_count} missing delivery-cost record(s). Unknown costs are not treated as zero.</p></div><div className="profit-warning-facts">{completeness.affected_products.map(product => <span key={product.product_id}><b>{product.name}</b>{product.sku ? ` · ${product.sku}` : ''} · {product.missing_item_count} item(s)</span>)}</div><a className="text-link" href="#profit-affected-orders">Review affected orders ↓</a><details><summary>Technical diagnostics</summary><p>{completeness.warnings.join(' ')}</p><ul className="profit-id-list">{completeness.affected_order_ids.map(id => <li key={id}><code>{id}</code></li>)}</ul></details></section> }

function AffectedOrders({ data }: { data: Summary }) {
  const [query, setQuery] = useState(''); const [page, setPage] = useState(1); const pageSize = 8
  const rows = data.completeness.affected_orders.filter(row => `${row.reference} ${row.order_id}`.toLowerCase().includes(query.trim().toLowerCase()))
  const pages = Math.max(1, Math.ceil(rows.length / pageSize)); const currentPage = Math.min(page, pages); const shown = rows.slice((currentPage - 1) * pageSize, currentPage * pageSize)
  return <Card className="profit-affected" id="profit-affected-orders"><div className="section-heading"><div><p className="eyebrow">AFFECTED ORDERS</p><h2>Review cost evidence</h2><p>Read-only links to the order details that need evidence review.</p></div><Badge>{rows.length} shown</Badge></div><div className="profit-affected-controls"><label>Search order reference<input className="input" value={query} onChange={event => { setQuery(event.target.value); setPage(1) }} placeholder="RUP-SYN-ORD-…" /></label><span>Page {currentPage} of {pages}</span></div><div className="table-wrap" tabIndex={0}><table><caption className="sr-only">Affected orders missing cost evidence</caption><thead><tr><th>Order</th><th>Date</th><th>Missing evidence</th><th>Review</th></tr></thead><tbody>{shown.map(row => <tr key={row.order_id}><th scope="row">{row.reference || `Order ${row.order_id.slice(0, 8)}`}</th><td>{row.occurred_at ? new Date(row.occurred_at).toLocaleDateString('en-GB', { timeZone: 'Asia/Dhaka' }) : 'Unknown'}</td><td>{row.missing_product_cost_item_count ? `${row.missing_product_cost_item_count} product-cost item(s)` : ''}{row.missing_product_cost_item_count && row.missing_delivery_cost ? ' + ' : ''}{row.missing_delivery_cost ? 'delivery cost' : ''}</td><td><a className="text-link" href={`/orders/${encodeURIComponent(row.order_id)}`}>Open details →</a></td></tr>)}</tbody></table></div>{!shown.length ? <p className="profit-empty-note">No affected orders match this search.</p> : null}<div className="profit-pagination"><button className="button button-secondary" type="button" disabled={currentPage <= 1} onClick={() => setPage(value => Math.max(1, value - 1))}>Previous</button><button className="button button-secondary" type="button" disabled={currentPage >= pages} onClick={() => setPage(value => Math.min(pages, value + 1))}>Next</button></div></Card>
}

function TrendChart({ rows }: { rows: TrendRow[] }) {
  const max = Math.max(...rows.flatMap(row => [row.revenue, row.operatingCost, row.productCost ?? 0, row.deliveryCost ?? 0, row.profit === null ? 0 : Math.abs(row.profit)]), 1)
  return <div className="profit-trend" aria-label="Revenue, recorded costs and estimated profit chart"><div className="profit-chart-legend"><span><i className="profit-legend-revenue" />Revenue</span><span><i className="profit-legend-cost" />Recorded costs</span><span><i className="profit-legend-profit" />Estimated profit</span></div><div className="profit-trend-bars">{rows.map(row => { const costs = row.productCost === null || row.deliveryCost === null ? null : row.productCost + row.deliveryCost + row.operatingCost; return <div className="profit-trend-group" key={row.date} title={`${row.label}: revenue ${money.format(row.revenue)}; costs ${costs === null ? 'unavailable' : money.format(costs)}; profit ${row.profit === null ? 'unavailable' : money.format(row.profit)}`}><i className="profit-bar-revenue" style={{ height: `${Math.max(3, row.revenue / max * 100)}%` }} /><i className="profit-bar-cost" style={{ height: costs === null ? '0%' : `${Math.max(3, costs / max * 100)}%` }} />{row.profit !== null ? <i className={`profit-bar-profit${row.profit < 0 ? ' is-negative' : ''}`} style={{ height: `${Math.max(3, Math.abs(row.profit) / max * 100)}%` }} /> : <i className="profit-bar-profit is-unknown" aria-label="Profit unavailable" />}<small>{row.label}</small></div> })}</div><p className="profit-chart-note">Unknown product or delivery costs are shown as unavailable rather than plotted as zero.</p></div>
}

function CostBreakdown({ totals, value }: { totals: Summary['totals']; value: (amount: string | null) => string }) {
  const parts = [['Product costs', totals.product_cost, '#2d9887'], ['Delivery costs', totals.seller_delivery_cost, '#5c88c7'], ['Operating expenses', totals.recorded_operating_cost, '#d59c4c']] as Array<[string, string | null, string]>
  const complete = parts.every(([, amount]) => amount !== null); const total = complete ? parts.reduce((sum, [, amount]) => sum + Number(amount), 0) : 0
  const gradient = complete && total > 0 ? `conic-gradient(${parts.map(([, amount, color], index) => { const start = parts.slice(0, index).reduce((sum, [, item]) => sum + Number(item), 0) / total * 100; const end = start + Number(amount) / total * 100; return `${color} ${start}% ${end}%` }).join(', ')})` : undefined
  return <div className="profit-cost-breakdown">{gradient ? <div className="profit-donut" style={{ background: gradient }}><strong>{money.format(total)}</strong><span>Total costs</span></div> : <div className="profit-donut profit-donut-unavailable"><strong>Unavailable</strong><span>Incomplete evidence</span></div>}<ul className="profit-cost-legend">{parts.map(([label, amount, color]) => <li key={label}><i style={{ background: color }} /><span>{label}</span><b>{value(amount)}</b></li>)}</ul></div>
}

function ProfitWaterfall({ totals, value, available }: { totals: Summary['totals']; value: (amount: string | null) => string; available: boolean }) {
  const rows: Array<[string, string | null, string]> = [['Net revenue', totals.net_revenue, 'profit-waterfall-positive'], ['Product costs', totals.product_cost, 'profit-waterfall-negative'], ['Delivery costs', totals.seller_delivery_cost, 'profit-waterfall-negative'], ['Operating expenses', totals.recorded_operating_cost, 'profit-waterfall-negative'], ['Estimated profit', totals.estimated_operational_profit, 'profit-waterfall-result']]
  const max = Math.max(...rows.map(([, amount]) => amount === null ? 0 : Math.abs(Number(amount))), 1)
  return <div className={`profit-waterfall${available ? '' : ' is-unavailable'}`}>{rows.map(([label, amount, className]) => <div className="profit-waterfall-row" key={label}><span>{label}</span><div><i className={className} style={{ width: amount === null ? '0%' : `${Math.max(2, Math.abs(Number(amount)) / max * 100)}%` }} />{amount === null ? <small>Unavailable</small> : <b>{value(amount)}</b>}</div></div>)}</div>
}

function buildTrendRows(data: Summary): TrendRow[] {
  const byDate = new Map<string, { revenue: number; productCost: number | null; deliveryCost: number | null; operatingCost: number; profit: number | null; unknownProduct: boolean; unknownDelivery: boolean; unknownProfit: boolean }>()
  const ensure = (date: string) => { const existing = byDate.get(date); if (existing) return existing; const row = { revenue: 0, productCost: 0, deliveryCost: 0, operatingCost: 0, profit: 0, unknownProduct: false, unknownDelivery: false, unknownProfit: false }; byDate.set(date, row); return row }
  data.included_records.order_events.forEach(event => { const row = ensure(event.occurred_at.slice(0, 10)); row.revenue += Number(event.net_revenue_contribution ?? 0); if (event.product_cost_contribution === null) row.unknownProduct = true; else row.productCost = (row.productCost ?? 0) + Number(event.product_cost_contribution); if (event.seller_delivery_cost_contribution === null) row.unknownDelivery = true; else row.deliveryCost = (row.deliveryCost ?? 0) + Number(event.seller_delivery_cost_contribution); if (event.estimated_contribution_before_operating_expenses === null) row.unknownProfit = true; else row.profit = (row.profit ?? 0) + Number(event.estimated_contribution_before_operating_expenses) })
  data.included_records.expenses.forEach(expense => { ensure(expense.incurred_on).operatingCost += Number(expense.amount) })
  const daily = [...byDate.entries()].sort(([left], [right]) => left.localeCompare(right)).map(([date, row]) => ({ date, label: date.slice(5), revenue: row.revenue, productCost: row.unknownProduct ? null : row.productCost, deliveryCost: row.unknownDelivery ? null : row.deliveryCost, operatingCost: row.operatingCost, profit: row.unknownProduct || row.unknownDelivery || row.unknownProfit ? null : (row.profit ?? 0) - row.operatingCost }))
  if (daily.length <= 45) return daily
  const monthly = new Map<string, TrendRow>()
  daily.forEach(row => { const key = row.date.slice(0, 7); const existing = monthly.get(key); if (!existing) { monthly.set(key, { date: key, label: new Intl.DateTimeFormat('en', { month: 'short' }).format(new Date(`${key}-01T00:00:00+06:00`)), revenue: row.revenue, productCost: row.productCost, deliveryCost: row.deliveryCost, operatingCost: row.operatingCost, profit: row.profit }); return } existing.revenue += row.revenue; existing.operatingCost += row.operatingCost; existing.productCost = existing.productCost === null || row.productCost === null ? null : existing.productCost + row.productCost; existing.deliveryCost = existing.deliveryCost === null || row.deliveryCost === null ? null : existing.deliveryCost + row.deliveryCost; existing.profit = existing.profit === null || row.profit === null ? null : existing.profit + row.profit })
  return [...monthly.values()]
}

function State({ title, description, action }: { title: string; description: string; action?: ReactNode }) { return <Card className="products-state"><span className="products-state-mark" aria-hidden="true">□</span><h2>{title}</h2><p>{description}</p>{action ? <div>{action}</div> : null}</Card> }
