import { useState, type FormEvent, type ReactNode } from 'react'
import { ApiClientError } from '../api/client'
import { getApiClient } from '../api/config'
import { getAuthSession } from '../auth/session'
import { Badge, Card } from '../ui/primitives'
import { decodeProfitSummary, type ProfitSummary } from './contract'

type Summary = ProfitSummary
const money = new Intl.NumberFormat('en-BD', { style: 'currency', currency: 'BDT', minimumFractionDigits: 2, maximumFractionDigits: 2 })

function failure(error: unknown) {
  if (error instanceof ApiClientError && error.isAuthError) return 'Your session is no longer authorized. Sign in again to continue.'
  if (error instanceof ApiClientError && error.kind === 'network') return 'SellerOS could not reach the service. Check your connection and try again.'
  if (error instanceof Error && error.message.includes('VITE_API_BASE_URL')) return 'Profit data is unavailable until the frontend API URL is configured.'
  if (error instanceof ApiClientError && error.kind === 'protocol') return 'The profit service returned an incomplete or incompatible response. Retry after the service restarts.'
  return 'SellerOS could not load this profit period. Please try again.'
}

export function Profit() {
  const signedIn = Boolean(getAuthSession()), [start, setStart] = useState(''), [end, setEnd] = useState(''), [data, setData] = useState<Summary | null>(null), [error, setError] = useState<string | null>(null), [loading, setLoading] = useState(false), invalid = Boolean(start && end && start > end)
  async function load() {
    if (!signedIn || !start || !end || invalid) return
    setLoading(true); setError(null); setData(null)
    try { setData(await getApiClient().request('profit/summary/', { query: { start_date: start, end_date: end }, decode: decodeProfitSummary }) ?? null) }
    catch (requestError) { setError(failure(requestError)) }
    finally { setLoading(false) }
  }
  return <><div className="profit-hero"><div><p className="eyebrow">PROFIT INTELLIGENCE</p><h1>Estimated profit</h1><p className="page-description">Review a deterministic operational estimate with its recorded-cost basis.</p></div><Badge tone="accent">Live calculation</Badge></div>{!signedIn ? <State title="Sign in to view profit" description="Profit estimates are available only to an authenticated SellerOS account." /> : <><form className="card profit-controls" onSubmit={(event: FormEvent<HTMLFormElement>) => { event.preventDefault(); void load() }}><label>Start date<input className="input" type="date" value={start} onChange={event => setStart(event.target.value)} required /></label><label>End date<input className="input" type="date" value={end} onChange={event => setEnd(event.target.value)} aria-invalid={invalid || undefined} required /></label><button className="button" disabled={!start || !end || invalid || loading}>{loading ? 'Calculating…' : 'Calculate profit'}</button></form>{invalid ? <p className="date-error" role="alert">Start date must be on or before End date.</p> : null}{loading ? <State title="Calculating estimated profit" description="Retrieving authorized period records." /> : null}{error ? <State title="Unable to load profit" description={error} action={<button className="button" onClick={() => void load()}>Retry</button>} /> : null}{!loading && !error && !data ? <State title="Select a profit period" description="Choose inclusive store-local dates to retrieve the documented estimate." /> : null}{data ? <Data data={data} /> : null}</>}</>
}

function Data({ data }: { data: Summary }) {
  const totals = data.totals
  const value = (amount: string | null) => amount === null ? 'Unavailable' : money.format(Number(amount))
  const rows: Array<[string, string | null]> = [['Net revenue', totals.net_revenue], ['Product cost', totals.product_cost], ['Seller delivery cost', totals.seller_delivery_cost], ['Recorded operating cost', totals.recorded_operating_cost], ['Estimated operational profit', totals.estimated_operational_profit]]
  return <><div className="profit-period"><span>{data.period.start_date}</span><span>to</span><Badge>{data.period.store_timezone}</Badge></div><section className="profit-metrics">{[['Gross revenue before reversals', value(totals.gross_revenue_before_reversals)], ['Net revenue before reversals', value(totals.net_revenue_before_reversals)], ['Net revenue after reversals', value(totals.net_revenue)], ['Delivered orders', String(data.activity.delivered_order_count)], ['Delivered units', String(data.activity.delivered_units)], ['Estimated operational profit', value(totals.estimated_operational_profit)], ['Estimated margin', totals.estimated_profit_margin_percent === null ? 'Unavailable' : `${totals.estimated_profit_margin_percent}%`]].map(([label, shown]) => <Card className="profit-metric" key={label}><p>{label}</p><strong>{shown}</strong></Card>)}</section>{!data.completeness.profit_available ? <div className="profit-warning" role="status"><strong>Profit is incomplete for {data.completeness.affected_order_count} delivered order(s).</strong><span>{data.completeness.missing_product_cost_order_count ? `${data.completeness.missing_product_cost_order_count} order(s) contain ${data.completeness.missing_product_cost_item_count} missing product-cost snapshot(s). ` : ''}{data.completeness.missing_delivery_cost_order_count ? `${data.completeness.missing_delivery_cost_order_count} delivery cost record(s) are missing. ` : ''}No zero or current catalogue costs were substituted.</span>{data.completeness.affected_order_ids.length ? <details><summary>Review affected orders ({data.completeness.affected_order_count})</summary><ul>{data.completeness.affected_order_ids.map(id => <li key={id}><a className="text-link" href={`/orders/${encodeURIComponent(id)}`}>Order {id.slice(0, 8)}</a><details><summary>Technical identifier</summary><code>{id}</code></details></li>)}</ul></details> : null}<a className="text-link" href="/expenses">Review recorded costs and financial evidence →</a>{data.completeness.warnings.map(warning => <span key={warning}>{warning}</span>)}</div> : null}<Card className="profit-basis"><p className="eyebrow">RECORDED COST BREAKDOWN</p><div className="table-wrap" tabIndex={0}><table><caption className="sr-only">Estimated profit component values for the selected period</caption><thead><tr><th scope="col">Component</th><th scope="col">Value</th><th scope="col">Basis</th></tr></thead><tbody>{rows.map(([label, amount]) => <tr key={label}><th scope="row">{label}</th><td>{value(amount)}</td><td>{amount === null ? 'Required component unavailable' : 'Server-calculated'}</td></tr>)}</tbody></table></div><p><strong>Formula:</strong> {data.calculation_basis.formula}</p><p>{data.included_records.order_events.length} order-event contributions and {data.included_records.expenses.length} expense records are included. Excludes: {data.calculation_basis.excluded_components.join(', ')}.</p><p className="profit-boundary">Gross/net-before-reversal values describe delivered records before later reversal events; this remains an estimated operational contribution, not a tax, accounting, payout, or cash-flow statement.</p></Card></>
}

function State({ title, description, action }: { title: string; description: string; action?: ReactNode }) { return <Card className="products-state"><span className="products-state-mark" aria-hidden="true">□</span><h2>{title}</h2><p>{description}</p>{action ? <div>{action}</div> : null}</Card> }
