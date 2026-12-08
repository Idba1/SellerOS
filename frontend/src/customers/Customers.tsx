import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { ApiClientError } from '../api/client'
import { getApiClient } from '../api/config'
import { getAuthSession } from '../auth/session'
import { Badge, Card } from '../ui/primitives'
import { useToast } from '../components/Toast'
import { safeOperationError } from '../api/errors'
import { decodeCustomer, decodeCustomerHistory, decodeCustomerHistoryDetail, decodeCustomerPage, decodeCustomerPredictionResearchDemo, type Customer, type CustomerHistory, type CustomerPayload, type CustomerPredictionResearchDemo } from './api'
import { Pagination } from '../components/Pagination'
import { Autocomplete } from '../ui/Autocomplete'
import { detailHref, safeReturnPath } from '../navigation/listState'

const PAGE_SIZE = 20
const money = new Intl.NumberFormat('en-BD', { style: 'currency', currency: 'BDT', minimumFractionDigits: 2, maximumFractionDigits: 2 })
const shortDate = new Intl.DateTimeFormat('en-BD', { dateStyle: 'medium' })
const channelOptions = [
  { value: 'NOT_RECORDED', label: 'Not recorded' }, { value: 'FACEBOOK', label: 'Facebook' },
  { value: 'INSTAGRAM', label: 'Instagram' }, { value: 'WHATSAPP', label: 'WhatsApp' },
  { value: 'MARKETPLACE', label: 'Marketplace' }, { value: 'OTHER', label: 'Other' },
]

function errorMessage(error: unknown, task: 'customers' | 'details' | 'save') {
  if (error instanceof ApiClientError && error.isAuthError) return 'Your session is no longer authorized. Sign in again to continue.'
  if (error instanceof ApiClientError && error.status === 404) return 'Finish store setup before accessing customer records.'
  if (error instanceof ApiClientError && error.kind === 'network') return 'SellerOS could not reach the service. Check your connection and try again.'
  if (error instanceof Error && error.message.includes('VITE_API_BASE_URL')) return 'Customer data is unavailable until the frontend API URL is configured.'
  return task === 'save' ? 'SellerOS could not save this customer. Review the fields and try again.' : `SellerOS could not load customer ${task}. Please try again.`
}
function contactLabel(customer: Customer) { return customer.email || customer.phone || 'No contact recorded' }

export function Customers() {
  const hasSession = Boolean(getAuthSession())
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(PAGE_SIZE)
  const [search, setSearch] = useState('')
  const [searchDraft, setSearchDraft] = useState('')
  const [customers, setCustomers] = useState<Customer[]>([])
  const [total, setTotal] = useState<number | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<Customer | null>(null)
  const [history, setHistory] = useState<CustomerHistory | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState<string | null>(null)
  const [formMode, setFormMode] = useState<'create' | 'edit' | null>(null)
  const [researchDemo, setResearchDemo] = useState<CustomerPredictionResearchDemo | null>(null)
  const [researchDemoError, setResearchDemoError] = useState<string | null>(null)

  async function loadCustomers(nextPage: number, nextSearch = search, nextPageSize = pageSize) {
    if (!hasSession) return
    setLoading(true); setError(null); setSelected(null); setHistory(null); setDetailError(null)
    try {
      const response = await getApiClient().request('customers/', { query: { page: nextPage, page_size: nextPageSize, search: nextSearch.trim() || undefined }, decode: decodeCustomerPage })
      const count = response?.count ?? 0; setCustomers(response?.results ?? []); setTotal(count); setPage(Math.min(Math.max(nextPage, 1), Math.max(1, Math.ceil(count / nextPageSize))))
    } catch (requestError) { setCustomers([]); setTotal(null); setError(errorMessage(requestError, 'customers')) }
    finally { setLoading(false) }
  }
  useEffect(() => { void loadCustomers(1) }, [])

  async function loadResearchDemo() {
    if (!hasSession) return
    setResearchDemoError(null)
    try {
      const demo = await getApiClient().request('customers/ml-research/predictions/', { decode: decodeCustomerPredictionResearchDemo })
      setResearchDemo(demo ?? null)
    } catch (requestError) {
      setResearchDemo(null)
      setResearchDemoError(errorMessage(requestError, 'details'))
    }
  }
  useEffect(() => { void loadResearchDemo() }, [])

  async function inspectCustomer(customerId: string) {
    setDetailLoading(true); setDetailError(null); setSelected(null); setHistory(null)
    try {
      const api = getApiClient()
      const [customer, purchaseHistory] = await Promise.all([
        api.request(`customers/${customerId}/`, { decode: decodeCustomer }),
        api.request(`customers/${customerId}/purchase-history/`, { decode: decodeCustomerHistory }),
      ])
      setSelected(customer ?? null); setHistory(purchaseHistory ?? null)
    } catch (requestError) { setDetailError(errorMessage(requestError, 'details')) }
    finally { setDetailLoading(false) }
  }
  function changePage(nextPage: number) { setPage(nextPage); void loadCustomers(nextPage) }
  function changePageSize(nextPageSize: number) { setPageSize(nextPageSize); setPage(1); void loadCustomers(1, search, nextPageSize) }
  function applySearch(event: FormEvent<HTMLFormElement>) { event.preventDefault(); const next = searchDraft.trim(); setSearch(next); setPage(1); void loadCustomers(1, next) }
  const loadCustomerSuggestions = useCallback(async (query: string, signal: AbortSignal) => { const page = await getApiClient().request('customers/', { query: { page: 1, page_size: 12, search: query }, signal, decode: decodeCustomerPage }); return page?.results ?? [] }, [])

  return <>
    <div className="customers-hero"><div><p className="eyebrow">CUSTOMER RECORDS</p><h1>Customers</h1><p className="page-description">Maintain store-scoped customer details and review recorded purchase history.</p></div><div className="customers-hero-actions"><Badge tone="accent">Live customers</Badge>{hasSession ? <button className="button" onClick={() => setFormMode('create')}>Add customer</button> : null}</div></div>
    {!hasSession ? <CustomersState title="Sign in to view customers" description="Customer records are available only to an authenticated SellerOS account." action={<a className="button" href="/login">Go to sign in</a>} /> : <>
      {formMode ? <CustomerForm mode={formMode} customer={formMode === 'edit' ? selected : null} onCancel={() => setFormMode(null)} onSaved={(saved) => { setFormMode(null); void loadCustomers(page); void inspectCustomer(saved.id) }} /> : null}
      <form className="card expenses-controls" onSubmit={applySearch}><label>Search name or contact<Autocomplete value={searchDraft} onChange={setSearchDraft} onSelect={customer => setSearchDraft(customer.display_name)} loadSuggestions={loadCustomerSuggestions} getLabel={customer => `${customer.display_name}${customer.email ? ` · ${customer.email}` : ''}`} getKey={customer => customer.id} ariaLabel="Search authorized customers" placeholder="Search authorized customers" /></label><button className="button" type="submit" disabled={loading}>{loading ? 'Searching…' : 'Search'}</button><button className="button button-secondary" type="button" onClick={() => { setSearchDraft(''); setSearch(''); setPage(1); void loadCustomers(1, '') }} disabled={loading}>Reset</button></form>
      {loading ? <CustomersState title="Loading customers" description="Retrieving authorized customer records." loading /> : null}
      {error ? <CustomersState title="Unable to load customers" description={error} action={<button className="button" onClick={() => void loadCustomers(page)}>Retry</button>} /> : null}
      {!loading && !error && total === 0 ? <CustomersState title="No customer records yet" description="Add a customer when you need a store-owned profile for an order or follow-up." action={<button className="button" onClick={() => setFormMode('create')}>Add customer</button>} /> : null}
      {!loading && !error && total !== null && total > 0 ? <section className="customers-layout"><Card className="customers-table-card"><div className="section-heading"><div><p className="eyebrow">CUSTOMER DIRECTORY</p><h2>{total} {total === 1 ? 'customer' : 'customers'}</h2><p>Search matches name, phone or email.</p></div><Badge>Store scoped</Badge></div><div className="table-wrap" tabIndex={0}><table className="customers-table"><caption className="sr-only">Customers in the authorized SellerOS store</caption><thead><tr><th scope="col">Customer</th><th scope="col">Primary contact</th><th scope="col">Channel</th><th scope="col">Added</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead><tbody>{customers.map(customer => <tr key={customer.id}><th scope="row"><span className="product-name">{customer.display_name}</span><small>{customer.id}</small></th><td>{contactLabel(customer)}{customer.duplicate_contact_warning ? <small className="product-missing-cost">Shared contact warning</small> : null}</td><td>{channelOptions.find(option => option.value === customer.acquisition_channel)?.label ?? customer.acquisition_channel}</td><td>{shortDate.format(new Date(customer.created_at))}</td><td><button className="table-action" onClick={() => window.location.assign(detailHref(`/customers/${customer.id}`))}>Review</button></td></tr>)}</tbody></table></div><Pagination count={total} page={page} pageSize={pageSize} loading={loading} onPageChange={changePage} onPageSizeChange={changePageSize} label="customers" /></Card><CustomerPanel customer={selected} history={history} loading={detailLoading} error={detailError} onEdit={() => setFormMode('edit')} /></section> : null}
      <Card className="customer-contract-note"><p className="eyebrow">PRIVACY & DATA SCOPE</p><p>This directory displays only seller-entered contact details and order-derived purchase facts for the current authorized store. It does not infer customer traits, segment customers, or expose another store’s data.</p></Card>
      <CustomerPredictionResearchDemo demo={researchDemo} error={researchDemoError} onRetry={() => void loadResearchDemo()} />
    </>}
  </>
}

function CustomerPredictionResearchDemo({ demo, error, onRetry }: { demo: CustomerPredictionResearchDemo | null; error: string | null; onRetry: () => void }) {
  return <Card className="customer-contract-note" aria-labelledby="prediction-research-title"><div className="section-heading"><div><p className="eyebrow">ML RESEARCH DEMONSTRATION</p><h2 id="prediction-research-title">Synthetic customer predictions</h2></div><Badge tone="accent">Research only</Badge></div><p>These are computed from a fictional synthetic fixture, not your customer records. They cannot trigger outreach, targeting, pricing, or account decisions.</p>{error ? <div role="alert"><p>{error}</p><button className="button button-secondary" onClick={onRetry}>Retry demonstration</button></div> : null}{demo ? <><p><strong>Fixture as of:</strong> {demo.as_of}. Models: repeat <code>{demo.models.repeat_purchase.identity}</code>; inactivity <code>{demo.models.inactivity_risk.identity}</code>; value <code>{demo.models.estimated_90_day_revenue.identity}</code>.</p><div className="table-wrap" tabIndex={0}><table className="customers-table"><caption className="sr-only">Synthetic research prediction demonstration</caption><thead><tr><th scope="col">Synthetic subject</th><th scope="col">Repeat purchase (30 days)</th><th scope="col">Inactivity risk (90 days)</th><th scope="col">Estimated 90-day revenue</th><th scope="col">Exploratory RFM group</th><th scope="col">Eligibility</th></tr></thead><tbody>{demo.predictions.map(item => <tr key={item.synthetic_subject}><th scope="row">{item.synthetic_subject}</th><td>{(item.repeat_purchase.probability * 100).toFixed(1)}% <small>{item.repeat_purchase.model_identity}</small></td><td>{(item.inactivity_risk.probability * 100).toFixed(1)}% <small>{item.inactivity_risk.model_identity}</small></td><td>{money.format(Number(item.estimated_90_day_revenue.estimated_revenue_bdt))} <small>Estimated revenue, not profit/lifetime value</small></td><td>{item.exploratory_rfm_cluster}</td><td>{item.eligibility.state}</td></tr>)}</tbody></table></div><h3>Exploratory RFM profiles</h3><p>Model <code>{demo.rfm_clustering.model_identity}</code>; silhouette {demo.rfm_clustering.evaluation.silhouette.toFixed(3)}, Davies–Bouldin {demo.rfm_clustering.evaluation.davies_bouldin.toFixed(3)}. These neutral groups do not replace segment-v1.</p><div className="table-wrap" tabIndex={0}><table className="customers-table"><caption className="sr-only">Synthetic RFM cluster profiles</caption><thead><tr><th>Neutral group</th><th>Count</th><th>Mean recency</th><th>Mean purchases</th><th>Mean delivered revenue</th></tr></thead><tbody>{demo.rfm_clustering.profiles.map(profile => <tr key={profile.label}><th scope="row">{profile.label}</th><td>{profile.customer_count}</td><td>{profile.mean_recency_days.toFixed(1)} days</td><td>{profile.mean_purchase_count.toFixed(1)}</td><td>{money.format(Number(profile.mean_delivered_revenue_bdt))}</td></tr>)}</tbody></table></div><p className="customer-history-note">Limitations: {demo.limitations.join('; ')}.</p></> : !error ? <p aria-live="polite">Loading computed synthetic research predictions…</p> : null}</Card>
}

function CustomerPanel({ customer, history, loading, error, onEdit }: { customer: Customer | null; history: CustomerHistory | null; loading: boolean; error: string | null; onEdit: () => void }) {
  if (loading) return <aside className="customer-panel"><Card className="product-detail-state"><span className="dashboard-spinner" aria-hidden="true" /><h2>Loading customer details</h2></Card></aside>
  if (!customer) return <aside className="customer-panel"><Card className="product-detail-state"><p className="eyebrow">CUSTOMER DETAILS</p><h2>{error ? 'Details unavailable' : 'Select a customer'}</h2><p>{error || 'Choose Review to inspect the customer profile and derived purchase history.'}</p></Card></aside>
  return <aside className="customer-panel"><Card><div className="section-heading"><div><p className="eyebrow">CUSTOMER DETAILS</p><h2>{customer.display_name}</h2></div><button className="table-action" onClick={onEdit}>Edit</button></div><dl className="customer-facts"><div><dt>Email</dt><dd>{customer.email || 'Not recorded'}</dd></div><div><dt>Phone</dt><dd>{customer.phone || 'Not recorded'}</dd></div></dl><div className="customer-history"><h3>Purchase history</h3>{history ? <><dl><div><dt>Eligible purchases</dt><dd>{history.purchase_count}</dd></div><div><dt>Total spend</dt><dd>{money.format(Number(history.total_spend))}</dd></div><div><dt>Last purchase</dt><dd>{history.last_purchase_at ? shortDate.format(new Date(history.last_purchase_at)) : 'No eligible purchase recorded'}</dd></div></dl>{history.products?.length ? <><h4>Purchased products</h4><ul className="customer-purchased-products">{history.products.map(product => <li key={product.product_id}><span><strong>{product.product_name}</strong><small>{product.sku || 'No SKU'} · {product.quantity} units</small></span><strong>{money.format(Number(product.merchandise_spend))}</strong></li>)}</ul></> : <p>No eligible product purchases recorded.</p>}{history.orders?.length ? <><h4>Order history</h4><div className="customer-order-history">{history.orders.map(order => <a key={order.order_id} href={`/orders/${order.order_id}`}><span><strong>Order {order.order_id.slice(0, 8)}</strong><small>{shortDate.format(new Date(order.delivered_at))} · {labelStatus(order.status)}</small></span><strong>{money.format(Number(order.merchandise_spend))}</strong></a>)}</div></> : null}</> : <p>Purchase-history data is unavailable.</p>}<p className="customer-history-note">These facts are derived from immutable order snapshots and cannot be edited from the customer profile.</p></div></Card></aside>
}

function labelStatus(status: string) { return status.replaceAll('_', ' ').toLowerCase().replace(/\b\w/g, letter => letter.toUpperCase()) }

function CustomerForm({ mode, customer, onCancel, onSaved }: { mode: 'create' | 'edit'; customer: Customer | null; onCancel: () => void; onSaved: (customer: Customer) => void }) {
  const toast = useToast()
  const [name, setName] = useState(customer?.display_name ?? ''); const [email, setEmail] = useState(customer?.email ?? ''); const [phone, setPhone] = useState(customer?.phone ?? ''); const [channel, setChannel] = useState(customer?.acquisition_channel ?? 'NOT_RECORDED')
  const [error, setError] = useState<string | null>(null); const [submitting, setSubmitting] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSubmitting(true); setError(null)
    const body: CustomerPayload = { display_name: name.trim(), email: email.trim() || null, phone: phone.trim() || null, acquisition_channel: channel }
    try {
      const saved = await getApiClient().request(mode === 'create' ? 'customers/' : `customers/${customer?.id}/`, { method: mode === 'create' ? 'POST' : 'PATCH', body, decode: decodeCustomer })
      if (saved) { toast.success(mode === 'create' ? 'Customer added' : 'Customer updated', 'The store-scoped customer record was saved.', { dedupeKey: `customer-${mode}-success` }); onSaved(saved) }
    } catch (requestError) { setError(errorMessage(requestError, 'save')); const feedback = safeOperationError(requestError, 'customer save'); toast.error(feedback.title, feedback.description, { dedupeKey: 'customer-save-error' }) }
    finally { setSubmitting(false) }
  }
  return <Card className="customer-form" aria-labelledby="customer-form-title"><div className="section-heading"><div><p className="eyebrow">{mode === 'create' ? 'NEW CUSTOMER' : 'EDIT CUSTOMER'}</p><h2 id="customer-form-title">{mode === 'create' ? 'Add customer' : 'Update customer'}</h2><p>Only minimal, non-sensitive customer fields are collected.</p></div><button className="table-action" onClick={onCancel}>Close</button></div>{error ? <p className="product-form-error" role="alert">{error}</p> : null}<form onSubmit={submit}><label>Customer name<input className="input" value={name} onChange={event => setName(event.target.value)} required maxLength={160} /></label><label>Email <span>(optional)</span><input className="input" type="email" value={email} onChange={event => setEmail(event.target.value)} maxLength={254} /></label><label>Phone <span>(optional)</span><input className="input" value={phone} onChange={event => setPhone(event.target.value)} maxLength={32} /></label><label>Acquisition channel<select className="input" value={channel} onChange={event => setChannel(event.target.value)}>{channelOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label><p className="customer-history-note">Do not enter sensitive demographics, payment details, or private social identifiers.</p><div className="customer-form-actions"><button className="button button-secondary" type="button" onClick={onCancel} disabled={submitting}>Cancel</button><button className="button" type="submit" disabled={submitting}>{submitting ? 'Saving…' : mode === 'create' ? 'Add customer' : 'Save changes'}</button></div></form></Card>
}

function CustomersState({ title, description, action, loading = false }: { title: string; description: string; action?: ReactNode; loading?: boolean }) {
  return <Card className="products-state" aria-busy={loading || undefined}>{loading ? <span className="dashboard-spinner" aria-hidden="true" /> : <span className="products-state-mark" aria-hidden="true">□</span>}<h2>{title}</h2><p>{description}</p>{action ? <div>{action}</div> : null}</Card>
}

export function CustomerDetailPage({ customerId }: { customerId: string }) {
  const [customer, setCustomer] = useState<Customer | null>(null); const [history, setHistory] = useState<CustomerHistory | null>(null); const [loading, setLoading] = useState(true); const [error, setError] = useState<string | null>(null)
  async function load() { setLoading(true); setError(null); try { const api = getApiClient(); const [record, purchaseHistory] = await Promise.all([api.request(`customers/${customerId}/`, { decode: decodeCustomer }), api.request(`customers/${customerId}/purchase-history/details/`, { decode: decodeCustomerHistoryDetail })]); setCustomer(record ?? null); setHistory(purchaseHistory ?? null) } catch (requestError) { setError(errorMessage(requestError, 'details')) } finally { setLoading(false) } }
  useEffect(() => { void load() }, [customerId])
  return <><div className="detail-breadcrumb"><a href={safeReturnPath('/customers')}>Customers</a><span aria-hidden="true">/</span><span>{customer?.display_name ?? 'Customer details'}</span></div><a className="button button-secondary detail-back-action" href={safeReturnPath('/customers')}>← Back to customers</a><CustomerPanel customer={customer} history={history} loading={loading} error={error} onEdit={() => undefined} /></>
}
