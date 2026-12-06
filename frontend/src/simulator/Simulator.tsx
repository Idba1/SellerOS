import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Badge, Card } from '../ui/primitives'
import { getApiClient } from '../api/config'
import { decodeProductPage, type Product } from '../products/api'
import { Autocomplete } from '../ui/Autocomplete'

type ScenarioResult = {
  revenue_bdt: string
  cost_bdt: string
  estimated_profit_bdt: string
  state: 'hypothetical'
  input_mode: 'manual' | 'forecast_assisted' | 'manual_fallback'
  forecast_assumption: null | {
    product_id: string
    as_of: string
    policy_version: string
    horizon_days: number
    source_method: string
    derived_volume: string
    assumed_volume: string
    override_applied: boolean
  }
  manual_baseline?: { revenue_bdt: string; cost_bdt: string; estimated_profit_bdt: string }
  comparison?: { revenue_bdt: string; cost_bdt: string; estimated_profit_bdt: string }
  warnings: string[]
  warning: string
}

const fields = [
  ['price_bdt', 'Selling price (BDT)'],
  ['unit_cost_bdt', 'Unit cost (BDT)'],
  ['volume', 'Fixed volume'],
  ['discount_bdt', 'Discount (BDT)'],
  ['delivery_cost_bdt', 'Delivery cost (BDT)'],
  ['operating_expense_bdt', 'Operating expense (BDT)'],
] as const

function completedLocalDate() {
  const date = new Date()
  date.setDate(date.getDate() - 1)
  return date.toISOString().slice(0, 10)
}

export function Simulator() {
  const [products, setProducts] = useState<Product[]>([])
  const [productsLoading, setProductsLoading] = useState(false)
  const [values, setValues] = useState({
    price_bdt: '100',
    unit_cost_bdt: '40',
    volume: '10',
    discount_bdt: '0',
    delivery_cost_bdt: '0',
    operating_expense_bdt: '0',
  })
  const [result, setResult] = useState<ScenarioResult | null>(null)
  const [error, setError] = useState('')
  const [useForecast, setUseForecast] = useState(false)
  const [forecastProductId, setForecastProductId] = useState('')
  const [forecastAsOf, setForecastAsOf] = useState(completedLocalDate)
  const [forecastVolumeOverride, setForecastVolumeOverride] = useState('')
  const [productSearch, setProductSearch] = useState('')
  const [selectedProductId, setSelectedProductId] = useState('')
  const [baseline, setBaseline] = useState<ScenarioResult | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    setProductsLoading(true)
    getApiClient().request('products/', { query: { page: 1, page_size: 100, is_active: 'true', ordering: 'name' }, decode: decodeProductPage })
      .then(page => setProducts(page?.results ?? []))
      .catch(() => setProducts([]))
      .finally(() => setProductsLoading(false))
  }, [])

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError('')
    if (useForecast && !forecastProductId) { setError('Choose an authorized product before using forecast-assisted mode.'); return }
    if (!Object.values(values).every(value => Number.isFinite(Number(value)) && Number(value) >= 0)) { setError('Enter finite, nonnegative values for every scenario input.'); return }
    setSubmitting(true)
    try {
      const response = await getApiClient().request('analytics/scenario/', {
        method: 'POST',
        body: {
          ...values,
          ...(useForecast ? {
            forecast_reference: {
              product_id: forecastProductId.trim(),
              as_of: forecastAsOf,
              policy_version: 'forecast-v1-daily',
              horizon_days: 7,
            },
            ...(forecastVolumeOverride.trim() ? { forecast_volume_override: forecastVolumeOverride } : {}),
          } : {}),
        },
        decode: (value): ScenarioResult => value as ScenarioResult,
      })
      setResult(response ?? null)
      if (!baseline && response) setBaseline(response)
    } catch {
      setResult(null)
      setError('Enter finite, nonnegative values and a valid forecast reference for your authorized store.')
    } finally { setSubmitting(false) }
  }

  function selectProduct(productId: string) {
    setSelectedProductId(productId)
    const product = products.find(item => item.id === productId)
    if (!product) return
    setValues(previous => ({ ...previous, price_bdt: product.selling_price, ...(product.unit_cost !== null ? { unit_cost_bdt: product.unit_cost } : {}) }))
    setForecastProductId(productId)
  }
  const loadProductSuggestions = useCallback(async (query: string, signal: AbortSignal) => { const page = await getApiClient().request('products/', { query: { page: 1, page_size: 12, is_active: 'true', ordering: 'name', search: query }, signal, decode: decodeProductPage }); return page?.results ?? [] }, [])
  function resetScenario() {
    setValues({ price_bdt: '100', unit_cost_bdt: '40', volume: '10', discount_bdt: '0', delivery_cost_bdt: '0', operating_expense_bdt: '0' })
    setResult(null); setBaseline(null); setProductSearch(''); setSelectedProductId(''); setForecastProductId(''); setError('')
  }

  return <>
    <div className="simulator-hero">
      <div>
        <p className="eyebrow">DECISION SUPPORT</p>
        <h1>What-if simulator</h1>
        <p className="page-description">Compare fixed-volume pricing and cost inputs with transparent hypothetical arithmetic.</p>
      </div>
      <Badge tone="accent">Hypothetical</Badge>
    </div>
    <Card className="simulator-blocked">
      <Badge tone="accent">No business mutation</Badge>
      <h2>Calculate a fixed-volume sensitivity</h2>
      <p>This is review-only arithmetic. It does not estimate customer demand, update prices or inventory, or create an order.</p>
      <form onSubmit={submit} className="simulator-form">
        <label>Existing product (optional)<Autocomplete value={productSearch} onChange={setProductSearch} onSelect={product => { setProductSearch(product.name); selectProduct(product.id); setProducts(current => current.some(item => item.id === product.id) ? current : [product, ...current]) }} loadSuggestions={loadProductSuggestions} getLabel={product => product.name} getKey={product => product.id} renderSuggestion={product => <>{product.name}{product.sku ? ` · ${product.sku}` : ''}</>} ariaLabel="Search authorized products for scenario" placeholder="Search product or SKU" /></label>
        {selectedProductId ? <p className="field-help">Loaded product pricing and unit cost from the authorized catalogue.</p> : null}
        {fields.map(([key, label]) => <label key={key}>{key === 'price_bdt' || key === 'unit_cost_bdt' ? `${label} per unit` : key === 'volume' ? 'Scenario volume (units)' : `Total ${label.replace(' (BDT)', '')} (BDT)`}
          <input className="input" type="number" min="0" step="0.01" inputMode="decimal" value={values[key]} onChange={event => setValues({ ...values, [key]: event.target.value })} />
        </label>)}
        <fieldset className="simulator-forecast-input">
          <legend><label><input type="checkbox" checked={useForecast} onChange={event => setUseForecast(event.target.checked)} /> Use an eligible seven-day demand forecast</label></legend>
          <p>SellerOS validates the product, forecast version, seven-day horizon, freshness, and eligibility. It falls back to manual volume when no approved estimate is available.</p>
          {useForecast ? <div className="simulator-forecast-fields">
            <label>Forecast product<select className="input" value={forecastProductId} onChange={event => setForecastProductId(event.target.value)} disabled={productsLoading || products.length === 0} required><option value="">{productsLoading ? 'Loading products…' : products.length ? 'Choose product' : 'No active products'}</option>{products.map(product => <option key={product.id} value={product.id}>{product.name}</option>)}</select></label>
            <label>Forecast as-of date<input className="input" type="date" value={forecastAsOf} onChange={event => setForecastAsOf(event.target.value)} required /></label>
            <label>Optional volume override<input className="input" type="number" min="0" step="0.01" inputMode="decimal" value={forecastVolumeOverride} onChange={event => setForecastVolumeOverride(event.target.value)} placeholder="Use derived forecast volume" /></label>
          </div> : null}
        </fieldset>
        <div className="simulator-actions"><button className="button" type="submit" disabled={submitting || (useForecast && !forecastProductId)}>{submitting ? 'Calculating…' : 'Calculate scenario'}</button><button className="button button-secondary" type="button" onClick={resetScenario}>Reset scenario</button></div>
      </form>
      {error ? <p role="alert">{error}</p> : null}
      {result ? <section aria-live="polite" className="simulator-result">
        <div className="section-heading"><div><p className="eyebrow">HYPOTHETICAL RESULT</p><h3>Baseline versus modified scenario</h3></div><Badge>{result.input_mode === 'forecast_assisted' ? 'Forecast-assisted' : 'Manual volume'}</Badge></div>
        <div className="simulator-kpis"><div><span>Net revenue</span><strong>BDT {result.revenue_bdt}</strong></div><div><span>Total cost</span><strong>BDT {result.cost_bdt}</strong></div><div><span>Estimated profit</span><strong>BDT {result.estimated_profit_bdt}</strong></div></div>
        {baseline ? <div className="simulator-comparison"><p><strong>Profit change:</strong> BDT {profitDelta(baseline, result)} ({profitPercent(baseline, result)}%)</p><div className="simulator-bars" aria-label="Baseline and modified estimated profit comparison"><i style={{ height: `${barHeight(baseline.estimated_profit_bdt, baseline, result)}%` }}><span>Baseline</span></i><i className="modified" style={{ height: `${barHeight(result.estimated_profit_bdt, baseline, result)}%` }}><span>Modified</span></i></div></div> : null}
        <p>{result.warning}</p>
        {result.input_mode === 'forecast_assisted' && result.forecast_assumption ? <>
          <p>Forecast assumption: {result.forecast_assumption.assumed_volume} units from {result.forecast_assumption.source_method}; model policy {result.forecast_assumption.policy_version}.</p>
          <p>Compared with manual volume, estimated-profit change: BDT {result.comparison?.estimated_profit_bdt}.</p>
        </> : null}
        {result.input_mode === 'manual_fallback' ? <p role="status">Forecast was unavailable or stale, so SellerOS used your manual volume.</p> : null}
        <button className="text-button" type="button" onClick={() => setBaseline(result)}>Set current result as baseline</button>
      </section> : null}
    </Card>
    <section className="simulator-notes" aria-label="Simulator limitations">
      <Card><p className="eyebrow">NOT A FORECAST</p><p>Changing a price cannot imply that sales volume will remain constant. SellerOS will not infer customer demand response, conversion, growth, margin, or profitability from a scenario.</p></Card>
      <Card><p className="eyebrow">NO BUSINESS MUTATION</p><p>A future scenario remains a review-only calculation. It must never update product prices, orders, inventory, or send a message without an explicit seller action through approved workflows.</p></Card>
    </section>
  </>
}

function profitDelta(base: ScenarioResult, current: ScenarioResult) { return (Number(current.estimated_profit_bdt) - Number(base.estimated_profit_bdt)).toFixed(2) }
function profitPercent(base: ScenarioResult, current: ScenarioResult) { const value = Number(base.estimated_profit_bdt); return value === 0 ? 'n/a' : ((Number(current.estimated_profit_bdt) - value) / Math.abs(value) * 100).toFixed(2) }
function barHeight(value: string, base: ScenarioResult, current: ScenarioResult) { const max = Math.max(Math.abs(Number(base.estimated_profit_bdt)), Math.abs(Number(current.estimated_profit_bdt)), 1); return Math.max(4, Math.abs(Number(value)) / max * 100) }
