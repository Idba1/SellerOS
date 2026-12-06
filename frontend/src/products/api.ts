import type { PaginatedResponse } from '../api/types'
import { getApiClient } from '../api/config'

export type Product = {
  id: string
  name: string
  sku: string | null
  category: string | null
  description: string
  brand: string
  supplier_name: string
  selling_price: string
  unit_cost: string | null
  has_variants: boolean
  is_active: boolean
  created_at: string
  updated_at: string
  images: ProductImage[]
}

export type ProductImage = { id: string; mime_type: string; size_bytes: number; width: number; height: number; alt_text: string; is_primary: boolean; display_order: number; created_at: string; updated_at: string }

export function uploadProductImage(productId: string, file: File, altText = '', isPrimary = false) {
  const body = new FormData(); body.append('image', file); body.append('alt_text', altText); body.append('is_primary', String(isPrimary))
  return getApiClient().request(`products/${productId}/images/`, { method: 'POST', body, decode: value => value as ProductImage })
}
export function updateProductImage(productId: string, imageId: string, payload: Partial<Pick<ProductImage, 'alt_text' | 'is_primary' | 'display_order'>>) {
  return getApiClient().request(`products/${productId}/images/${imageId}/`, { method: 'PATCH', body: payload, decode: value => value as ProductImage })
}
export function replaceProductImage(productId: string, imageId: string, file: File, altText = '') {
  const body = new FormData(); body.append('image', file); body.append('alt_text', altText)
  return getApiClient().request(`products/${productId}/images/${imageId}/`, { method: 'PUT', body, decode: value => value as ProductImage })
}
export function deleteProductImage(productId: string, imageId: string) {
  return getApiClient().request(`products/${productId}/images/${imageId}/`, { method: 'DELETE', decode: value => value as undefined })
}
export function productImageContentPath(productId: string, imageId: string) { return `products/${productId}/images/${imageId}/content/` }

export type ProductDetail = Product & {
  variants: Array<{
    id: string
    product_id: string
    name: string
    sku: string | null
    is_active: boolean
    created_at: string
    updated_at: string
  }>
}

export type ProductVariant = ProductDetail['variants'][number]

export type OrderStockOption = {
  id: string
  variant_id: string | null
  variant_name: string | null
  variant_sku: string | null
  available_quantity: number
}

export type OrderProductOption = {
  id: string
  name: string
  sku: string | null
  selling_price: string
  has_variants: boolean
  images: ProductImage[]
  stock_options: OrderStockOption[]
}

export type ProductPayload = Pick<Product, 'name' | 'sku' | 'category' | 'description' | 'brand' | 'supplier_name' | 'selling_price' | 'unit_cost' | 'has_variants' | 'is_active'>

export type ProductSuggestions = {
  result_state: 'available' | 'unavailable'
  method: string
  model_state: string
  evidence_type: string
  evidence_as_of: string | null
  suggestions: Array<{ product_id: string; product_name: string; category: string | null; rank: number; delivered_units: number; delivered_order_count: number; availability: 'in_stock' }>
  limitations: string[]
  unavailable_reason: string | null
}

function isProduct(value: unknown): value is Product {
  return value !== null && typeof value === 'object'
    && 'id' in value && typeof value.id === 'string'
    && 'name' in value && typeof value.name === 'string'
    && 'sku' in value && (typeof value.sku === 'string' || value.sku === null)
    && 'category' in value && (typeof value.category === 'string' || value.category === null)
    && 'description' in value && typeof value.description === 'string'
    && 'brand' in value && typeof value.brand === 'string'
    && 'supplier_name' in value && typeof value.supplier_name === 'string'
    && 'selling_price' in value && typeof value.selling_price === 'string'
    && 'unit_cost' in value && (typeof value.unit_cost === 'string' || value.unit_cost === null)
    && 'has_variants' in value && typeof value.has_variants === 'boolean'
    && 'is_active' in value && typeof value.is_active === 'boolean'
    && 'created_at' in value && typeof value.created_at === 'string'
    && 'updated_at' in value && typeof value.updated_at === 'string'
    && 'images' in value && Array.isArray(value.images)
}

export function decodeProduct(value: unknown): Product {
  if (!isProduct(value)) throw new Error('Invalid product response.')
  return value
}

export function decodeProductDetail(value: unknown): ProductDetail {
  if (!isProduct(value) || !('variants' in value) || !Array.isArray(value.variants)
    || !value.variants.every(variant => variant !== null && typeof variant === 'object'
      && 'id' in variant && typeof variant.id === 'string'
      && 'product_id' in variant && typeof variant.product_id === 'string'
      && 'name' in variant && typeof variant.name === 'string'
      && 'sku' in variant && (typeof variant.sku === 'string' || variant.sku === null)
      && 'is_active' in variant && typeof variant.is_active === 'boolean'
      && 'created_at' in variant && typeof variant.created_at === 'string'
      && 'updated_at' in variant && typeof variant.updated_at === 'string')) {
    throw new Error('Invalid product detail response.')
  }
  return value as ProductDetail
}

export function decodeProductVariant(value: unknown): ProductVariant {
  if (value === null || typeof value !== 'object'
    || !('id' in value) || typeof value.id !== 'string'
    || !('product_id' in value) || typeof value.product_id !== 'string'
    || !('name' in value) || typeof value.name !== 'string'
    || !('is_active' in value) || typeof value.is_active !== 'boolean'
    || !('created_at' in value) || typeof value.created_at !== 'string'
    || !('updated_at' in value) || typeof value.updated_at !== 'string') throw new Error('Invalid product variant response.')
  return value as ProductVariant
}

export function decodeProductPage(value: unknown): PaginatedResponse<Product> {
  if (value === null || typeof value !== 'object' || !('count' in value) || typeof value.count !== 'number'
    || !('next' in value) || (typeof value.next !== 'string' && value.next !== null)
    || !('previous' in value) || (typeof value.previous !== 'string' && value.previous !== null)
    || !('results' in value) || !Array.isArray(value.results) || !value.results.every(isProduct)) {
    throw new Error('Invalid products list response.')
  }
  return value as PaginatedResponse<Product>
}

function isOrderStockOption(value: unknown): value is OrderStockOption {
  return value !== null && typeof value === 'object'
    && 'id' in value && typeof value.id === 'string'
    && 'variant_id' in value && (typeof value.variant_id === 'string' || value.variant_id === null)
    && 'variant_name' in value && (typeof value.variant_name === 'string' || value.variant_name === null)
    && 'variant_sku' in value && (typeof value.variant_sku === 'string' || value.variant_sku === null)
    && 'available_quantity' in value && typeof value.available_quantity === 'number' && value.available_quantity > 0
}

function isOrderProductOption(value: unknown): value is OrderProductOption {
  return value !== null && typeof value === 'object'
    && 'id' in value && typeof value.id === 'string'
    && 'name' in value && typeof value.name === 'string'
    && 'sku' in value && (typeof value.sku === 'string' || value.sku === null)
    && 'selling_price' in value && typeof value.selling_price === 'string'
    && 'has_variants' in value && typeof value.has_variants === 'boolean'
    && 'images' in value && Array.isArray(value.images)
    && 'stock_options' in value && Array.isArray(value.stock_options) && value.stock_options.every(isOrderStockOption)
}

export function decodeOrderProductOptionPage(value: unknown): PaginatedResponse<OrderProductOption> {
  if (value === null || typeof value !== 'object' || !('count' in value) || typeof value.count !== 'number'
    || !('next' in value) || (typeof value.next !== 'string' && value.next !== null)
    || !('previous' in value) || (typeof value.previous !== 'string' && value.previous !== null)
    || !('results' in value) || !Array.isArray(value.results) || !value.results.every(isOrderProductOption)) {
    throw new Error('Invalid order product option response.')
  }
  return value as PaginatedResponse<OrderProductOption>
}

export function decodeProductSuggestions(value: unknown): ProductSuggestions {
  if (value === null || typeof value !== 'object'
    || !('result_state' in value) || (value.result_state !== 'available' && value.result_state !== 'unavailable')
    || !('method' in value) || typeof value.method !== 'string'
    || !('model_state' in value) || typeof value.model_state !== 'string'
    || !('evidence_type' in value) || typeof value.evidence_type !== 'string'
    || !('evidence_as_of' in value) || (typeof value.evidence_as_of !== 'string' && value.evidence_as_of !== null)
    || !('suggestions' in value) || !Array.isArray(value.suggestions)
    || !value.suggestions.every(row => row !== null && typeof row === 'object'
      && 'product_id' in row && typeof row.product_id === 'string'
      && 'product_name' in row && typeof row.product_name === 'string'
      && 'rank' in row && typeof row.rank === 'number'
      && 'delivered_units' in row && typeof row.delivered_units === 'number'
      && 'delivered_order_count' in row && typeof row.delivered_order_count === 'number'
      && 'availability' in row && row.availability === 'in_stock')
    || !('limitations' in value) || !Array.isArray(value.limitations) || !value.limitations.every(item => typeof item === 'string')
    || !('unavailable_reason' in value) || (typeof value.unavailable_reason !== 'string' && value.unavailable_reason !== null)) {
    throw new Error('Invalid product suggestions response.')
  }
  return value as ProductSuggestions
}
