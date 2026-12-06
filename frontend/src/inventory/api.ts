import type { PaginatedResponse } from '../api/types'

export type StockUnit = {
  id: string
  product_id: string
  product_name: string
  product_sku: string | null
  variant_id: string | null
  variant_name: string | null
  quantity_on_hand: number
  low_stock_threshold: number | null
  is_low_stock: boolean
  updated_at: string
  last_movement_at: string | null
  last_movement_type: string | null
}

export type InventoryMovement = {
  id: string
  stock_unit_id: string
  movement_type: string
  quantity_delta: number
  reason: string | null
  created_by_id: string
  reversal_of_id: string | null
  occurred_at: string
  order_id: string | null
}

export type InventoryRisk = {
  stock_unit_id: string
  horizon_days: number
  estimated_demand_units: string | null
  risk_type: string
  risk_probability: null
  days_of_cover: number | null
  projected_stockout_day: number | null
  model_source: { kind: string; policy_version: string | null; live_model_state: string }
  uncertainty: string
  unavailable_reasons: string[]
}
export type InventorySummary = { matching_stock_units: number; low_stock_units: number; out_of_stock_units: number; without_threshold_units: number }

function isStockUnit(value: unknown): value is StockUnit {
  return value !== null && typeof value === 'object'
    && 'id' in value && typeof value.id === 'string'
    && 'product_id' in value && typeof value.product_id === 'string'
    && 'product_name' in value && typeof value.product_name === 'string'
    && 'product_sku' in value && (typeof value.product_sku === 'string' || value.product_sku === null)
    && 'variant_id' in value && (typeof value.variant_id === 'string' || value.variant_id === null)
    && 'variant_name' in value && (typeof value.variant_name === 'string' || value.variant_name === null)
    && 'quantity_on_hand' in value && typeof value.quantity_on_hand === 'number'
    && 'low_stock_threshold' in value && (typeof value.low_stock_threshold === 'number' || value.low_stock_threshold === null)
    && 'is_low_stock' in value && typeof value.is_low_stock === 'boolean'
    && 'updated_at' in value && typeof value.updated_at === 'string'
    && 'last_movement_at' in value && (typeof value.last_movement_at === 'string' || value.last_movement_at === null)
    && 'last_movement_type' in value && (typeof value.last_movement_type === 'string' || value.last_movement_type === null)
}

export function decodeStockUnit(value: unknown): StockUnit {
  if (!isStockUnit(value)) throw new Error('Invalid inventory stock-unit response.')
  return value
}

function isMovement(value: unknown): value is InventoryMovement {
  return value !== null && typeof value === 'object'
    && 'id' in value && typeof value.id === 'string'
    && 'stock_unit_id' in value && typeof value.stock_unit_id === 'string'
    && 'movement_type' in value && typeof value.movement_type === 'string'
    && 'quantity_delta' in value && typeof value.quantity_delta === 'number'
    && 'reason' in value && (typeof value.reason === 'string' || value.reason === null)
    && 'created_by_id' in value && typeof value.created_by_id === 'string'
    && 'reversal_of_id' in value && (typeof value.reversal_of_id === 'string' || value.reversal_of_id === null)
    && 'occurred_at' in value && typeof value.occurred_at === 'string'
    && 'order_id' in value && (typeof value.order_id === 'string' || value.order_id === null)
}

function decodePage<T>(value: unknown, isItem: (item: unknown) => item is T, label: string): PaginatedResponse<T> {
  if (value === null || typeof value !== 'object' || !('count' in value) || typeof value.count !== 'number'
    || !('next' in value) || (typeof value.next !== 'string' && value.next !== null)
    || !('previous' in value) || (typeof value.previous !== 'string' && value.previous !== null)
    || !('results' in value) || !Array.isArray(value.results) || !value.results.every(isItem)) {
    throw new Error(`Invalid ${label} response.`)
  }
  return value as PaginatedResponse<T>
}

export function decodeStockUnitPage(value: unknown) { const page = decodePage(value, isStockUnit, 'inventory list') as PaginatedResponse<StockUnit> & { summary?: InventorySummary }; if (!page.summary || !['matching_stock_units', 'low_stock_units', 'out_of_stock_units', 'without_threshold_units'].every(key => typeof page.summary?.[key as keyof InventorySummary] === 'number')) throw new Error('Invalid inventory summary response.'); return page as PaginatedResponse<StockUnit> & { summary: InventorySummary } }
export function decodeMovementPage(value: unknown) { return decodePage(value, isMovement, 'inventory movement list') }
export function decodeMovement(value: unknown): InventoryMovement { if (!isMovement(value)) throw new Error('Invalid inventory adjustment response.'); return value }
export function decodeInventoryRisk(value: unknown): InventoryRisk {
  if (value === null || typeof value !== 'object') throw new Error('Invalid inventory risk response.')
  const item = value as Record<string, unknown>
  if (typeof item.stock_unit_id !== 'string' || typeof item.horizon_days !== 'number' || (typeof item.estimated_demand_units !== 'string' && item.estimated_demand_units !== null) || typeof item.risk_type !== 'string' || item.risk_probability !== null || (typeof item.days_of_cover !== 'number' && item.days_of_cover !== null) || (typeof item.projected_stockout_day !== 'number' && item.projected_stockout_day !== null) || !Array.isArray(item.unavailable_reasons) || item.unavailable_reasons.some(reason => typeof reason !== 'string') || item.model_source === null || typeof item.model_source !== 'object' || typeof item.uncertainty !== 'string') throw new Error('Invalid inventory risk response.')
  return value as InventoryRisk
}
