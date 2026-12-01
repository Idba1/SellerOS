import { useState, type FormEvent } from 'react'
import { ApiClientError } from '../api/client'
import { getApiClient } from '../api/config'
import { getAuthSession } from '../auth/session'
import { Badge, Card } from '../ui/primitives'
import { decodeForecast, type ForecastResponse } from './api'

function completedLocalDate() {
  const date = new Date(); date.setDate(date.getDate() - 1)
  return date.toISOString().slice(0, 10)
}
function message(error: unknown) {
  if (error instanceof ApiClientError && error.isAuthError) return 'Your session is no longer authorized. Sign in again to continue.'
  if (error instanceof ApiClientError && error.status === 404) return 'This product is not available in your authorized store.'
  if (error instanceof ApiClientError && error.status === 400) return 'Use a valid product ID and a completed YYYY-MM-DD date.'
  if (error instanceof Error && error.message.includes('VITE_API_BASE_URL')) return 'Forecast data is unavailable until the frontend API URL is configured.'
  return 'SellerOS could not load this forecast. Please try again.'
}

export function Forecast() {
  const signedIn = Boolean(getAuthSession())
  const [productId, setProductId] = useState('')
  const [asOf, setAsOf] = useState(completedLocalDate)
  const [data, setData] = useState<ForecastResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setLoading(true); setError(null); setData(null)
    try { setData(await getApiClient().request(`forecasts/products/${productId.trim()}/`, { query: { as_of: asOf }, decode: decodeForecast }) ?? null) }
    catch (requestError) { setError(message(requestError)) } finally { setLoading(false) }
  }
  return <>
    <div className="forecast-hero"><div><p className="eyebrow">DEMAND PLANNING</p><h1>Demand forecasting</h1><p className="page-description">Review a safety-gated, seven-day demand estimate for one authorized product.</p></div><Badge tone="accent">Safety-gated</Badge></div>
    {!signedIn ? <Card className="forecast-unavailable"><Badge>Sign in required</Badge><h2>Forecasts are store-scoped</h2><p>Sign in to request a forecast for a product in your authorized SellerOS store.</p><a className="button" href="/login">Go to sign in</a></Card> : <>
      <Card className="forecast-request"><form onSubmit={submit}><label>Product ID<input className="input" value={productId} onChange={event => setProductId(event.target.value)} placeholder="Product UUID" required /></label><label>Completed history through<input className="input" type="date" value={asOf} onChange={event => setAsOf(event.target.value)} required /></label><button className="button" disabled={loading}>{loading ? 'Checking…' : 'Check forecast'}</button></form><p>Only a completed store-local day is accepted. SellerOS never treats missing historical days as zero demand.</p></Card>
      {error ? <Card className="forecast-unavailable" role="alert"><h2>Forecast unavailable</h2><p>{error}</p></Card> : null}
      {loading ? <Card className="forecast-unavailable" aria-busy="true"><h2>Checking forecast eligibility</h2><p>Verifying store scope, history coverage, and the approved seven-day contract.</p></Card> : null}
      {data ? <ForecastResult data={data} /> : null}
    </>}
  </>
}

function ForecastResult({ data }: { data: ForecastResponse }) {
  if (data.result_state !== 'available') return <Card className="forecast-unavailable"><Badge>Unavailable</Badge><h2>A numerical forecast is not available</h2><p>This is an honest unavailable state, not a zero-demand estimate. Complete historical coverage has not been established for this request.</p><dl className="forecast-facts"><div><dt>Coverage</dt><dd>{data.observed_history.coverage_state}</dd></div><div><dt>Observed days</dt><dd>{data.observed_history.observed_day_count}</dd></div><div><dt>Reasons</dt><dd>{data.eligibility.reasons.join(', ') || data.warnings.join(', ')}</dd></div></dl><p className="product-detail-footnote">Synthetic-trained research models are not used for seller data. Prediction intervals are unavailable because they are not calibrated.</p></Card>
  return <Card className="forecast-available"><div className="section-heading"><div><p className="eyebrow">DETERMINISTIC BASELINE</p><h2>Seven-day estimate</h2><p>Based on approved, server-validated history through {data.as_of}.</p></div><Badge tone="accent">{data.source?.method}</Badge></div><div className="table-wrap" tabIndex={0}><table><caption className="sr-only">Seven-day demand estimate</caption><thead><tr><th>Horizon</th><th>Target date</th><th>Estimated units</th></tr></thead><tbody>{data.estimates.map(row => <tr key={row.horizon_day}><th scope="row">Day {row.horizon_day}</th><td>{row.target_date}</td><td>{row.predicted_units.toFixed(2)}</td></tr>)}</tbody></table></div><p className="product-detail-footnote">Source: approved deterministic baseline. This is not an ML artifact, purchase recommendation, or automated inventory action.</p></Card>
}
