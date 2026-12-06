import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { ApiClientError } from '../api/client'
import { getApiClient } from '../api/config'
import { getAuthSession } from '../auth/session'
import { decodeCustomerPage, type Customer } from '../customers/api'
import { Badge, Card } from '../ui/primitives'
import { Autocomplete } from '../ui/Autocomplete'

type Assignment = {
  customer_id?: string
  segment: string
  rule_version: string
  as_of: string
  store_timezone: string
  values: { recorded_purchase_count: number; last_recorded_purchase_at: string | null; recency_days: number | null; trailing_365_day_spend_bdt: string }
  explanation: string
}

const money = new Intl.NumberFormat('en-BD', { style: 'currency', currency: 'BDT', minimumFractionDigits: 2, maximumFractionDigits: 2 })

function decodeAssignment(value: unknown): Assignment {
  if (value === null || typeof value !== 'object' || !('segment' in value) || typeof value.segment !== 'string' || !('rule_version' in value) || typeof value.rule_version !== 'string' || !('as_of' in value) || typeof value.as_of !== 'string' || !('store_timezone' in value) || typeof value.store_timezone !== 'string' || !('values' in value) || value.values === null || typeof value.values !== 'object' || !('explanation' in value) || typeof value.explanation !== 'string') throw new Error('Invalid segmentation response.')
  return value as Assignment
}

function message(error: unknown) {
  if (error instanceof ApiClientError && error.isAuthError) return 'Your session is no longer authorized. Sign in again to continue.'
  if (error instanceof ApiClientError && error.status === 404) return 'This customer is not available in your authorized store.'
  if (error instanceof ApiClientError && error.kind === 'network') return 'SellerOS could not reach the service. Check your connection and try again.'
  if (error instanceof Error && error.message.includes('VITE_API_BASE_URL')) return 'Segmentation is unavailable until the frontend API URL is configured.'
  return 'SellerOS could not calculate this customer segment. Please try again.'
}

function currentStoreInput() {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(new Date())
  const values = Object.fromEntries(parts.map(part => [part.type, part.value]))
  return `${values.year}-${values.month}-${values.day}T${values.hour}:${values.minute}`
}
function storeInputToUtc(value: string) { return new Date(`${value}:00+06:00`).toISOString() }

export function Segments() {
  const signedIn = Boolean(getAuthSession())
  const [customers, setCustomers] = useState<Customer[]>([])
  const [customerPage, setCustomerPage] = useState(1)
  const [customerHasMore, setCustomerHasMore] = useState(false)
  const [customerId, setCustomerId] = useState('')
  const [customerSearch, setCustomerSearch] = useState('')
  const [asOf, setAsOf] = useState(currentStoreInput)
  const [assignment, setAssignment] = useState<Assignment | null>(null)
  const [loadingCustomers, setLoadingCustomers] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const calculationRequest = useRef<AbortController | null>(null)
  const calculationVersion = useRef(0)

  async function loadCustomerPage(nextPage: number, append = false, search = customerSearch, signal?: AbortSignal) {
    if (!signedIn) return
    setLoadingCustomers(true); setError(null)
    try {
      const page = await getApiClient().request('customers/', { query: { page: nextPage, page_size: 20, ...(search.trim() ? { search: search.trim() } : {}) }, signal, decode: decodeCustomerPage })
      const results = page?.results ?? []
      setCustomers(current => append ? [...current, ...results] : results)
      setCustomerPage(nextPage)
      setCustomerHasMore(Boolean(page?.next))
      if (!append) setCustomerId(current => current || results[0]?.id || '')
    } catch (requestError) { if (!(requestError instanceof ApiClientError && requestError.kind === 'aborted')) setError(message(requestError)) }
    finally { setLoadingCustomers(false) }
  }

  const searchRequest = useRef<AbortController | null>(null)
  useEffect(() => { if (!signedIn) return; const handle = window.setTimeout(() => { searchRequest.current?.abort(); const controller = new AbortController(); searchRequest.current = controller; void loadCustomerPage(1, false, customerSearch, controller.signal) }, 300); return () => { window.clearTimeout(handle); searchRequest.current?.abort() } }, [signedIn, customerSearch])

  async function calculate() {
    if (!customerId || !asOf) return
    const version = ++calculationVersion.current; calculationRequest.current?.abort(); const controller = new AbortController(); calculationRequest.current = controller
    setLoading(true); setError(null); setAssignment(null)
    try {
      const response = await getApiClient().request(`customers/${customerId}/segment/`, { query: { as_of: storeInputToUtc(asOf) }, signal: controller.signal, decode: decodeAssignment })
      if (version === calculationVersion.current) setAssignment(response ?? null)
    } catch (requestError) { if (!(requestError instanceof ApiClientError && requestError.kind === 'aborted')) setError(message(requestError)) } finally { if (version === calculationVersion.current) setLoading(false) }
  }
  const loadCustomerSuggestions = useCallback(async (query: string, signal: AbortSignal) => { const page = await getApiClient().request('customers/', { query: { page: 1, page_size: 12, search: query }, signal, decode: decodeCustomerPage }); return page?.results ?? [] }, [])

  return <>
    <div className="segments-hero"><div><p className="eyebrow">CUSTOMER INTELLIGENCE</p><h1>Customer segmentation</h1><p className="page-description">Review a transparent purchase-behaviour group for one authorized customer at a time.</p></div><Badge tone="accent">Rule-based</Badge></div>
    {!signedIn ? <State title="Sign in to review segments" description="Customer segmentation is available only to an authenticated SellerOS account." /> : <>
      <Card className="segments-policy"><div><p className="eyebrow">EVIDENCE-BOUND ASSIGNMENT</p><h2>Use recorded delivered-order facts</h2><p>The service returns one versioned rule outcome for the chosen customer and time. It does not predict future customer value or make automated decisions.</p></div><a className="text-link" href="/customers">Review customer records <span aria-hidden="true">→</span></a></Card>
      <form className="card segments-controls" onSubmit={(event: FormEvent<HTMLFormElement>) => { event.preventDefault(); void calculate() }}>
        <label>Search customers<Autocomplete value={customerSearch} onChange={value => { setCustomerSearch(value); setCustomerId(''); setAssignment(null) }} onSelect={customer => { setCustomerId(customer.id); setCustomers(current => current.some(item => item.id === customer.id) ? current : [customer, ...current]); setAssignment(null) }} loadSuggestions={loadCustomerSuggestions} getLabel={customer => `${customer.display_name}${customer.email ? ` · ${customer.email}` : ''}`} ariaLabel="Search authorized customers" placeholder="Name or email" /></label>
        <label>Customer<select className="input" value={customerId} onChange={event => { setCustomerId(event.target.value); setAssignment(null) }} disabled={loadingCustomers || customers.length === 0} required><option value="">{loadingCustomers ? 'Searching customers…' : 'Choose a customer'}</option>{customers.map(customer => <option key={customer.id} value={customer.id}>{customer.display_name}{customer.email ? ` · ${customer.email}` : ''}</option>)}</select></label>{customerHasMore ? <div className="segments-pagination"><button className="table-action" type="button" onClick={() => void loadCustomerPage(customerPage + 1, true)} disabled={loadingCustomers}>{loadingCustomers ? 'Loading more…' : 'Load more authorized customers'}</button></div> : null}
        <label>Analysis date/time (Asia/Dhaka)<input className="input" type="datetime-local" value={asOf} onChange={event => { setAsOf(event.target.value); setAssignment(null) }} required /><small className="field-help">Converted to UTC for the authorized API request.</small></label>
        <button className="button" disabled={!customerId || !asOf || loading || loadingCustomers}>{loading ? 'Calculating…' : 'Calculate segment'}</button>
      </form>
      {error ? <State title="Unable to load segmentation" description={error} action={<button className="button" onClick={() => void calculate()}>Retry</button>} /> : null}
      {!error && !loading && !loadingCustomers && customers.length === 0 ? <State title="No customer records yet" description="Add an authorized customer record before calculating a behaviour segment." action={<a className="button" href="/customers">Open customers</a>} /> : null}
      {loading ? <State title="Calculating segment" description="Checking eligible recorded-order facts for this customer." /> : null}
      {!loading && !error && !assignment && customers.length > 0 ? <State title="Choose a customer and time" description="The result will include the segment, source values, and an explanation of the rule used." /> : null}
      {assignment ? <AssignmentView assignment={assignment} customer={customers.find(customer => customer.id === customerId) ?? null} /> : null}
    </>}
  </>
}

function AssignmentView({ assignment, customer }: { assignment: Assignment; customer: Customer | null }) {
  const values = assignment.values
  const lastPurchase = values.last_recorded_purchase_at ? new Intl.DateTimeFormat('en-BD', { dateStyle: 'medium', timeZone: assignment.store_timezone }).format(new Date(values.last_recorded_purchase_at)) : 'No eligible purchase'
  return <section className="segments-result" aria-live="polite"><Card className="segments-result-head"><div><p className="eyebrow">CURRENT ASSIGNMENT</p>{customer ? <div className="segments-customer-identity"><span className="segments-customer-avatar">{customer.display_name.trim().charAt(0).toUpperCase()}</span><div><h3>{customer.display_name}</h3><p>{customer.email || customer.phone || 'Authorized customer record'}</p></div></div> : null}<h2>{label(assignment.segment)}</h2><p>{assignment.explanation}</p><p className="segments-customer-safe">Evidence for the selected authorized customer{customer ? <> · <a className="text-link" href={`/customers/${customer.id}`}>View customer details <span aria-hidden="true">→</span></a></> : ''}</p></div><Badge tone="accent">{assignment.rule_version}</Badge></Card><div className="segments-values"><Metric label="Recorded purchases" value={String(values.recorded_purchase_count)} /><Metric label="Last eligible purchase" value={lastPurchase} /><Metric label="Recency" value={values.recency_days === null ? 'Unavailable' : `${values.recency_days} days`} /><Metric label="Trailing 365-day spend" value={money.format(Number(values.trailing_365_day_spend_bdt))} /></div><Card className="segments-evidence"><p className="eyebrow">CALCULATION CONTEXT</p><p>The assignment is calculated as of <strong>{new Intl.DateTimeFormat('en-BD', { dateStyle: 'medium', timeStyle: 'short', timeZone: assignment.store_timezone }).format(new Date(assignment.as_of))} {assignment.store_timezone}</strong>. The server converted the Asia/Dhaka input to UTC for evaluation.</p><p>Only eligible purchase history in the authorized store is considered. The source values above are returned by the server with this assignment.</p></Card></section>
}

function label(value: string) { return value.split('_').map(part => part.charAt(0) + part.slice(1).toLowerCase()).join(' ') }
function Metric({ label, value }: { label: string; value: string }) { return <Card className="segments-metric"><p>{label}</p><strong>{value}</strong></Card> }
function State({ title, description, action }: { title: string; description: string; action?: ReactNode }) { return <Card className="products-state"><span className="products-state-mark" aria-hidden="true">□</span><h2>{title}</h2><p>{description}</p>{action ? <div>{action}</div> : null}</Card> }
