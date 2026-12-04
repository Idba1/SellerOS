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
