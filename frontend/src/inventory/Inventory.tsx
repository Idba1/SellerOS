import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { ApiClientError } from '../api/client'
import { getApiClient } from '../api/config'
import { getAuthSession } from '../auth/session'
import { Badge, Card } from '../ui/primitives'
import { ConfirmationDialog } from '../components/ConfirmationDialog'
import { useToast } from '../components/Toast'
import { safeOperationError } from '../api/errors'
import { decodeInventoryRisk, decodeMovement, decodeMovementPage, decodeStockUnit, decodeStockUnitPage, type InventoryMovement, type InventoryRisk, type StockUnit, type InventorySummary } from './api'
import { Pagination } from '../components/Pagination'
import { safeReturnPath } from '../navigation/listState'
import { Autocomplete } from '../ui/Autocomplete'

const PAGE_SIZE = 20
const shortDate = new Intl.DateTimeFormat('en-BD', { dateStyle: 'medium', timeStyle: 'short' })

function errorMessage(error: unknown, task: 'inventory' | 'movements' | 'adjustment') {
  if (error instanceof ApiClientError && error.isAuthError) return 'Your session is no longer authorized. Sign in again to continue.'
  if (error instanceof ApiClientError && error.status === 404) return 'Finish store setup before accessing inventory records.'
  if (error instanceof ApiClientError && error.kind === 'network') return 'SellerOS could not reach the service. Check your connection and try again.'
  if (error instanceof ApiClientError && error.status !== null && error.status >= 500) return 'SellerOS could not load inventory because the service is unavailable. Please try again shortly.'
  if (error instanceof ApiClientError && error.kind === 'protocol') return 'SellerOS received an unexpected inventory response. Refresh and try again.'
  if (error instanceof Error && error.message.includes('VITE_API_BASE_URL')) return 'Inventory data is unavailable until the frontend API URL is configured.'
  if (task === 'adjustment') return 'SellerOS could not record this adjustment. Review the quantity and reason, then try again.'
  return task === 'movements' ? 'SellerOS could not load movement history. Please try again.' : 'SellerOS could not load inventory. Please try again.'
}
function stockLabel(unit: StockUnit) { return unit.quantity_on_hand === 0 ? 'Out of stock' : unit.is_low_stock ? 'Low stock' : unit.low_stock_threshold === null ? 'No threshold' : 'In stock' }
function displayVariant(unit: StockUnit) { return unit.variant_name || '—' }

export function Inventory() {
  const hasSession = Boolean(getAuthSession())
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(PAGE_SIZE)
  const [search, setSearch] = useState('')
  const [searchDraft, setSearchDraft] = useState('')
  const [stockState, setStockState] = useState('')
  const [units, setUnits] = useState<StockUnit[]>([])
  const [total, setTotal] = useState<number | null>(null)
  const [summary, setSummary] = useState<InventorySummary | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<StockUnit | null>(null)
  const [movements, setMovements] = useState<InventoryMovement[]>([])
  const [movementPage, setMovementPage] = useState(1)
  const [movementNext, setMovementNext] = useState<string | null>(null)
  const [movementPrevious, setMovementPrevious] = useState<string | null>(null)
  const [movementCount, setMovementCount] = useState(0)
  const [movementLoading, setMovementLoading] = useState(false)
  const [movementError, setMovementError] = useState<string | null>(null)
  const [showAdjustment, setShowAdjustment] = useState(false)
  const [showOpening, setShowOpening] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [risk, setRisk] = useState<InventoryRisk | null>(null)
  const [riskLoading, setRiskLoading] = useState(false)
  const [riskError, setRiskError] = useState<string | null>(null)

  async function loadInventory(nextPage: number, nextSearch = search, nextStockState = stockState, nextPageSize = pageSize) {
    if (!hasSession) return
    setLoading(true); setError(null); setSelected(null); setMovements([]); setMovementError(null)
    try {
      const response = await getApiClient().request('inventory/', { query: { page: nextPage, page_size: nextPageSize, search: nextSearch || undefined, stock_state: nextStockState || undefined }, decode: decodeStockUnitPage })
      const count = response?.count ?? 0; setUnits(response?.results ?? []); setTotal(count); setSummary(response?.summary ?? null); setPage(Math.min(Math.max(nextPage, 1), Math.max(1, Math.ceil(count / nextPageSize))))
    } catch (requestError) {
      setUnits([]); setTotal(null); setSummary(null); setError(errorMessage(requestError, 'inventory'))
    } finally { setLoading(false) }
  }
  const loadInventorySuggestions = useCallback(async (query: string, signal: AbortSignal) => {
    const page = await getApiClient().request('inventory/', { query: { page: 1, page_size: 12, search: query }, signal, decode: decodeStockUnitPage })
    return page?.results ?? []
  }, [])
  useEffect(() => { void loadInventory(1) }, [])

  async function loadMovements(unitId: string, nextPage: number) {
    setMovementLoading(true); setMovementError(null)
    try {
      const response = await getApiClient().request(`inventory/${unitId}/movements/`, { query: { page: nextPage, page_size: PAGE_SIZE }, decode: decodeMovementPage })
      setMovements(response?.results ?? []); setMovementPage(nextPage); setMovementCount(response?.count ?? 0); setMovementNext(response?.next ?? null); setMovementPrevious(response?.previous ?? null)
    } catch (requestError) { setMovementError(errorMessage(requestError, 'movements')); setMovements([]); setMovementCount(0); setMovementNext(null); setMovementPrevious(null) }
    finally { setMovementLoading(false) }
  }

  async function inspectUnit(unit: StockUnit) {
    setSelected(unit); setShowAdjustment(false); setShowOpening(false); setShowSettings(false); setMovementError(null); setMovements([]); setMovementPage(1); setMovementCount(0); setMovementNext(null); setMovementPrevious(null); setRisk(null); setRiskError(null); setRiskLoading(true)
    void loadMovements(unit.id, 1)
    try { setRisk(await getApiClient().request(`inventory/${unit.id}/risk/`, { decode: decodeInventoryRisk }) ?? null) } catch (requestError) { setRisk(null); setRiskError(errorMessage(requestError, 'movements')) } finally { setRiskLoading(false) }
  }
  function changePage(nextPage: number) { setPage(nextPage); void loadInventory(nextPage) }
  function changePageSize(nextPageSize: number) { setPageSize(nextPageSize); setPage(1); void loadInventory(1, search, stockState, nextPageSize) }
  function applyFilters(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setSearch(searchDraft.trim()); setPage(1); void loadInventory(1, searchDraft.trim(), stockState) }
  function resetFilters() { setSearch(''); setSearchDraft(''); setStockState(''); setPage(1); void loadInventory(1, '', '') }

  return <>
    <div className="inventory-hero"><div><p className="eyebrow">OPERATIONS</p><h1>Inventory</h1><p className="page-description">Review current stock balances and record authorised manual adjustments.</p></div><Badge tone="accent">Live inventory</Badge></div>
    {!hasSession ? <InventoryState title="Sign in to view inventory" description="Stock balances and movement history are available only to an authenticated SellerOS account." action={<a className="button" href="/login">Go to sign in</a>} /> : <>
      {loading ? <InventoryState title="Loading inventory" description="Retrieving authorized stock balances." loading /> : null}
      {error ? <InventoryState title="Unable to load inventory" description={error} action={<button className="button" onClick={() => void loadInventory(page)}>Retry</button>} /> : null}
      {!loading && !error ? <form className="product-controls" onSubmit={applyFilters} aria-label="Inventory filters"><label>Search product or SKU<Autocomplete value={searchDraft} onChange={setSearchDraft} onSelect={unit => setSearchDraft(unit.product_sku || unit.product_name)} loadSuggestions={loadInventorySuggestions} getLabel={unit => `${unit.product_name}${unit.product_sku ? ` · ${unit.product_sku}` : ''}`} getKey={unit => unit.id} renderSuggestion={unit => <>{unit.product_name}{unit.product_sku ? ` · ${unit.product_sku}` : ''}{unit.variant_name ? ` · ${unit.variant_name}` : ''}</>} ariaLabel="Search authorized inventory" placeholder="e.g. mug or SKU-001" /></label><label>Stock state<select className="input" value={stockState} onChange={event => setStockState(event.target.value)}><option value="">All states</option><option value="in_stock">In stock</option><option value="low">Low stock</option><option value="out">Out of stock</option><option value="no_threshold">No threshold</option></select></label><div className="product-controls-actions"><button className="button" type="submit">Apply filters</button><button className="button button-secondary" type="button" onClick={resetFilters}>Reset</button></div></form> : null}
      {!loading && !error && total === 0 ? <InventoryState title="No stock units yet" description="Inventory will appear after stock-unit records exist for this store." /> : null}
      {!loading && !error && total !== null && total > 0 ? <section className="inventory-layout"><Card className="inventory-table-card"><div className="section-heading"><div><p className="eyebrow">STOCK BALANCES</p><h2>{total} {total === 1 ? 'stock unit' : 'stock units'}</h2><p>Review the complete authorized inventory population.</p></div><Badge>{summary?.low_stock_units ?? 0} low-stock units</Badge></div>{summary ? <div className="inventory-summary-grid"><div><span>Matching stock units</span><strong>{summary.matching_stock_units}</strong></div><div><span>Low stock</span><strong>{summary.low_stock_units}</strong></div><div><span>Out of stock</span><strong>{summary.out_of_stock_units}</strong></div><div><span>No threshold</span><strong>{summary.without_threshold_units}</strong></div></div> : null}<div className="table-wrap" tabIndex={0}><table className="inventory-table"><caption className="sr-only">Current authorized inventory stock balances</caption><thead><tr><th scope="col">Product</th><th scope="col">SKU</th><th scope="col">Variant</th><th scope="col">On hand</th><th scope="col">Threshold</th><th scope="col">Status</th><th scope="col">Updated</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead><tbody>{units.map(unit => <tr key={unit.id}><th scope="row"><span className="product-name">{unit.product_name}</span><small>{unit.id}</small></th><td>{unit.product_sku || '—'}</td><td>{displayVariant(unit)}</td><td><strong>{unit.quantity_on_hand}</strong> units</td><td>{unit.low_stock_threshold === null ? 'Not configured' : `${unit.low_stock_threshold} units`}</td><td><span className={`inventory-status ${unit.quantity_on_hand === 0 || unit.is_low_stock ? 'inventory-status-low' : 'inventory-status-normal'}`}>{stockLabel(unit)}</span></td><td>{shortDate.format(new Date(unit.updated_at))}</td><td><button className="table-action" onClick={() => void inspectUnit(unit)}>Review</button></td></tr>)}</tbody></table></div><Pagination count={total} page={page} pageSize={pageSize} loading={loading} onPageChange={changePage} onPageSizeChange={changePageSize} label="stock units" /></Card><InventoryPanel unit={selected} movements={movements} movementPage={movementPage} movementCount={movementCount} movementNext={movementNext} movementPrevious={movementPrevious} onMovementPage={(nextPage) => selected && void loadMovements(selected.id, nextPage)} loading={movementLoading} error={movementError} risk={risk} riskError={riskError} riskLoading={riskLoading} showAdjustment={showAdjustment} showOpening={showOpening} showSettings={showSettings} onAdjust={() => { setShowAdjustment(true); setShowOpening(false); setShowSettings(false) }} onOpen={() => { setShowOpening(true); setShowAdjustment(false); setShowSettings(false) }} onConfigure={() => { setShowSettings(true); setShowAdjustment(false); setShowOpening(false) }} onCloseForms={() => { setShowAdjustment(false); setShowOpening(false); setShowSettings(false) }} onUpdated={() => { setShowAdjustment(false); setShowOpening(false); setShowSettings(false); void loadInventory(page) }} /></section> : null}
      <Card className="inventory-contract-note"><p className="eyebrow">INVENTORY SCOPE</p><p>Quantities are recorded balances. This page does not create opening balances, change low-stock thresholds, edit product records, or update quantity directly. Manual changes always require a signed quantity and a reason.</p><a className="text-link" href="/products">Open products <span aria-hidden="true">→</span></a></Card>
    </>}
  </>
}

function InventoryPanel({ unit, movements, movementPage, movementCount, movementNext, movementPrevious, onMovementPage, loading, error, risk, riskError, riskLoading, showAdjustment, showOpening, showSettings, onAdjust, onOpen, onConfigure, onCloseForms, onUpdated }: { unit: StockUnit | null; movements: InventoryMovement[]; movementPage: number; movementCount: number; movementNext: string | null; movementPrevious: string | null; onMovementPage: (page: number) => void; loading: boolean; error: string | null; risk: InventoryRisk | null; riskError: string | null; riskLoading: boolean; showAdjustment: boolean; showOpening: boolean; showSettings: boolean; onAdjust: () => void; onOpen: () => void; onConfigure: () => void; onCloseForms: () => void; onUpdated: () => void }) {
  if (loading) return <aside className="inventory-panel"><Card className="product-detail-state"><span className="dashboard-spinner" aria-hidden="true" /><h2>Loading movement history</h2></Card></aside>
  if (!unit) return <aside className="inventory-panel"><Card className="product-detail-state"><p className="eyebrow">STOCK DETAILS</p><h2>Select a stock unit</h2><p>Choose Review to inspect the authorized movement history.</p></Card></aside>
  return <aside className="inventory-panel"><Card><div className="section-heading"><div><p className="eyebrow">STOCK DETAILS</p><h2>{unit.product_name}</h2><p>{unit.product_sku || 'SKU not recorded'} · {displayVariant(unit)}</p></div><div><button className="table-action" onClick={onConfigure}>Threshold</button><button className="table-action" onClick={onAdjust}>Adjust</button></div></div><dl className="inventory-facts"><div><dt>Quantity on hand</dt><dd>{unit.quantity_on_hand} units</dd></div><div><dt>Low-stock threshold</dt><dd>{unit.low_stock_threshold === null ? 'Not configured' : `${unit.low_stock_threshold} units`}</dd></div><div><dt>Last movement</dt><dd>{unit.last_movement_at ? `${unit.last_movement_type || 'Movement'} · ${shortDate.format(new Date(unit.last_movement_at))}` : 'No movement recorded'}</dd></div></dl><section className="inventory-history" aria-label="Inventory risk insight"><h3>Risk insight</h3>{riskLoading ? <p aria-busy="true">Checking available evidence…</p> : riskError ? <p role="alert">{riskError}</p> : risk ? <><p>{risk.risk_type === 'unavailable' ? 'No numerical risk is available.' : `Days of cover: ${risk.days_of_cover ?? 'unknown'}.`}</p><p>Source: {risk.model_source.kind}; horizon: {risk.horizon_days} days. Probability is not calculated.</p><p>{risk.uncertainty}</p>{risk.unavailable_reasons.length ? <p>{risk.unavailable_reasons.join(', ')}</p> : null}</> : <p>Risk evidence is unavailable.</p>}</section>{unit.quantity_on_hand === 0 && movements.length === 0 && !showAdjustment && !showSettings ? <button className="button button-secondary" onClick={onOpen}>Record opening balance</button> : null}{showAdjustment ? <AdjustmentForm unit={unit} onCancel={onCloseForms} onAdjusted={onUpdated} /> : null}{showOpening ? <OpeningBalanceForm unit={unit} onCancel={onCloseForms} onUpdated={onUpdated} /> : null}{showSettings ? <ThresholdForm unit={unit} onCancel={onCloseForms} onUpdated={onUpdated} /> : null}<div className="inventory-history"><h3>Movement history</h3>{error ? <p className="inventory-panel-error" role="alert">{error}</p> : movements.length === 0 ? <p>No movement rows are returned for this stock-unit page.</p> : <><ul>{movements.map(movement => <li key={movement.id}><div><strong>{movement.movement_type.replaceAll('_', ' ')}</strong><span>{movement.reason || 'No reason recorded'}{movement.order_id ? ` · Order ${movement.order_id}` : ''} · {shortDate.format(new Date(movement.occurred_at))}</span></div><div className={movement.quantity_delta > 0 ? 'inventory-positive' : 'inventory-negative'}>{movement.quantity_delta > 0 ? '+' : ''}{movement.quantity_delta}</div></li>)}</ul><Pagination count={movementCount} page={movementPage} pageSize={PAGE_SIZE} loading={loading} onPageChange={onMovementPage} label="movements" /></>}</div></Card></aside>
}

function OpeningBalanceForm({ unit, onCancel, onUpdated }: { unit: StockUnit; onCancel: () => void; onUpdated: () => void }) { const toast = useToast(); const [quantity, setQuantity] = useState(''); const [error, setError] = useState<string | null>(null); const [saving, setSaving] = useState(false); async function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setSaving(true); setError(null); try { await getApiClient().request(`inventory/${unit.id}/opening-balance/`, { method: 'POST', body: { quantity: Number(quantity) }, decode: decodeMovement }); toast.success('Opening balance recorded', 'Inventory history was updated on the server.', { dedupeKey: 'inventory-opening-success' }); onUpdated() } catch (requestError) { setError(errorMessage(requestError, 'adjustment')); const feedback = safeOperationError(requestError, 'opening balance'); toast.error(feedback.title, feedback.description, { dedupeKey: 'inventory-opening-error' }) } finally { setSaving(false) } } return <form className="inventory-adjustment" onSubmit={submit}><h3>Record opening balance</h3><p>This is allowed once, before any stock activity.</p>{error ? <p role="alert" className="product-form-error">{error}</p> : null}<label>Opening quantity<input className="input" type="number" min="1" step="1" value={quantity} onChange={event => setQuantity(event.target.value)} required /></label><div><button className="button button-secondary" type="button" onClick={onCancel}>Cancel</button><button className="button" type="submit" disabled={saving}>{saving ? 'Recording…' : 'Record opening balance'}</button></div></form> }

function ThresholdForm({ unit, onCancel, onUpdated }: { unit: StockUnit; onCancel: () => void; onUpdated: () => void }) { const toast = useToast(); const [threshold, setThreshold] = useState(unit.low_stock_threshold === null ? '' : String(unit.low_stock_threshold)); const [error, setError] = useState<string | null>(null); const [saving, setSaving] = useState(false); async function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setSaving(true); setError(null); try { await getApiClient().request(`inventory/${unit.id}/`, { method: 'PATCH', body: { low_stock_threshold: threshold === '' ? null : Number(threshold) }, decode: decodeStockUnit }); toast.success('Threshold saved', 'The low-stock rule was updated for this stock unit.', { dedupeKey: 'inventory-threshold-success' }); onUpdated() } catch (requestError) { setError(errorMessage(requestError, 'adjustment')); const feedback = safeOperationError(requestError, 'threshold update'); toast.error(feedback.title, feedback.description, { dedupeKey: 'inventory-threshold-error' }) } finally { setSaving(false) } } return <form className="inventory-adjustment" onSubmit={submit}><h3>Low-stock threshold</h3><p>Set zero or a positive value; leave blank to remove the alert threshold.</p>{error ? <p role="alert" className="product-form-error">{error}</p> : null}<label>Threshold<input className="input" type="number" min="0" step="1" value={threshold} onChange={event => setThreshold(event.target.value)} /></label><div><button className="button button-secondary" type="button" onClick={onCancel}>Cancel</button><button className="button" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save threshold'}</button></div></form> }

function AdjustmentForm({ unit, onCancel, onAdjusted }: { unit: StockUnit; onCancel: () => void; onAdjusted: () => void }) {
  const toast = useToast()
  const [quantity, setQuantity] = useState(''); const [reason, setReason] = useState(''); const [error, setError] = useState<string | null>(null); const [submitting, setSubmitting] = useState(false)
  const [confirming, setConfirming] = useState(false)
  async function saveAdjustment() {
    setSubmitting(true); setError(null)
    try { await getApiClient().request(`inventory/${unit.id}/adjustments/`, { method: 'POST', body: { quantity_delta: Number(quantity), reason }, decode: decodeMovement }); toast.success('Inventory adjusted', 'The stock movement was recorded on the server.', { dedupeKey: 'inventory-adjustment-success' }); setConfirming(false); onAdjusted() }
    catch (requestError) { setError(errorMessage(requestError, 'adjustment')); const feedback = safeOperationError(requestError, 'inventory adjustment'); toast.error(feedback.title, feedback.description, { dedupeKey: 'inventory-adjustment-error' }) }
    finally { setSubmitting(false) }
  }
  function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); if (Number(quantity) < 0) { setConfirming(true); return } void saveAdjustment() }
  return <form className="inventory-adjustment" onSubmit={submit}><h3>Record manual adjustment</h3><p>Use a positive number to add stock or a negative number to remove stock.</p>{error ? <p role="alert" className="product-form-error">{error}</p> : null}<label>Quantity change<input className="input" type="number" step="1" value={quantity} onChange={event => setQuantity(event.target.value)} required /></label><label>Reason<select className="input" value={reason} onChange={event => setReason(event.target.value)} required><option value="">Select a reason</option><option value="Restock">Restock</option><option value="Damage">Damage</option><option value="Correction">Correction</option><option value="Other">Other</option></select></label><div><button className="button button-secondary" type="button" onClick={onCancel} disabled={submitting}>Cancel</button><button className="button" type="submit" disabled={submitting}>{submitting ? 'Recording…' : 'Record adjustment'}</button></div><ConfirmationDialog open={confirming} title="Reduce stock?" description="This will record a negative movement and reduce the available quantity if the server accepts it." confirmLabel="Reduce stock" onConfirm={() => void saveAdjustment()} onCancel={() => setConfirming(false)} busy={submitting} /></form>
}

function InventoryState({ title, description, action, loading = false }: { title: string; description: string; action?: ReactNode; loading?: boolean }) {
  return <Card className="products-state" aria-busy={loading || undefined}>{loading ? <span className="dashboard-spinner" aria-hidden="true" /> : <span className="products-state-mark" aria-hidden="true">□</span>}<h2>{title}</h2><p>{description}</p>{action ? <div>{action}</div> : null}</Card>
}

export function InventoryDetailPage({ stockUnitId }: { stockUnitId: string }) {
  const hasSession = Boolean(getAuthSession())
  const [unit, setUnit] = useState<StockUnit | null>(null)
  const [movements, setMovements] = useState<InventoryMovement[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    if (!hasSession) { setLoading(false); return }
    let active = true
    async function load() {
      try {
        const [stock, history] = await Promise.all([
          getApiClient().request(`inventory/${stockUnitId}/`, { decode: decodeStockUnit }),
          getApiClient().request(`inventory/${stockUnitId}/movements/`, { query: { page: 1, page_size: PAGE_SIZE }, decode: decodeMovementPage }),
        ])
        if (!active) return
        setUnit(stock ?? null); setMovements(history?.results ?? [])
      } catch (requestError) { if (active) setError(errorMessage(requestError, 'inventory')) }
      finally { if (active) setLoading(false) }
    }
    void load()
    return () => { active = false }
  }, [hasSession, stockUnitId])
  if (!hasSession) return <InventoryState title="Sign in to view inventory" description="Stock details are available only to an authenticated SellerOS account." action={<a className="button" href="/login">Go to sign in</a>} />
  if (loading) return <InventoryState title="Loading stock details" description="Retrieving the authorized stock unit and movement history." loading />
  if (error || !unit) return <InventoryState title="Unable to load stock details" description={error ?? 'This stock unit was not found in the current store.'} action={<a className="button button-secondary" href="/inventory">Back to inventory</a>} />
  const badgeTone: 'neutral' | 'accent' = unit.is_low_stock || unit.quantity_on_hand === 0 ? 'neutral' : 'accent'
  return <div className="detail-page"><nav className="detail-breadcrumb" aria-label="Breadcrumb"><a href={safeReturnPath('/inventory')}>Inventory</a><span aria-hidden="true">/</span><span>{unit.product_name}</span></nav><a className="button button-secondary detail-back-action" href={safeReturnPath('/inventory')}>← Back to inventory</a><div className="inventory-hero"><div><p className="eyebrow">STOCK UNIT</p><h1>{unit.product_name}</h1><p className="page-description">{unit.product_sku || 'SKU not recorded'} · {displayVariant(unit)}</p></div><Badge tone={unit.is_low_stock || unit.quantity_on_hand === 0 ? 'warning' : 'accent'}>{stockLabel(unit)}</Badge></div><Card><div className="section-heading"><div><p className="eyebrow">CURRENT BALANCE</p><h2>{unit.quantity_on_hand} units on hand</h2><p>Last updated {shortDate.format(new Date(unit.updated_at))}</p></div></div><dl className="inventory-facts"><div><dt>Product</dt><dd>{unit.product_name}</dd></div><div><dt>SKU</dt><dd>{unit.product_sku || 'Not recorded'}</dd></div><div><dt>Variant</dt><dd>{displayVariant(unit)}</dd></div><div><dt>Low-stock threshold</dt><dd>{unit.low_stock_threshold === null ? 'Not configured' : `${unit.low_stock_threshold} units`}</dd></div><div><dt>Last movement</dt><dd>{unit.last_movement_at ? `${unit.last_movement_type || 'Movement'} · ${shortDate.format(new Date(unit.last_movement_at))}` : 'No movement recorded'}</dd></div></dl></Card><Card className="inventory-history"><div className="section-heading"><div><p className="eyebrow">AUDIT TRAIL</p><h2>Movement history</h2><p>Authorized stock movements for this store-scoped unit.</p></div><Badge>{movements.length} loaded</Badge></div>{movements.length === 0 ? <p>No movement rows are available for this stock unit.</p> : <ul>{movements.map(movement => <li key={movement.id}><div><strong>{movement.movement_type.replaceAll('_', ' ')}</strong><span>{movement.reason || 'No reason recorded'}{movement.order_id ? ` · Order ${movement.order_id}` : ''} · ${shortDate.format(new Date(movement.occurred_at))}</span></div><div className={movement.quantity_delta > 0 ? 'inventory-positive' : 'inventory-negative'}>{movement.quantity_delta > 0 ? '+' : ''}{movement.quantity_delta}</div></li>)}</ul>}</Card></div>
}
