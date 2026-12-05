import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { ApiClientError } from '../api/client'
import { getApiClient } from '../api/config'
import { getAuthSession } from '../auth/session'
import { decodeProductPage } from '../products/api'
import { decodeDashboard, TrendChart, type DashboardData } from '../dashboard/Dashboard'
import { Badge, Card } from '../ui/primitives'

type Sales = {
  period: { start: string; end_exclusive: string; store_timezone: string }
  result_state: string
  totals: { delivered_order_count: number; delivered_units: number; delivered_gross_sales: string; delivered_net_sales_before_reversals: string; data_completeness_status: string; return_adjustment_status: string }
  products: Array<{ product_id: string; delivered_units: number; delivered_gross_sales: string }>
}

const money = new Intl.NumberFormat('en-BD', { style: 'currency', currency: 'BDT', minimumFractionDigits: 2, maximumFractionDigits: 2 })
function localBoundary(date: string) {
  const parts = new Intl.DateTimeFormat('en-US', { timeZone: 'Asia/Dhaka', timeZoneName: 'longOffset' }).formatToParts(new Date(`${date}T00:00:00Z`))
  const offset = parts.find(part => part.type === 'timeZoneName')?.value.replace('GMT', '') || '+06:00'
  return `${date}T00:00:00${offset}`
}
function reportDate(offsetDays: number) { const today = new Date(new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(new Date()) + 'T00:00:00Z'); today.setUTCDate(today.getUTCDate() - offsetDays); return today.toISOString().slice(0, 10) }
function shiftDate(value: string, days: number) { const date = new Date(`${value}T00:00:00Z`); date.setUTCDate(date.getUTCDate() + days); return date.toISOString().slice(0, 10) }

function decode(value: unknown): Sales {
  if (value === null || typeof value !== 'object' || !('period' in value) || !('totals' in value) || !('products' in value) || !Array.isArray(value.products)) throw new Error('Invalid analytics response.')
  return value as Sales
}

function failure(error: unknown) {
  if (error instanceof ApiClientError && error.isAuthError) return 'Your session is no longer authorized. Sign in again to continue.'
  if (error instanceof ApiClientError && error.kind === 'network') return 'SellerOS could not reach the service. Check your connection and try again.'
  if (error instanceof Error && error.message.includes('VITE_API_BASE_URL')) return 'Analytics data is unavailable until the frontend API URL is configured.'
  return 'SellerOS could not load this analytics period. Please try again.'
}

export function Analytics() {
  const signedIn = Boolean(getAuthSession())
  const [start, setStart] = useState(() => reportDate(60))
  // The API end boundary is exclusive, so today keeps the default period to
  // the latest 60 completed store-local calendar days.
  const [end, setEnd] = useState(() => reportDate(0))
  const [data, setData] = useState<Sales | null>(null)
  const [productNames, setProductNames] = useState<ReadonlyMap<string, string>>(new Map())
  const [trend, setTrend] = useState<DashboardData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const requestVersion = useRef(0)
  const activeRequest = useRef<AbortController | null>(null)
  const invalid = Boolean(start && end && start >= end)

  async function load() {
    if (!signedIn || !start || !end || invalid) return
    const version = ++requestVersion.current
    activeRequest.current?.abort()
    const controller = new AbortController()
    activeRequest.current = controller
    setLoading(true); setError(null); setData(null)
    try {
      const client = getApiClient()
      const sales = await client.request('analytics/sales-summary/', { query: { period_start: localBoundary(start), period_end: localBoundary(end) }, signal: controller.signal, decode })
      if (version !== requestVersion.current) return
      setData(sales ?? null)
      setTrend(null)
      if (sales) {
        try {
          const dashboard = await client.request('analytics/dashboard/', { query: { start_date: start, end_date: shiftDate(end, -1) }, signal: controller.signal, decode: decodeDashboard })
          if (version !== requestVersion.current) return
          setTrend(dashboard ?? null)
        } catch (trendError) { if (version !== requestVersion.current || (trendError instanceof ApiClientError && trendError.kind === 'aborted')) return }
        try {
          const catalogue = await client.request('products/', { query: { page: 1, page_size: 100, ordering: 'name' }, signal: controller.signal, decode: decodeProductPage })
          if (version !== requestVersion.current) return
          setProductNames(new Map((catalogue?.results ?? []).map(product => [product.id, product.name])))
        } catch (catalogueError) { if (version !== requestVersion.current || (catalogueError instanceof ApiClientError && catalogueError.kind === 'aborted')) return; setProductNames(new Map()) }
      }
    } catch (requestError) { if (version !== requestVersion.current || (requestError instanceof ApiClientError && requestError.kind === 'aborted')) return; setError(failure(requestError)) } finally { if (version === requestVersion.current) setLoading(false) }
  }

  useEffect(() => { if (signedIn) void load() }, [signedIn]) // eslint-disable-line react-hooks/exhaustive-deps

  return <>
    <div className="analytics-hero"><div><p className="eyebrow">BUSINESS ANALYTICS</p><h1>Analytics</h1><p className="page-description">Review deterministic delivered-sales facts for an explicit store-local period.</p></div><Badge tone="accent">Live analytics</Badge></div>
    {!signedIn ? <State title="Sign in to view analytics" description="Analytics facts are available only to an authenticated SellerOS account." /> : <>
      <form className="card analytics-live-controls" onSubmit={(event: FormEvent<HTMLFormElement>) => { event.preventDefault(); void load() }}><label>Period start (store local)<input className="input" type="date" value={start} onChange={event => setStart(event.target.value)} required /></label><label>Period end (exclusive, store local)<input className="input" type="date" value={end} onChange={event => setEnd(event.target.value)} aria-invalid={invalid || undefined} required /></label><button className="button" disabled={!start || !end || invalid || loading}>{loading ? 'Loading…' : 'Refresh analytics'}</button></form>
      {invalid ? <p className="date-error" role="alert">Period end must be after period start.</p> : null}
      {loading ? <State title="Loading analytics" description="Retrieving authorized deterministic sales records." loading /> : null}
      {error ? <State title="Unable to load analytics" description={error} action={<button className="button" onClick={() => void load()}>Retry</button>} /> : null}
      {!loading && !error && !data ? <State title="Select an analytics period" description="Choose explicit store-local dates; the end date is exclusive and must be after the start." /> : null}
      {data ? <Data data={data} productNames={productNames} trend={trend} /> : null}
    </>}
  </>
}

function Data({ data, productNames, trend }: { data: Sales; productNames: ReadonlyMap<string, string>; trend: DashboardData | null }) {
  const totals = data.totals
  const maxGross = Math.max(...data.products.map(row => Number(row.delivered_gross_sales)), 0)
  const rankedProducts = [...data.products].sort((left, right) => Number(right.delivered_gross_sales) - Number(left.delivered_gross_sales))
  return <>
    <div className="analytics-period"><span>{data.period.start}</span><span>to (exclusive)</span><span>{data.period.end_exclusive}</span><Badge>{data.period.store_timezone}</Badge></div>
    <nav className="analytics-report-nav" aria-label="Analytics reports"><a href="#revenue-trend">Revenue trend</a><a href="#product-ranking">Product ranking</a><a href="#product-facts">Detailed product facts</a></nav>
    {data.result_state !== 'data_present' ? <State title="No eligible delivery events" description="The selected period has no eligible delivery records. This does not prove the history is complete." /> : <>
      <section className="analytics-live-metrics">{[['Delivered gross sales', money.format(Number(totals.delivered_gross_sales)), 'Original delivery evidence'], ['Delivered net sales', money.format(Number(totals.delivered_net_sales_before_reversals)), 'Before reversal adjustments'], ['Delivered orders', String(totals.delivered_order_count), 'Eligible delivery events'], ['Delivered units', String(totals.delivered_units), 'From item snapshots']].map(([label, value, note]) => <Card className="analytics-live-metric" key={label}><p>{label}</p><strong>{value}</strong><span>{note}</span></Card>)}</section>
      {trend?.visuals.daily_trend?.length ? <section id="revenue-trend" className="analytics-trend"><TrendChart rows={trend.visuals.daily_trend} comparisonRows={[]} /></section> : null}
      <Card id="product-ranking" className="analytics-ranking"><div className="section-heading"><div><p className="eyebrow">PRODUCT RANKING</p><h2>Top delivered products</h2><p>Gross-sales ranking from the selected delivery period; not a recommendation.</p></div><Badge>{rankedProducts.length} products</Badge></div><div className="analytics-ranking-bars">{rankedProducts.slice(0, 8).map(row => { const name = productNames.get(row.product_id) ?? `Product ${row.product_id.slice(0, 8)}…`; const width = maxGross > 0 ? `${Number(row.delivered_gross_sales) / maxGross * 100}%` : '0%'; return <a className="analytics-ranking-row" href={`/products/${row.product_id}`} key={row.product_id}><span>{name}</span><i><b style={{ width }} /></i><strong>{money.format(Number(row.delivered_gross_sales))}</strong></a> })}</div></Card>
      <Card id="product-facts" className="analytics-products"><div className="section-heading"><div><p className="eyebrow">PRODUCT PERFORMANCE</p><h2>Delivered product facts</h2><p>Actual rows only; this is not a profitability ranking or recommendation.</p></div><Badge>{totals.data_completeness_status}</Badge></div><div className="table-wrap" tabIndex={0}><table><caption className="sr-only">Delivered product facts for the selected period</caption><thead><tr><th scope="col">Product</th><th scope="col">Units</th><th scope="col">Delivered gross sales</th></tr></thead><tbody>{data.products.map(row => { const name = productNames.get(row.product_id); return <tr key={row.product_id}><th scope="row">{name ?? <><span>Product {row.product_id.slice(0, 8)}…</span><small>Catalogue name unavailable</small></>}</th><td>{row.delivered_units}</td><td>{money.format(Number(row.delivered_gross_sales))}</td></tr> })}</tbody></table></div><p className="dashboard-disclosure">Product names are matched from one bounded authorized catalogue page. Trend and ranking data use the same selected period and store-local semantics.</p></Card>
    </>}
    <Card className="analytics-boundary"><p className="eyebrow">CALCULATION BOUNDARY</p><p>Return adjustment status: {totals.return_adjustment_status}. Daily trends, profit/margin, forecasts, AI recommendations, and customer segments are not included in this endpoint.</p></Card>
  </>
}

function State({ title, description, action, loading = false }: { title: string; description: string; action?: ReactNode; loading?: boolean }) { return <Card className="products-state" aria-busy={loading || undefined}>{loading ? <span className="dashboard-spinner" aria-hidden="true" /> : <span className="products-state-mark" aria-hidden="true">□</span>}<h2>{title}</h2><p>{description}</p>{action ? <div>{action}</div> : null}</Card> }
