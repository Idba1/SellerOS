import { useEffect, useState, type FormEvent } from 'react'
import { Badge, Card } from '../ui/primitives'
import { getApiClient } from '../api/config'
import { decodeProductPage, type Product } from '../products/api'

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
    } catch {
      setResult(null)
      setError('Enter finite, nonnegative values and a valid forecast reference for your authorized store.')
    } finally { setSubmitting(false) }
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
        {fields.map(([key, label]) => <label key={key}>{label}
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
        <button className="button" type="submit" disabled={submitting || (useForecast && !forecastProductId)}>{submitting ? 'Calculating…' : 'Calculate scenario'}</button>
      </form>
      {error ? <p role="alert">{error}</p> : null}
      {result ? <section aria-live="polite" className="simulator-result">
        <h3>Hypothetical result</h3>
        <p>Revenue: BDT {result.revenue_bdt}</p>
        <p>Cost: BDT {result.cost_bdt}</p>
        <p>Estimated profit: BDT {result.estimated_profit_bdt}</p>
        <p>{result.warning}</p>
        {result.input_mode === 'forecast_assisted' && result.forecast_assumption ? <>
          <p>Forecast assumption: {result.forecast_assumption.assumed_volume} units from {result.forecast_assumption.source_method}; model policy {result.forecast_assumption.policy_version}.</p>
          <p>Compared with manual volume, estimated-profit change: BDT {result.comparison?.estimated_profit_bdt}.</p>
        </> : null}
        {result.input_mode === 'manual_fallback' ? <p role="status">Forecast was unavailable or stale, so SellerOS used your manual volume.</p> : null}
      </section> : null}
    </Card>
    <section className="simulator-notes" aria-label="Simulator limitations">
      <Card><p className="eyebrow">NOT A FORECAST</p><p>Changing a price cannot imply that sales volume will remain constant. SellerOS will not infer customer demand response, conversion, growth, margin, or profitability from a scenario.</p></Card>
      <Card><p className="eyebrow">NO BUSINESS MUTATION</p><p>A future scenario remains a review-only calculation. It must never update product prices, orders, inventory, or send a message without an explicit seller action through approved workflows.</p></Card>
    </section>
  </>
}
