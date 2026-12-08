import type { PaginatedResponse } from '../api/types'

export type Customer = {
  id: string
  display_name: string
  phone: string | null
  email: string | null
  acquisition_channel: string
  duplicate_contact_warning: boolean
  created_at: string
  updated_at: string
}

export type CustomerHistory = {
  purchase_count: number
  last_purchase_at: string | null
  total_spend: string
  products?: CustomerHistoryProduct[]
  orders?: CustomerHistoryOrder[]
}
export type CustomerHistoryProduct = { product_id: string; product_name: string; sku: string | null; quantity: number; merchandise_spend: string }
export type CustomerHistoryOrder = { order_id: string; status: string; delivered_at: string; merchandise_spend: string; items: CustomerHistoryProduct[] }

export type CustomerPayload = Pick<Customer, 'display_name' | 'phone' | 'email' | 'acquisition_channel'>

export type ResearchPredictionScore = {
  probability: number
  probability_type: 'synthetic_research_estimate'
  horizon_days: number
  model_identity: string
  qualification_state: 'research_unqualified'
}

export type CustomerPredictionResearchDemo = {
  state: 'synthetic_research_demo'
  as_of: string
  provenance: 'synthetic_research'
  models: Record<'repeat_purchase' | 'inactivity_risk' | 'estimated_90_day_revenue', { identity: string; version: string; artifact_state: string }>
  predictions: Array<{
    synthetic_subject: string
    eligibility: { state: string; reason: string }
    feature_summary: { prior_purchase_count: number; prior_delivered_revenue_bdt: string; recency_days: number }
    repeat_purchase: ResearchPredictionScore
    inactivity_risk: ResearchPredictionScore
    estimated_90_day_revenue: {
      estimated_revenue_bdt: string
      target_definition: 'estimated_90_day_eligible_delivered_revenue'
      currency_code: 'BDT'
      horizon_days: 90
      model_identity: string
      estimate_type: 'synthetic_research_estimate'
      qualification_state: 'research_unqualified'
    }
    exploratory_rfm_cluster: string
  }>
  limitations: string[]
  rfm_clustering: { model_identity: string; selected_k: number; provenance: 'synthetic_research'; evaluation: { silhouette: number; davies_bouldin: number; seed_stability_ari: number; temporal_stability_ari: number }; profiles: Array<{ label: string; customer_count: number; mean_recency_days: number; mean_purchase_count: number; mean_delivered_revenue_bdt: string }>; assignment_state: 'synthetic_research_unqualified' }
}

function isCustomer(value: unknown): value is Customer {
  return value !== null && typeof value === 'object'
    && 'id' in value && typeof value.id === 'string'
    && 'display_name' in value && typeof value.display_name === 'string'
    && 'phone' in value && (typeof value.phone === 'string' || value.phone === null)
    && 'email' in value && (typeof value.email === 'string' || value.email === null)
    && 'acquisition_channel' in value && typeof value.acquisition_channel === 'string'
    && 'duplicate_contact_warning' in value && typeof value.duplicate_contact_warning === 'boolean'
    && 'created_at' in value && typeof value.created_at === 'string'
    && 'updated_at' in value && typeof value.updated_at === 'string'
}

export function decodeCustomer(value: unknown): Customer { if (!isCustomer(value)) throw new Error('Invalid customer response.'); return value }
export function decodeCustomerPage(value: unknown): PaginatedResponse<Customer> {
  if (value === null || typeof value !== 'object' || !('count' in value) || typeof value.count !== 'number'
    || !('next' in value) || (typeof value.next !== 'string' && value.next !== null)
    || !('previous' in value) || (typeof value.previous !== 'string' && value.previous !== null)
    || !('results' in value) || !Array.isArray(value.results) || !value.results.every(isCustomer)) throw new Error('Invalid customer list response.')
  return value as PaginatedResponse<Customer>
}
export function decodeCustomerHistory(value: unknown): CustomerHistory {
  if (value === null || typeof value !== 'object' || !('purchase_count' in value) || typeof value.purchase_count !== 'number'
    || !('last_purchase_at' in value) || (typeof value.last_purchase_at !== 'string' && value.last_purchase_at !== null)
    || !('total_spend' in value) || typeof value.total_spend !== 'string') throw new Error('Invalid customer purchase history response.')
  return value as CustomerHistory
}
export function decodeCustomerHistoryDetail(value: unknown): CustomerHistory {
  if (value === null || typeof value !== 'object' || !('purchase_count' in value) || typeof value.purchase_count !== 'number'
    || !('last_purchase_at' in value) || (typeof value.last_purchase_at !== 'string' && value.last_purchase_at !== null)
    || !('total_spend' in value) || typeof value.total_spend !== 'string'
    || !('products' in value) || !Array.isArray(value.products) || !('orders' in value) || !Array.isArray(value.orders)) throw new Error('Invalid detailed customer history response.')
  const isProduct = (item: unknown): item is CustomerHistoryProduct => item !== null && typeof item === 'object'
    && 'product_id' in item && typeof item.product_id === 'string' && 'product_name' in item && typeof item.product_name === 'string'
    && 'sku' in item && (typeof item.sku === 'string' || item.sku === null) && 'quantity' in item && typeof item.quantity === 'number'
    && 'merchandise_spend' in item && typeof item.merchandise_spend === 'string'
  if (!value.products.every(isProduct)) throw new Error('Invalid detailed customer products response.')
  for (const order of value.orders) {
    if (order === null || typeof order !== 'object' || !('order_id' in order) || typeof order.order_id !== 'string' || !('status' in order) || typeof order.status !== 'string' || !('delivered_at' in order) || typeof order.delivered_at !== 'string' || !('merchandise_spend' in order) || typeof order.merchandise_spend !== 'string' || !('items' in order) || !Array.isArray(order.items) || !order.items.every(isProduct)) throw new Error('Invalid detailed customer orders response.')
  }
  return value as CustomerHistory
}
export function decodeCustomerPredictionResearchDemo(value: unknown): CustomerPredictionResearchDemo {
  if (value === null || typeof value !== 'object' || !('state' in value) || value.state !== 'synthetic_research_demo'
    || !('provenance' in value) || value.provenance !== 'synthetic_research' || !('predictions' in value) || !Array.isArray(value.predictions)
    || !('limitations' in value) || !Array.isArray(value.limitations) || !value.limitations.every(item => typeof item === 'string')) throw new Error('Invalid customer-prediction research response.')
  for (const prediction of value.predictions) {
    if (prediction === null || typeof prediction !== 'object' || !('synthetic_subject' in prediction) || typeof prediction.synthetic_subject !== 'string'
      || !('repeat_purchase' in prediction) || !('inactivity_risk' in prediction) || !('estimated_90_day_revenue' in prediction) || !('exploratory_rfm_cluster' in prediction) || typeof prediction.exploratory_rfm_cluster !== 'string') throw new Error('Invalid customer-prediction research row.')
    for (const score of [prediction.repeat_purchase, prediction.inactivity_risk]) {
      if (score === null || typeof score !== 'object' || !('probability' in score) || typeof score.probability !== 'number' || score.probability < 0 || score.probability > 1
        || !('horizon_days' in score) || typeof score.horizon_days !== 'number' || !('model_identity' in score) || typeof score.model_identity !== 'string'
        || !('qualification_state' in score) || score.qualification_state !== 'research_unqualified') throw new Error('Invalid customer-prediction research score.')
    }
    const value = prediction.estimated_90_day_revenue
    if (value === null || typeof value !== 'object' || !('estimated_revenue_bdt' in value) || typeof value.estimated_revenue_bdt !== 'string'
      || !('currency_code' in value) || value.currency_code !== 'BDT' || !('horizon_days' in value) || value.horizon_days !== 90
      || !('qualification_state' in value) || value.qualification_state !== 'research_unqualified') throw new Error('Invalid customer-value research estimate.')
  }
  if (!('rfm_clustering' in value) || value.rfm_clustering === null || typeof value.rfm_clustering !== 'object' || !('selected_k' in value.rfm_clustering) || typeof value.rfm_clustering.selected_k !== 'number' || !('profiles' in value.rfm_clustering) || !Array.isArray(value.rfm_clustering.profiles)) throw new Error('Invalid RFM research response.')
  return value as CustomerPredictionResearchDemo
}
