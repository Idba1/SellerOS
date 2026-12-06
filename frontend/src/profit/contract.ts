export type ProfitSummary = {
  period: { start_date: string; end_date: string; start: string; end_exclusive: string; store_timezone: string }
  totals: {
    gross_revenue_before_reversals: string | null
    discounts_before_reversals: string | null
    net_revenue_before_reversals: string | null
    net_revenue: string | null
    product_cost: string | null
    seller_delivery_cost: string | null
    recorded_operating_cost: string | null
    estimated_operational_profit: string | null
    estimated_profit_margin_percent: string | null
  }
  activity: { delivered_order_count: number; delivered_units: number; contribution_event_count: number }
  completeness: {
    status: string
    profit_available: boolean
    missing_product_cost_order_count: number
    missing_product_cost_item_count: number
    missing_delivery_cost_order_count: number
    affected_order_count: number
    affected_order_ids: string[]
    affected_orders: Array<{
      order_id: string
      reference: string
      occurred_at: string | null
      missing_product_cost_item_count: number
      missing_delivery_cost: boolean
    }>
    affected_products: Array<{
      product_id: string
      name: string
      sku: string | null
      missing_item_count: number
    }>
    warnings: string[]
  }
  calculation_basis: {
    formula: string
    revenue: string
    product_cost: string
    delivery_cost: string
    return_refund: string
    operating_expenses: string
    rounding: string
    excluded_components: string[]
  }
  included_records: {
    order_events: Array<{
      event_id: string
      occurred_at: string
      order_id: string
      contribution_type: string
      net_revenue_contribution: string | null
      product_cost_contribution: string | null
      seller_delivery_cost_contribution: string | null
      estimated_contribution_before_operating_expenses: string | null
      completeness_status: string
    }>
    expenses: Array<{ expense_id: string; incurred_on: string; amount: string; category: string }>
  }
}

type ObjectLike = Record<string, unknown>

function object(value: unknown, label: string): ObjectLike {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) throw new Error(`Invalid profit response: ${label} must be an object.`)
  return value as ObjectLike
}

function field(source: ObjectLike, name: string, label: string): unknown {
  if (!(name in source)) throw new Error(`Invalid profit response: ${label}.${name} is missing.`)
  return source[name]
}

function string(value: unknown, label: string): string {
  if (typeof value !== 'string' || value.trim() === '') throw new Error(`Invalid profit response: ${label} must be a non-empty string.`)
  return value
}

function dateString(value: unknown, label: string): string {
  const result = string(value, label)
  if (!/^\d{4}-\d{2}-\d{2}$/.test(result)) throw new Error(`Invalid profit response: ${label} must be an ISO date.`)
  return result
}

function money(value: unknown, label: string): string | null {
  if (value === null) return null
  const result = string(value, label)
  if (!Number.isFinite(Number(result))) throw new Error(`Invalid profit response: ${label} must be a finite monetary string.`)
  return result
}

function requiredMoney(value: unknown, label: string): string {
  const result = money(value, label)
  if (result === null) throw new Error(`Invalid profit response: ${label} cannot be null.`)
  return result
}

function count(value: unknown, label: string): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < 0) throw new Error(`Invalid profit response: ${label} must be a non-negative integer.`)
  return value
}

function boolean(value: unknown, label: string): boolean {
  if (typeof value !== 'boolean') throw new Error(`Invalid profit response: ${label} must be boolean.`)
  return value
}

function strings(value: unknown, label: string): string[] {
  if (!Array.isArray(value) || !value.every(item => typeof item === 'string')) throw new Error(`Invalid profit response: ${label} must be a string array.`)
  return value
}

function nullableString(value: unknown, label: string): string | null {
  if (value === null) return null
  return string(value, label)
}

function decodeAffectedOrders(value: unknown): ProfitSummary['completeness']['affected_orders'] {
  if (!Array.isArray(value)) throw new Error('Invalid profit response: completeness.affected_orders must be an array.')
  return value.map((entry, index) => {
    const row = object(entry, `completeness.affected_orders[${index}]`)
    return {
      order_id: string(field(row, 'order_id', `completeness.affected_orders[${index}]`), `completeness.affected_orders[${index}].order_id`),
      reference: string(field(row, 'reference', `completeness.affected_orders[${index}]`), `completeness.affected_orders[${index}].reference`),
      occurred_at: nullableString(field(row, 'occurred_at', `completeness.affected_orders[${index}]`), `completeness.affected_orders[${index}].occurred_at`),
      missing_product_cost_item_count: count(field(row, 'missing_product_cost_item_count', `completeness.affected_orders[${index}]`), `completeness.affected_orders[${index}].missing_product_cost_item_count`),
      missing_delivery_cost: boolean(field(row, 'missing_delivery_cost', `completeness.affected_orders[${index}]`), `completeness.affected_orders[${index}].missing_delivery_cost`),
    }
  })
}

function decodeAffectedProducts(value: unknown): ProfitSummary['completeness']['affected_products'] {
  if (!Array.isArray(value)) throw new Error('Invalid profit response: completeness.affected_products must be an array.')
  return value.map((entry, index) => {
    const row = object(entry, `completeness.affected_products[${index}]`)
    return {
      product_id: string(field(row, 'product_id', `completeness.affected_products[${index}]`), `completeness.affected_products[${index}].product_id`),
      name: string(field(row, 'name', `completeness.affected_products[${index}]`), `completeness.affected_products[${index}].name`),
      sku: nullableString(field(row, 'sku', `completeness.affected_products[${index}]`), `completeness.affected_products[${index}].sku`),
      missing_item_count: count(field(row, 'missing_item_count', `completeness.affected_products[${index}]`), `completeness.affected_products[${index}].missing_item_count`),
    }
  })
}

function decodeOrderEvents(value: unknown): ProfitSummary['included_records']['order_events'] {
  if (!Array.isArray(value)) throw new Error('Invalid profit response: included_records.order_events must be an array.')
  return value.map((entry, index) => {
    const row = object(entry, `included_records.order_events[${index}]`)
    return {
      event_id: string(field(row, 'event_id', `included_records.order_events[${index}]`), `included_records.order_events[${index}].event_id`),
      occurred_at: string(field(row, 'occurred_at', `included_records.order_events[${index}]`), `included_records.order_events[${index}].occurred_at`),
      order_id: string(field(row, 'order_id', `included_records.order_events[${index}]`), `included_records.order_events[${index}].order_id`),
      contribution_type: string(field(row, 'contribution_type', `included_records.order_events[${index}]`), `included_records.order_events[${index}].contribution_type`),
      net_revenue_contribution: money(field(row, 'net_revenue_contribution', `included_records.order_events[${index}]`), `included_records.order_events[${index}].net_revenue_contribution`),
      product_cost_contribution: money(field(row, 'product_cost_contribution', `included_records.order_events[${index}]`), `included_records.order_events[${index}].product_cost_contribution`),
      seller_delivery_cost_contribution: money(field(row, 'seller_delivery_cost_contribution', `included_records.order_events[${index}]`), `included_records.order_events[${index}].seller_delivery_cost_contribution`),
      estimated_contribution_before_operating_expenses: money(field(row, 'estimated_contribution_before_operating_expenses', `included_records.order_events[${index}]`), `included_records.order_events[${index}].estimated_contribution_before_operating_expenses`),
      completeness_status: string(field(row, 'completeness_status', `included_records.order_events[${index}]`), `included_records.order_events[${index}].completeness_status`),
    }
  })
}

function decodeExpenses(value: unknown): ProfitSummary['included_records']['expenses'] {
  if (!Array.isArray(value)) throw new Error('Invalid profit response: included_records.expenses must be an array.')
  return value.map((entry, index) => {
    const row = object(entry, `included_records.expenses[${index}]`)
    return {
      expense_id: string(field(row, 'expense_id', `included_records.expenses[${index}]`), `included_records.expenses[${index}].expense_id`),
      incurred_on: dateString(field(row, 'incurred_on', `included_records.expenses[${index}]`), `included_records.expenses[${index}].incurred_on`),
      amount: requiredMoney(field(row, 'amount', `included_records.expenses[${index}]`), `included_records.expenses[${index}].amount`),
      category: string(field(row, 'category', `included_records.expenses[${index}]`), `included_records.expenses[${index}].category`),
    }
  })
}

export function decodeProfitSummary(value: unknown): ProfitSummary {
  const root = object(value, 'root')
  const period = object(field(root, 'period', 'root'), 'period')
  const totals = object(field(root, 'totals', 'root'), 'totals')
  const activity = object(field(root, 'activity', 'root'), 'activity')
  const completeness = object(field(root, 'completeness', 'root'), 'completeness')
  const basis = object(field(root, 'calculation_basis', 'root'), 'calculation_basis')
  const included = object(field(root, 'included_records', 'root'), 'included_records')
  const decodedTotals = {
    gross_revenue_before_reversals: money(field(totals, 'gross_revenue_before_reversals', 'totals'), 'totals.gross_revenue_before_reversals'),
    discounts_before_reversals: money(field(totals, 'discounts_before_reversals', 'totals'), 'totals.discounts_before_reversals'),
    net_revenue_before_reversals: money(field(totals, 'net_revenue_before_reversals', 'totals'), 'totals.net_revenue_before_reversals'),
    net_revenue: money(field(totals, 'net_revenue', 'totals'), 'totals.net_revenue'),
    product_cost: money(field(totals, 'product_cost', 'totals'), 'totals.product_cost'),
    seller_delivery_cost: money(field(totals, 'seller_delivery_cost', 'totals'), 'totals.seller_delivery_cost'),
    recorded_operating_cost: money(field(totals, 'recorded_operating_cost', 'totals'), 'totals.recorded_operating_cost'),
    estimated_operational_profit: money(field(totals, 'estimated_operational_profit', 'totals'), 'totals.estimated_operational_profit'),
    estimated_profit_margin_percent: money(field(totals, 'estimated_profit_margin_percent', 'totals'), 'totals.estimated_profit_margin_percent'),
  }
  const decodedCompleteness = {
    status: string(field(completeness, 'status', 'completeness'), 'completeness.status'),
    profit_available: boolean(field(completeness, 'profit_available', 'completeness'), 'completeness.profit_available'),
    missing_product_cost_order_count: count(field(completeness, 'missing_product_cost_order_count', 'completeness'), 'completeness.missing_product_cost_order_count'),
    missing_product_cost_item_count: count(field(completeness, 'missing_product_cost_item_count', 'completeness'), 'completeness.missing_product_cost_item_count'),
    missing_delivery_cost_order_count: count(field(completeness, 'missing_delivery_cost_order_count', 'completeness'), 'completeness.missing_delivery_cost_order_count'),
    affected_order_count: count(field(completeness, 'affected_order_count', 'completeness'), 'completeness.affected_order_count'),
    affected_order_ids: strings(field(completeness, 'affected_order_ids', 'completeness'), 'completeness.affected_order_ids'),
    affected_orders: decodeAffectedOrders(field(completeness, 'affected_orders', 'completeness')),
    affected_products: decodeAffectedProducts(field(completeness, 'affected_products', 'completeness')),
    warnings: strings(field(completeness, 'warnings', 'completeness'), 'completeness.warnings'),
  }
  return {
    period: {
      start_date: dateString(field(period, 'start_date', 'period'), 'period.start_date'),
      end_date: dateString(field(period, 'end_date', 'period'), 'period.end_date'),
      start: string(field(period, 'start', 'period'), 'period.start'),
      end_exclusive: string(field(period, 'end_exclusive', 'period'), 'period.end_exclusive'),
      store_timezone: string(field(period, 'store_timezone', 'period'), 'period.store_timezone'),
    },
    totals: decodedTotals,
    activity: {
      delivered_order_count: count(field(activity, 'delivered_order_count', 'activity'), 'activity.delivered_order_count'),
      delivered_units: count(field(activity, 'delivered_units', 'activity'), 'activity.delivered_units'),
      contribution_event_count: count(field(activity, 'contribution_event_count', 'activity'), 'activity.contribution_event_count'),
    },
    completeness: decodedCompleteness,
    calculation_basis: {
      formula: string(field(basis, 'formula', 'calculation_basis'), 'calculation_basis.formula'),
      revenue: string(field(basis, 'revenue', 'calculation_basis'), 'calculation_basis.revenue'),
      product_cost: string(field(basis, 'product_cost', 'calculation_basis'), 'calculation_basis.product_cost'),
      delivery_cost: string(field(basis, 'delivery_cost', 'calculation_basis'), 'calculation_basis.delivery_cost'),
      return_refund: string(field(basis, 'return_refund', 'calculation_basis'), 'calculation_basis.return_refund'),
      operating_expenses: string(field(basis, 'operating_expenses', 'calculation_basis'), 'calculation_basis.operating_expenses'),
      rounding: string(field(basis, 'rounding', 'calculation_basis'), 'calculation_basis.rounding'),
      excluded_components: strings(field(basis, 'excluded_components', 'calculation_basis'), 'calculation_basis.excluded_components'),
    },
    included_records: {
      order_events: decodeOrderEvents(field(included, 'order_events', 'included_records')),
      expenses: decodeExpenses(field(included, 'expenses', 'included_records')),
    },
  }
}
