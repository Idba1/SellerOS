import assert from 'node:assert/strict'
import { decodeProfitSummary } from './contract.ts'

const valid = {
  period: { start_date: '2026-08-01', end_date: '2026-08-31', start: '2026-08-01T00:00:00+06:00', end_exclusive: '2026-09-01T00:00:00+06:00', store_timezone: 'Asia/Dhaka' },
  totals: { gross_revenue_before_reversals: '0.00', discounts_before_reversals: '0.00', net_revenue_before_reversals: '0.00', net_revenue: '0.00', product_cost: '0.00', seller_delivery_cost: '0.00', recorded_operating_cost: '0.00', estimated_operational_profit: '0.00', estimated_profit_margin_percent: null },
  activity: { delivered_order_count: 0, delivered_units: 0, contribution_event_count: 0 },
  completeness: { status: 'complete', profit_available: true, missing_product_cost_order_count: 0, missing_product_cost_item_count: 0, missing_delivery_cost_order_count: 0, affected_order_count: 0, affected_order_ids: [], affected_orders: [], affected_products: [], warnings: [] },
  calculation_basis: { formula: 'net revenue - product cost - seller delivery cost - recorded operating cost', revenue: 'recorded', product_cost: 'recorded', delivery_cost: 'recorded', return_refund: 'recorded', operating_expenses: 'recorded', rounding: 'Decimal', excluded_components: [] },
  included_records: { order_events: [], expenses: [] },
}

const decoded = decodeProfitSummary(valid)
assert.deepEqual(decoded.completeness.affected_order_ids, [])
assert.equal(decoded.totals.estimated_operational_profit, '0.00')
assert.throws(() => decodeProfitSummary({ ...valid, completeness: { ...valid.completeness, affected_order_ids: undefined } }), /affected_order_ids/)
assert.throws(() => decodeProfitSummary({ ...valid, totals: { ...valid.totals, net_revenue: 'NaN' } }), /finite monetary string/)
console.log('profit contract decoder checks passed')
