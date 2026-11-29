import { useState, type FormEvent } from 'react'
import { Badge, Card } from '../ui/primitives'
import { getApiClient } from '../api/config'

type ScenarioResult = {
  revenue_bdt: string
  cost_bdt: string
  estimated_profit_bdt: string
  state: 'hypothetical'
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

export function Simulator() {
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

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError('')
    try {
      const response = await getApiClient().request('analytics/scenario/', {
        method: 'POST',
        body: values,
        decode: (value): ScenarioResult => value as ScenarioResult,
      })
      setResult(response ?? null)
    } catch {
      setResult(null)
      setError('Enter finite, nonnegative values. Your store access is also required.')
    }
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
        <button className="button" type="submit">Calculate scenario</button>
      </form>
      {error ? <p role="alert">{error}</p> : null}
      {result ? <section aria-live="polite" className="simulator-result">
        <h3>Hypothetical result</h3>
        <p>Revenue: BDT {result.revenue_bdt}</p>
        <p>Cost: BDT {result.cost_bdt}</p>
        <p>Estimated profit: BDT {result.estimated_profit_bdt}</p>
        <p>{result.warning}</p>
      </section> : null}
    </Card>
    <section className="simulator-notes" aria-label="Simulator limitations">
      <Card><p className="eyebrow">NOT A FORECAST</p><p>Changing a price cannot imply that sales volume will remain constant. SellerOS will not infer customer demand response, conversion, growth, margin, or profitability from a scenario.</p></Card>
      <Card><p className="eyebrow">NO BUSINESS MUTATION</p><p>A future scenario remains a review-only calculation. It must never update product prices, orders, inventory, or send a message without an explicit seller action through approved workflows.</p></Card>
    </section>
  </>
}
