import { useCallback, useRef, useState, type FormEvent, type ReactNode } from 'react'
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
  if (value === null || typeof value !== 'object' || (('customer_id' in value) && value.customer_id !== undefined && typeof value.customer_id !== 'string') || !('segment' in value) || typeof value.segment !== 'string' || !('rule_version' in value) || typeof value.rule_version !== 'string' || !('as_of' in value) || typeof value.as_of !== 'string' || !('store_timezone' in value) || typeof value.store_timezone !== 'string' || !('values' in value) || value.values === null || typeof value.values !== 'object' || !('explanation' in value) || typeof value.explanation !== 'string') throw new Error('Invalid segmentation response.')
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
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null)
  const [customerSearch, setCustomerSearch] = useState('')
  const [customerPopulationKnown, setCustomerPopulationKnown] = useState(false)
  const [customerPopulationHasRecords, setCustomerPopulationHasRecords] = useState(false)
  const [asOf, setAsOf] = useState(currentStoreInput)
  const [assignment, setAssignment] = useState<Assignment | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const calculationRequest = useRef<AbortController | null>(null)
  const calculationVersion = useRef(0)
  const handleSuggestionError = useCallback((requestError: unknown) => setError(message(requestError)), [])

  const invalidateCalculation = useCallback(() => {
    calculationVersion.current += 1
    calculationRequest.current?.abort()
    calculationRequest.current = null
    setLoading(false)
    setAssignment(null)
    setError(null)
  }, [])

  async function calculate() {
    if (!selectedCustomer || !asOf) return
    const version = ++calculationVersion.current; calculationRequest.current?.abort(); const controller = new AbortController(); calculationRequest.current = controller
    setLoading(true); setError(null); setAssignment(null)
    try {
      const response = await getApiClient().request(`customers/${selectedCustomer.id}/segment/`, { query: { as_of: storeInputToUtc(asOf) }, signal: controller.signal, decode: decodeAssignment })
      if (version === calculationVersion.current) {
        if (response?.customer_id && response.customer_id !== selectedCustomer.id) throw new Error('The segmentation response did not match the selected customer.')
        setAssignment(response ?? null)
      }
    } catch (requestError) { if (!(requestError instanceof ApiClientError && requestError.kind === 'aborted')) setError(message(requestError)) } finally { if (version === calculationVersion.current) setLoading(false) }
  }

  const loadCustomerSuggestions = useCallback(async (query: string, signal: AbortSignal) => {
    const page = await getApiClient().request('customers/', { query: { page: 1, page_size: 12, ...(query.trim() ? { search: query.trim() } : {}) }, signal, decode: decodeCustomerPage })
    if (!query.trim()) { setCustomerPopulationKnown(true); setCustomerPopulationHasRecords((page?.count ?? 0) > 0) }
    return page?.results ?? []
  }, [])
  function selectCustomer(customer: Customer) { setSelectedCustomer(customer); setCustomerSearch(customer.display_name); invalidateCalculation() }
  function changeCustomerSearch(value: string) { setCustomerSearch(value); if (selectedCustomer && value !== selectedCustomer.display_name) setSelectedCustomer(null); invalidateCalculation() }

  return <>
    <div className="segments-hero"><div><p className="eyebrow">CUSTOMER INTELLIGENCE</p><h1>Customer segmentation</h1><p className="page-description">Review a transparent purchase-behaviour group for one authorized customer at a time.</p></div><Badge tone="accent">Rule-based</Badge></div>
    {!signedIn ? <State title="Sign in to review segments" description="Customer segmentation is available only to an authenticated SellerOS account." /> : <>
      <Card className="segments-policy"><div><p className="eyebrow">EVIDENCE-BOUND ASSIGNMENT</p><h2>Use recorded delivered-order facts</h2><p>The service returns one versioned rule outcome for the chosen customer and time. It does not predict future customer value or make automated decisions.</p></div><a className="text-link" href="/customers">Review customer records <span aria-hidden="true">→</span></a></Card>
      <form className="card segments-controls" onSubmit={(event: FormEvent<HTMLFormElement>) => { event.preventDefault(); void calculate() }}>
        <div className="segments-customer-field"><label>Search authorized customers<Autocomplete value={customerSearch} onChange={changeCustomerSearch} onSelect={selectCustomer} onError={handleSuggestionError} loadSuggestions={loadCustomerSuggestions} getLabel={customer => customer.display_name} getKey={customer => customer.id} renderSuggestion={customer => <span><strong>{customer.display_name}</strong><small>{customer.email || customer.phone || `Customer ${customer.id.slice(0, 8)}`}</small></span>} loadOnFocus noResultsMessage={() => customerPopulationKnown && !customerPopulationHasRecords ? 'No authorized customer records yet' : 'No customers match this search'} ariaLabel="Search authorized customers" placeholder="Name or email" /></label>{selectedCustomer ? <button className="table-action segments-clear-customer" type="button" onClick={() => { setSelectedCustomer(null); setCustomerSearch(''); invalidateCalculation() }}>Clear selected customer</button> : null}</div>
        <label>Analysis date/time (Asia/Dhaka)<input className="input" type="datetime-local" value={asOf} onChange={event => { setAsOf(event.target.value); invalidateCalculation() }} required /><small className="field-help">Converted to UTC for the authorized API request.</small></label>
        <button className="button" disabled={!selectedCustomer || !asOf || loading}>{loading ? 'Calculating…' : 'Calculate segment'}</button>
      </form>
      {error ? <State title="Unable to load segmentation" description={error} action={<button className="button" onClick={() => void calculate()}>Retry</button>} /> : null}
      {!error && !loading && customerPopulationKnown && !customerPopulationHasRecords ? <State title="No customer records yet" description="Add an authorized customer record before calculating a behaviour segment." action={<a className="button" href="/customers">Open customers</a>} /> : null}
      {loading ? <State title="Calculating segment" description="Checking eligible recorded-order facts for this customer." /> : null}
      {!loading && !error && !assignment && !selectedCustomer && !(customerPopulationKnown && !customerPopulationHasRecords) ? <State title="Choose a customer and time" description="Select an authorized customer, then calculate the rule-based segment." /> : null}
      {assignment ? <AssignmentView assignment={assignment} customer={selectedCustomer} /> : null}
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
