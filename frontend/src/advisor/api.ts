export type AdvisorEvidence = {
  source_endpoint: string
  metric_fields: string[]
  scope: string
  period_kind: string
  period_start: string | null
  period_end: string | null
  timezone: string | null
}

export type AdvisorSummary = {
  state: 'grounded' | 'unavailable'
  method: 'deterministic_evidence_templates_v1'
  provider_state: 'disabled'
  period: { start_date: string; end_date: string; store_timezone?: string }
  explanation: string | null
  evidence: AdvisorEvidence[]
  warnings: string[]
  limitations: string[]
  recommendations?: Array<{ title: string; category: string; priority: string; finding: string; metrics: Record<string, string | number>; suggested_action: string; evidence_source: string; limitation: string; href: string }>
  executive_summary?: string
  metrics?: { revenue_bdt: string | null; expenses_bdt: string | null; estimated_profit_bdt: string | null; margin_percent: string | null; delivered_orders: number; delivered_units: number }
  comparison?: { available: boolean; previous_start_date?: string; previous_end_date?: string; revenue_delta_bdt?: string | null; expense_delta_bdt?: string | null; profit_delta_bdt?: string | null }
  charts?: Array<{ date: string; revenue_bdt: string; expenses_bdt: string; estimated_profit_bdt: string }>
  expense_categories?: Array<{ category: string; amount_bdt: string }>
  product_findings?: Array<{ product_id: string; product_name: string; units: number; gross_sales_bdt: string }>
  inventory_findings?: Array<{ product_name: string; quantity_on_hand: number }>
  diagnostics?: { methodology: string; coverage: string; return_accounting: string; provider: string; missing_product_cost_order_count?: number; missing_product_cost_item_count?: number; missing_delivery_cost_order_count?: number }
}

function isStringList(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === 'string')
}

export function decodeAdvisorSummary(value: unknown): AdvisorSummary {
  if (!value || typeof value !== 'object') throw new Error('Invalid advisor response.')
  const response = value as Record<string, unknown>
  const period = response.period
  if ((response.state !== 'grounded' && response.state !== 'unavailable')
    || response.method !== 'deterministic_evidence_templates_v1'
    || response.provider_state !== 'disabled'
    || !period || typeof period !== 'object'
    || typeof (period as Record<string, unknown>).start_date !== 'string'
    || typeof (period as Record<string, unknown>).end_date !== 'string'
    || (response.explanation !== null && typeof response.explanation !== 'string')
    || !isStringList(response.warnings)
    || !isStringList(response.limitations)
    || !Array.isArray(response.evidence)) {
    throw new Error('Invalid advisor response.')
  }
  const evidence = response.evidence as AdvisorEvidence[]
  if (!evidence.every((item) => item && typeof item === 'object'
    && typeof item.source_endpoint === 'string'
    && isStringList(item.metric_fields)
    && typeof item.scope === 'string'
    && typeof item.period_kind === 'string'
    && (item.period_start === null || typeof item.period_start === 'string')
    && (item.period_end === null || typeof item.period_end === 'string')
    && (item.timezone === null || typeof item.timezone === 'string'))) {
    throw new Error('Invalid advisor response.')
  }
  return response as unknown as AdvisorSummary
}
