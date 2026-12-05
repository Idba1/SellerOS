import { useEffect, useState, type FormEvent, type ReactNode } from 'react'

import { ApiClientError } from '../api/client'
import { getApiClient } from '../api/config'
import { getAuthSession } from '../auth/session'
import { Badge, Card } from '../ui/primitives'
import { decodeAdvisorSummary, type AdvisorSummary } from './api'

function dateDaysAgo(days: number) {
  const date = new Date()
  date.setDate(date.getDate() - days)
  return date.toISOString().slice(0, 10)
}

function errorMessage(error: unknown) {
  if (error instanceof ApiClientError && error.isAuthError) return 'Your session is no longer authorized. Sign in again to continue.'
  if (error instanceof ApiClientError && error.status === 404) return 'Finish store setup or select a product from your authorized store.'
  if (error instanceof ApiClientError && error.kind === 'network') return 'SellerOS could not reach the service. Check your connection and try again.'
  if (error instanceof Error && error.message.includes('VITE_API_BASE_URL')) return 'Advisor data is unavailable until the frontend API URL is configured.'
  return 'SellerOS could not load advisor evidence for this period. Please try again.'
}

export function Advisor() {
  const signedIn = Boolean(getAuthSession())
  const [startDate, setStartDate] = useState(() => dateDaysAgo(29))
  const [endDate, setEndDate] = useState(() => dateDaysAgo(1))
  const [summary, setSummary] = useState<AdvisorSummary | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const invalid = Boolean(startDate && endDate && startDate > endDate)
  useEffect(() => { if (signedIn) void load() }, [signedIn])

  async function load() {
    if (!signedIn || !startDate || !endDate || invalid) return
    setLoading(true)
    setError(null)
    setSummary(null)
    try {
      const response = await getApiClient().request('advisor/summary/', {
        query: { start_date: startDate, end_date: endDate },
        decode: decodeAdvisorSummary,
      })
      setSummary(response ?? null)
    } catch (requestError) {
      setError(errorMessage(requestError))
    } finally {
      setLoading(false)
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void load()
  }

  return <>
    <div className="advisor-hero">
      <div>
        <p className="eyebrow">BUSINESS ADVISOR</p>
        <h1>Evidence-backed advisor</h1>
        <p className="page-description">Read concise, seller-reviewable descriptions generated only from verified store metrics.</p>
      </div>
      <Badge tone="accent">Evidence-backed</Badge>
    </div>
    {!signedIn ? <State title="Sign in to view advisor evidence" description="Advisor summaries are available only to an authenticated SellerOS account." action={<a className="button" href="/login">Go to sign in</a>} /> : <>
      <Card className="advisor-policy">
        <p className="eyebrow">GROUNDING BOUNDARY</p>
        <h2>Deterministic, source-linked summaries</h2>
        <p>This screen does not call an LLM. It turns current authorized sales, profit, stock and data-quality evidence into seller-reviewable prompts. No automatic action or outreach is performed.</p>
      </Card>
      <form className="card advisor-controls" onSubmit={submit} noValidate>
        <label>Start date<input className="input" type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} required /></label>
        <label>End date<input className="input" type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} aria-invalid={invalid || undefined} required /></label>
        <button className="button" type="submit" disabled={loading || !startDate || !endDate || invalid}>{loading ? 'Loading…' : 'Load summary'}</button>
      </form>
      {invalid ? <p className="date-error" role="alert">Start date must be on or before end date.</p> : null}
      {loading ? <State title="Loading advisor evidence" description="Retrieving authorized deterministic store metrics." loading /> : null}
      {error ? <State title="Advisor evidence unavailable" description={error} action={<button className="button" onClick={() => void load()}>Retry</button>} /> : null}
      {!loading && !error && !summary ? <State title="Choose a reporting period" description="Select inclusive store-local dates to view evidence-backed metric descriptions." /> : null}
      {summary ? <AdvisorResult summary={summary} /> : null}
    </>}
  </>
}

function AdvisorResult({ summary }: { summary: AdvisorSummary }) {
  const unavailable = summary.state === 'unavailable'
  return <>
    <Card className={`advisor-result${unavailable ? ' advisor-result-unavailable' : ''}`}>
      <div className="section-heading"><div><p className="eyebrow">{unavailable ? 'UNAVAILABLE' : 'GROUNDED SUMMARY'}</p><h2>{unavailable ? 'Required evidence is unavailable' : 'Reviewed metric description'}</h2></div><Badge>{summary.provider_state === 'disabled' ? 'No provider call' : summary.provider_state}</Badge></div>
      <p className="advisor-period">{summary.period.start_date} to {summary.period.end_date}{summary.period.store_timezone ? ` · ${summary.period.store_timezone}` : ''} · Method: {summary.method}</p>
      {summary.explanation ? <p className="advisor-explanation">{summary.explanation}</p> : <p>No numeric advisor claim is shown because required deterministic evidence is unavailable.</p>}
      <NoticeList title="Warnings" values={summary.warnings} />
      <NoticeList title="Limitations" values={summary.limitations} />
    </Card>
    {summary.recommendations?.length ? <section className="advisor-recommendations" aria-label="Seller-reviewable recommendations"><div className="section-heading"><div><p className="eyebrow">ACTIONABLE REVIEW</p><h2>Recommendations from verified evidence</h2><p>Prioritized prompts are grounded in returned metrics, not predictions.</p></div><Badge tone="accent">No automatic actions</Badge></div><div className="advisor-recommendation-grid">{summary.recommendations.map(item => <Card className="advisor-recommendation" key={`${item.category}-${item.title}`}><div className="advisor-recommendation-top"><Badge>{item.category}</Badge><span className={`advisor-priority advisor-priority-${item.priority}`}>{item.priority}</span></div><h3>{item.title}</h3><p><strong>Finding:</strong> {item.finding}</p><p><strong>Suggested review:</strong> {item.suggested_action}</p><dl className="advisor-recommendation-metrics">{Object.entries(item.metrics).map(([key, value]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{String(value)}</dd></div>)}</dl><p className="advisor-recommendation-meta">Source: {item.evidence_source}. {item.limitation}</p><a className="text-link" href={item.href}>Review details <span aria-hidden="true">→</span></a></Card>)}</div></section> : null}
    {summary.evidence.length > 0 ? <Card className="advisor-evidence">
      <p className="eyebrow">TRACEABLE EVIDENCE</p>
      <h2>Sources used</h2>
      <ul>{summary.evidence.map((item) => <li key={`${item.source_endpoint}-${item.scope}`}><strong>{item.source_endpoint}</strong><span>{item.metric_fields.join(', ')}</span><span>{item.scope}{item.timezone ? ` · ${item.timezone}` : ''}</span></li>)}</ul>
      <nav className="advisor-review-links" aria-label="Review evidence"><a className="text-link" href="/analytics">Review sales analytics <span aria-hidden="true">→</span></a><a className="text-link" href="/profit">Review profit basis <span aria-hidden="true">→</span></a><a className="text-link" href="/inventory">Review stock <span aria-hidden="true">→</span></a></nav>
    </Card> : null}
  </>
}

function NoticeList({ title, values }: { title: string; values: string[] }) {
  if (values.length === 0) return null
  return <section className="advisor-notices" aria-label={title}><h3>{title}</h3><ul>{values.map((value) => <li key={value}>{value}</li>)}</ul></section>
}

function State({ title, description, action, loading = false }: { title: string; description: string; action?: ReactNode; loading?: boolean }) {
  return <Card className="products-state" aria-busy={loading || undefined}><span className={loading ? 'status-spinner' : 'products-state-mark'} aria-hidden="true">{loading ? '' : '□'}</span><h2>{title}</h2><p>{description}</p>{action ? <div>{action}</div> : null}</Card>
}
