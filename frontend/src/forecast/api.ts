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

export type CatalogueForecastRow = {
  product_id: string
  name: string
  sku: string | null
  category: string | null
  is_active: boolean
  selling_price: string
  unit_cost: string | null
  image: { id: string; mime_type: string; alt_text: string; is_primary: boolean } | null
  stock_on_hand: number
  result_state: 'available' | 'unavailable'
  coverage_state: 'complete' | 'unknown'
  observed_day_count: number
  eligibility: { eligible: boolean; reasons: string[] }
  estimates: Array<{ horizon_day: number; target_date: string; predicted_units: number }>
  seven_day_total: number
  average_daily_units: number | null
  method: string | null
  warnings: string[]
}

export type CatalogueForecastOverview = {
  count: number
  next: string | null
  previous: string | null
  results: CatalogueForecastRow[]
  summary: { total_products: number; eligible_products: number; available_forecasts: number; nonzero_forecasts: number; genuine_zero_forecasts: number; unavailable_forecasts: number; stock_attention_products: number }
  as_of: string
  mode: 'historical_demo' | 'current'
  horizon_days: number
  forecast_window: { start_date: string; end_date: string }
  limitations: string[]
}

export function decodeCatalogueForecastOverview(value: unknown): CatalogueForecastOverview {
  if (value === null || typeof value !== 'object') throw new Error('Invalid catalogue forecast response.')
  const item = value as Record<string, unknown>
  if (typeof item.count !== 'number' || !Array.isArray(item.results) || typeof item.as_of !== 'string' || item.horizon_days !== 7 || item.summary === null || typeof item.summary !== 'object') throw new Error('Invalid catalogue forecast response.')
  const summary = item.summary as Record<string, unknown>
  const summaryKeys = ['total_products', 'eligible_products', 'available_forecasts', 'nonzero_forecasts', 'genuine_zero_forecasts', 'unavailable_forecasts', 'stock_attention_products']
  if (summaryKeys.some(key => typeof summary[key] !== 'number')) throw new Error('Invalid catalogue forecast response.')
  if (!item.results.every(row => row !== null && typeof row === 'object' && typeof (row as Record<string, unknown>).product_id === 'string' && typeof (row as Record<string, unknown>).name === 'string' && ((row as Record<string, unknown>).result_state === 'available' || (row as Record<string, unknown>).result_state === 'unavailable'))) throw new Error('Invalid catalogue forecast response.')
  return value as CatalogueForecastOverview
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
