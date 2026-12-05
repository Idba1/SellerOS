export type ForecastResponse = {
  product_id: string
  as_of: string
  horizon_days: number
  result_state: 'available' | 'unavailable'
  observed_history: { start_date: string | null; end_date: string; coverage_state: 'complete' | 'unknown'; observed_day_count: number; observations?: Array<{ date: string; units: number }> }
  source: { kind: 'deterministic_baseline'; method: string; research_only: boolean } | null
  eligibility: { eligible: boolean; reasons: string[] }
  estimates: Array<{ horizon_day: number; target_date: string; predicted_units: number }>
  interval: null
  model: { policy_version: string; artifact_id: null; model_version: null; provenance: string; ml_artifact_state: string }
  warnings: string[]
  evaluation?: { fold_count: number; baseline_mae: number | null; candidate_mae: number | null; baseline_rmse: number | null; candidate_rmse: number | null; selected_method?: string | null; selected_mae?: number | null; selected_rmse?: number | null } | null
}

export function decodeForecast(value: unknown): ForecastResponse {
  if (value === null || typeof value !== 'object') throw new Error('Invalid forecast response.')
  const item = value as Record<string, unknown>
  if (typeof item.product_id !== 'string' || typeof item.as_of !== 'string' || item.horizon_days !== 7
    || (item.result_state !== 'available' && item.result_state !== 'unavailable')
    || !Array.isArray(item.estimates) || !Array.isArray(item.warnings)
    || item.warnings.some(warning => typeof warning !== 'string')
    || item.eligibility === null || typeof item.eligibility !== 'object'
    || item.observed_history === null || typeof item.observed_history !== 'object'
    || item.model === null || typeof item.model !== 'object') throw new Error('Invalid forecast response.')
  const eligibility = item.eligibility as Record<string, unknown>
  const history = item.observed_history as Record<string, unknown>
  if (typeof eligibility.eligible !== 'boolean' || !Array.isArray(eligibility.reasons) || eligibility.reasons.some(reason => typeof reason !== 'string')
    || typeof history.end_date !== 'string' || (history.start_date !== null && typeof history.start_date !== 'string')
    || (history.coverage_state !== 'complete' && history.coverage_state !== 'unknown') || typeof history.observed_day_count !== 'number') throw new Error('Invalid forecast response.')
  if (!item.estimates.every(row => row !== null && typeof row === 'object' && typeof (row as Record<string, unknown>).horizon_day === 'number'
    && typeof (row as Record<string, unknown>).target_date === 'string' && typeof (row as Record<string, unknown>).predicted_units === 'number')) throw new Error('Invalid forecast response.')
  return value as ForecastResponse
}
