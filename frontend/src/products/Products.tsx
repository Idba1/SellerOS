import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { ApiClientError } from '../api/client'
import { getApiClient } from '../api/config'
import { getAuthSession } from '../auth/session'
import { Badge, Card } from '../ui/primitives'
import { ConfirmationDialog } from '../components/ConfirmationDialog'
import { Autocomplete } from '../ui/Autocomplete'
import { useToast } from '../components/Toast'
import { safeOperationError } from '../api/errors'
import { decodeProduct, decodeProductDetail, decodeProductPage, decodeProductSuggestions, decodeProductVariant, productImageContentPath, uploadProductImage, replaceProductImage, updateProductImage, deleteProductImage, type Product, type ProductDetail, type ProductPayload, type ProductImage, type ProductSuggestions } from './api'
import { ImageUploader } from '../components/ImageUploader'
import { Pagination } from '../components/Pagination'
import { detailHref, safeReturnPath } from '../navigation/listState'

const money = new Intl.NumberFormat('en-BD', { style: 'currency', currency: 'BDT', minimumFractionDigits: 2, maximumFractionDigits: 2 })
const PAGE_SIZE = 20
type Filters = { page: number; search: string; category: string; isActive: 'all' | 'true' | 'false'; ordering: 'name' | '-name' | 'created_at' | '-created_at' | 'sku' | '-sku' }
const initialFilters: Filters = { page: 1, search: '', category: '', isActive: 'all', ordering: 'name' }

function errorMessage(error: unknown, resource: 'products' | 'details' | 'create') {
  if (error instanceof ApiClientError && error.isAuthError) return 'Your session is no longer authorized. Sign in again to continue.'
  if (error instanceof ApiClientError && error.status === 404) return 'Finish store setup before accessing product records.'
  if (error instanceof ApiClientError && error.kind === 'network') return 'SellerOS could not reach the service. Check your connection and try again.'
  if (error instanceof Error && error.message.includes('VITE_API_BASE_URL')) return 'Product data is unavailable until the frontend API URL is configured.'
  return resource === 'create' ? 'SellerOS could not create this product. Review the fields and try again.' : `SellerOS could not load product ${resource}. Please try again.`
}
function displayCategory(category: string | null) { return category || 'Uncategorized' }

export function ProductImageThumb({ productId, image, className = '' }: { productId: string; image?: ProductImage; className?: string }) {
  const [src, setSrc] = useState<string | null>(null)
  const [state, setState] = useState<'loading' | 'loaded' | 'missing' | 'failed'>('missing')
  useEffect(() => {
    let active = true
    let objectUrl: string | null = null
    setSrc(null)
    if (!image) { setState('missing'); return () => undefined }
    setState('loading')
    const version = encodeURIComponent(image.updated_at || image.created_at || image.id)
    void getApiClient().requestBlob(`${productImageContentPath(productId, image.id)}?v=${version}`).then(blob => {
      if (!active) return
      objectUrl = URL.createObjectURL(blob)
      setSrc(objectUrl)
      setState('loaded')
    }).catch(() => { if (active) { setSrc(null); setState('failed') } })
    return () => { active = false; if (objectUrl) URL.revokeObjectURL(objectUrl) }
  }, [productId, image?.id, image?.updated_at, image?.created_at])
  const label = !image ? 'No product image' : state === 'loaded' ? (image.alt_text || 'Product image') : state === 'loading' ? 'Loading product image' : 'Product image unavailable'
  return <span className={`product-thumb product-thumb-${state} ${className}`.trim()} role="img" aria-label={label}>{src ? <img src={src} alt={image?.alt_text || 'Product image'} onLoad={() => setState('loaded')} onError={() => { if (src) URL.revokeObjectURL(src); setSrc(null); setState('failed') }} /> : <span aria-hidden="true">{state === 'loading' ? 'Loading…' : state === 'missing' ? '□' : 'Image unavailable'}</span>}</span>
}

export function Products() {
  const hasSession = Boolean(getAuthSession())
  const [filters, setFilters] = useState<Filters>(initialFilters)
  const [pageSize, setPageSize] = useState(PAGE_SIZE)
  const [categoryDraft, setCategoryDraft] = useState('')
  const [searchDraft, setSearchDraft] = useState('')
  const [products, setProducts] = useState<Product[]>([])
  const [total, setTotal] = useState<number | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<ProductDetail | null>(null)
  const [detailsLoading, setDetailsLoading] = useState(false)
  const [detailsError, setDetailsError] = useState<string | null>(null)
  const [showCreate, setShowCreate] = useState(false)
  const [editing, setEditing] = useState<ProductDetail | null>(null)
  const [suggestions, setSuggestions] = useState<ProductSuggestions | null>(null)
  const [suggestionsError, setSuggestionsError] = useState<string | null>(null)

  async function loadProducts(nextFilters: Filters, nextPageSize = pageSize) {
    if (!hasSession) return
    setLoading(true); setError(null); setSelected(null); setDetailsError(null)
    try {
      const response = await getApiClient().request('products/', {
        query: { page: nextFilters.page, page_size: nextPageSize, search: nextFilters.search || undefined, category: nextFilters.category || undefined, is_active: nextFilters.isActive === 'all' ? undefined : nextFilters.isActive, ordering: nextFilters.ordering },
        decode: decodeProductPage,
      })
      setProducts(response?.results ?? []); setTotal(response?.count ?? 0)
    } catch (requestError) {
      setProducts([]); setTotal(null); setError(errorMessage(requestError, 'products'))
    } finally { setLoading(false) }
  }

  useEffect(() => { void loadProducts(initialFilters) }, [])
  useEffect(() => {
    if (!hasSession) return
    void (async () => {
      try { setSuggestions(await getApiClient().request('products/suggestions/', { decode: decodeProductSuggestions }) ?? null) }
      catch { setSuggestionsError('Suggestions are unavailable right now. Catalogue records remain available.') }
    })()
  }, [hasSession])

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const next = { ...filters, page: 1, search: searchDraft.trim(), category: categoryDraft.trim() }
    setFilters(next); void loadProducts(next)
  }
  const loadProductSuggestions = useCallback(async (query: string, signal: AbortSignal) => { const page = await getApiClient().request('products/', { query: { page: 1, page_size: 12, search: query, ordering: 'name' }, signal, decode: decodeProductPage }); return page?.results ?? [] }, [])
  function resetFilters() { setSearchDraft(''); setCategoryDraft(''); setFilters(initialFilters); void loadProducts(initialFilters) }
  async function openProduct(productId: string) {
    setDetailsLoading(true); setDetailsError(null); setSelected(null)
    try { setSelected(await getApiClient().request(`products/${productId}/`, { decode: decodeProductDetail }) ?? null) }
    catch (requestError) { setDetailsError(errorMessage(requestError, 'details')) }
    finally { setDetailsLoading(false) }
  }
  function changePage(page: number) { const next = { ...filters, page }; setFilters(next); void loadProducts(next) }
  function changePageSize(nextPageSize: number) { setPageSize(nextPageSize); const next = { ...filters, page: 1 }; setFilters(next); void loadProducts(next, nextPageSize) }

  return <>
    <div className="products-hero"><div><p className="eyebrow">CATALOGUE</p><h1>Products</h1><p className="page-description">Review and maintain the products in your authorized store catalogue.</p></div><div className="products-hero-actions"><Badge tone="accent">Live catalogue</Badge>{hasSession ? <a className="button" href="/products/new">Add product</a> : null}</div></div>
    {!hasSession ? <ProductsState title="Sign in to view products" description="Product records are available only to an authenticated SellerOS account." action={<a className="button" href="/login">Go to sign in</a>} /> : <>
      <form className="card product-controls" onSubmit={applyFilters}><label>Search name or SKU<Autocomplete value={searchDraft} onChange={setSearchDraft} onSelect={product => setSearchDraft(product.sku || product.name)} loadSuggestions={loadProductSuggestions} getLabel={product => `${product.name}${product.sku ? ` · ${product.sku}` : ''}`} getKey={product => product.id} ariaLabel="Search product catalogue" placeholder="Search catalogue" /></label><label>Category<input className="input" type="search" value={categoryDraft} onChange={event => setCategoryDraft(event.target.value)} placeholder="Exact category name" /></label><label>Product status<select className="input" value={filters.isActive} onChange={event => setFilters(current => ({ ...current, isActive: event.target.value as Filters['isActive'] }))}><option value="all">All products</option><option value="true">Active</option><option value="false">Inactive</option></select></label><label>Sort by<select className="input" value={filters.ordering} onChange={event => setFilters(current => ({ ...current, ordering: event.target.value as Filters['ordering'] }))}><option value="name">Name: A–Z</option><option value="-name">Name: Z–A</option><option value="sku">SKU: A–Z</option><option value="-sku">SKU: Z–A</option><option value="-created_at">Newest created</option><option value="created_at">Oldest created</option></select></label><button className="button" type="submit" disabled={loading}>{loading ? 'Loading…' : 'Apply filters'}</button><button className="button button-secondary" type="button" onClick={resetFilters} disabled={loading}>Reset</button></form>
      {showCreate ? <CreateProduct onCancel={() => setShowCreate(false)} onCreated={() => { setShowCreate(false); void loadProducts(filters) }} /> : null}
      {editing ? <EditProduct product={editing} onCancel={() => setEditing(null)} onSaved={(product) => { setEditing(null); setSelected(product); void loadProducts(filters) }} /> : null}
      <ProductSuggestionsCard data={suggestions} error={suggestionsError} onReview={(productId) => window.location.assign(detailHref(`/products/${productId}`))} />
      {loading ? <ProductsState title="Loading products" description="Retrieving authorized catalogue records." loading /> : null}
      {error ? <ProductsState title="Unable to load products" description={error} action={<button className="button" onClick={() => void loadProducts(filters)}>Retry</button>} /> : null}
      {!loading && !error && total === 0 ? <ProductsState title="Your catalogue is empty" description="Create your first product to start maintaining product records." action={<a className="button" href="/products/new">Add product</a>} /> : null}
      {!loading && !error && total !== null && total > 0 ? <section className="products-layout"><Card className="products-table-card"><div className="section-heading"><div><p className="eyebrow">CATALOGUE RECORDS</p><h2>{total} {total === 1 ? 'product' : 'products'}</h2><p>Showing page {filters.page} of {Math.ceil(total / pageSize)}. Open View for the full routed record.</p></div><Badge>{filters.isActive === 'all' ? 'All statuses' : filters.isActive === 'true' ? 'Active only' : 'Inactive only'}</Badge></div><div className="table-wrap" tabIndex={0}><table className="products-table"><caption className="sr-only">Products in the authorized SellerOS catalogue</caption><thead><tr><th scope="col">Product</th><th scope="col">SKU</th><th scope="col">Category</th><th scope="col">Selling price</th><th scope="col">Unit cost</th><th scope="col">Variants</th><th scope="col">Status</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead><tbody>{products.map(product => <tr key={product.id}><th scope="row"><div className="product-row-main"><ProductImageThumb productId={product.id} image={product.images.find(image => image.is_primary) ?? product.images[0]} /><span className="product-name">{product.name}</span></div></th><td>{product.sku || 'Not recorded'}</td><td>{displayCategory(product.category)}</td><td>{money.format(Number(product.selling_price))}</td><td>{product.unit_cost === null ? <span className="product-missing-cost">Not recorded</span> : money.format(Number(product.unit_cost))}</td><td>{product.has_variants ? 'Variant-based' : 'Standalone'}</td><td><span className={`product-status ${product.is_active ? 'product-status-active' : 'product-status-inactive'}`}>{product.is_active ? 'Active' : 'Inactive'}</span></td><td><button className="table-action" onClick={() => window.location.assign(detailHref(`/products/${product.id}`))}>View</button></td></tr>)}</tbody></table></div><Pagination count={total} page={filters.page} pageSize={pageSize} loading={loading} onPageChange={changePage} onPageSizeChange={changePageSize} label="products" /></Card></section> : null}
      <Card className="product-contract-note"><p className="eyebrow">CATALOGUE SCOPE</p><p>Category filtering is an exact match as defined by the API. Product stock and low-stock state are not included in product records; use the inventory workspace for approved stock data.</p><a className="text-link" href="/inventory">Open inventory <span aria-hidden="true">→</span></a></Card>
    </>}
  </>
}

function ProductSuggestionsCard({ data, error, onReview }: { data: ProductSuggestions | null; error: string | null; onReview: (productId: string) => void }) {
  if (error) return <Card className="product-suggestions"><p className="eyebrow">SELLER REVIEW</p><h2>Product suggestions unavailable</h2><p>{error}</p></Card>
  if (!data) return <Card className="product-suggestions" aria-busy="true"><p className="eyebrow">SELLER REVIEW</p><h2>Loading eligible suggestions</h2><p>Checking delivered-order evidence and current catalogue availability.</p></Card>
  if (data.result_state === 'unavailable') return <Card className="product-suggestions"><p className="eyebrow">SELLER REVIEW</p><h2>Suggestions need more eligible evidence</h2><p>No active, in-stock catalogue match could be ranked from delivered-order history. Nothing is inferred from browsing, carts, or synthetic research data.</p></Card>
  return <Card className="product-suggestions"><div className="section-heading"><div><p className="eyebrow">SELLER REVIEW · FALLBACK RANKING</p><h2>Eligible product suggestions</h2><p>Delivered-product popularity only; it is not a purchase-intent prediction or causal recommendation.</p></div><Badge>{data.suggestions.length} eligible</Badge></div><ol className="product-suggestion-list">{data.suggestions.map(item => <li key={item.product_id}><div><strong>{item.product_name}</strong><span>Rank {item.rank} · {item.delivered_units} delivered units across {item.delivered_order_count} orders · In stock</span></div><button className="table-action" type="button" onClick={() => onReview(item.product_id)}>Review</button></li>)}</ol><p className="product-suggestion-footnote">Evidence through {data.evidence_as_of ? new Date(data.evidence_as_of).toLocaleDateString('en-BD') : 'an unknown date'}. No qualified in-domain ML artifact is active.</p></Card>
}

function CreateProduct({ onCancel, onCreated }: { onCancel: () => void; onCreated: (productId?: string) => void }) {
  const toast = useToast()
  const [name, setName] = useState(''); const [sku, setSku] = useState(''); const [category, setCategory] = useState(''); const [description, setDescription] = useState(''); const [brand, setBrand] = useState(''); const [supplierName, setSupplierName] = useState(''); const [price, setPrice] = useState(''); const [cost, setCost] = useState('')
  const [hasVariants, setHasVariants] = useState(false); const [isActive, setIsActive] = useState(true); const [imageFile, setImageFile] = useState<File | null>(null); const [error, setError] = useState<string | null>(null); const [submitting, setSubmitting] = useState(false); const [pendingImage, setPendingImage] = useState<{ id: string; name: string } | null>(null)
  async function retryImage() {
    if (!pendingImage || !imageFile) return
    setSubmitting(true); setError(null)
    try { await uploadProductImage(pendingImage.id, imageFile, pendingImage.name, true); toast.success('Product image saved', 'The existing product now has its selected image.', { dedupeKey: 'product-image-retry' }); onCreated() }
    catch { setError('The product is saved, but the image upload is still pending. Choose the file again and retry.') }
    finally { setSubmitting(false) }
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    if (pendingImage) { event.preventDefault(); return }
    event.preventDefault(); setSubmitting(true); setError(null)
    const body: ProductPayload = { name: name.trim(), sku: sku.trim() || null, category: category.trim() || null, description: description.trim(), brand: brand.trim(), supplier_name: supplierName.trim(), selling_price: price, unit_cost: cost.trim() || null, has_variants: hasVariants, is_active: isActive }
    try { const created = await getApiClient().request('products/', { method: 'POST', body, decode: decodeProduct }); if (created && imageFile) { try { await uploadProductImage(created.id, imageFile, created.name, true) } catch { setPendingImage({ id: created.id, name: created.name }); setError(`Product saved (ID ${created.id}), but its image was not saved. Choose the file again and retry, or open the product gallery.`); toast.warning('Product saved; image pending', 'Retry the image without creating another product.', { dedupeKey: 'product-image-pending' }); return } } toast.success('Product created', imageFile ? 'The product and image are now available in your catalogue.' : 'The product is now available in your authorized catalogue.', { dedupeKey: 'product-created' }); onCreated(created?.id) }
    catch (requestError) { setError(errorMessage(requestError, 'create')); const feedback = safeOperationError(requestError, 'product creation'); toast.error(feedback.title, feedback.description, { dedupeKey: 'product-create-error' }) }
    finally { setSubmitting(false) }
  }
  return <Card className="product-create" aria-labelledby="create-product-title"><div className="section-heading"><div><p className="eyebrow">NEW CATALOGUE RECORD</p><h2 id="create-product-title">Add product</h2><p>Use optional SKU and plain-text metadata; pricing remains server validated.</p></div><button className="table-action" onClick={onCancel}>Close</button></div>{error ? <p className="product-form-error" role="alert">{error}</p> : null}{pendingImage ? <p className="product-detail-footnote">The product record is complete. Image retry does not submit the product form again. <a href={`/products/${pendingImage.id}`}>Open product gallery</a></p> : null}<form className="product-create-form" onSubmit={submit}><label>Product name<input className="input" value={name} onChange={event => setName(event.target.value)} required maxLength={160} disabled={Boolean(pendingImage)} /></label><label>SKU <span>(optional; unique in this store)</span><input className="input" value={sku} onChange={event => setSku(event.target.value)} maxLength={64} disabled={Boolean(pendingImage)} /></label><label>Category <span>(optional)</span><input className="input" value={category} onChange={event => setCategory(event.target.value)} maxLength={80} disabled={Boolean(pendingImage)} /></label><label>Brand <span>(optional)</span><input className="input" value={brand} onChange={event => setBrand(event.target.value)} maxLength={80} disabled={Boolean(pendingImage)} /></label><label>Supplier label <span>(optional)</span><input className="input" value={supplierName} onChange={event => setSupplierName(event.target.value)} maxLength={120} disabled={Boolean(pendingImage)} /></label><label>Description <span>(optional)</span><textarea className="input" value={description} onChange={event => setDescription(event.target.value)} maxLength={2000} disabled={Boolean(pendingImage)} /></label><label>Selling price (BDT)<input className="input" type="number" inputMode="decimal" min="0.01" step="0.01" value={price} onChange={event => setPrice(event.target.value)} required disabled={Boolean(pendingImage)} /></label><label>Unit cost (BDT) <span>(optional)</span><input className="input" type="number" inputMode="decimal" min="0" step="0.01" value={cost} onChange={event => setCost(event.target.value)} disabled={Boolean(pendingImage)} /></label><label>Product image <input className="input" type="file" accept="image/jpeg,image/png,image/webp" onChange={event => setImageFile(event.target.files?.[0] ?? null)} disabled={submitting && !pendingImage} /></label><label className="product-check"><input type="checkbox" checked={hasVariants} onChange={event => setHasVariants(event.target.checked)} disabled={Boolean(pendingImage)} />This product has variants</label><label className="product-check"><input type="checkbox" checked={isActive} onChange={event => setIsActive(event.target.checked)} disabled={Boolean(pendingImage)} />Active in catalogue</label><div className="product-create-actions"><button className="button button-secondary" type="button" onClick={onCancel} disabled={submitting}>Close</button>{pendingImage ? <button className="button" type="button" onClick={() => void retryImage()} disabled={submitting || !imageFile}>{submitting ? 'Retrying…' : 'Retry image upload'}</button> : <button className="button" type="submit" disabled={submitting}>{submitting ? 'Creating…' : 'Create product'}</button>}</div></form></Card>
}

export function ProductCreatePage() {
  return <><div className="detail-breadcrumb"><a href="/products">Products</a><span aria-hidden="true">/</span><span>New product</span></div><a className="button button-secondary detail-back-action" href="/products">← Back to products</a><CreateProduct onCancel={() => window.location.assign('/products')} onCreated={productId => window.location.assign(productId ? `/products/${productId}` : '/products')} /></>
}

function EditProduct({ product, onCancel, onSaved }: { product: ProductDetail; onCancel: () => void; onSaved: (product: ProductDetail) => void }) {
  const toast = useToast()
  const [name, setName] = useState(product.name); const [sku, setSku] = useState(product.sku ?? ''); const [category, setCategory] = useState(product.category ?? ''); const [description, setDescription] = useState(product.description); const [brand, setBrand] = useState(product.brand); const [supplierName, setSupplierName] = useState(product.supplier_name); const [price, setPrice] = useState(product.selling_price); const [cost, setCost] = useState(product.unit_cost ?? '')
  const [isActive, setIsActive] = useState(product.is_active); const [imageFile, setImageFile] = useState<File | null>(null); const [error, setError] = useState<string | null>(null); const [submitting, setSubmitting] = useState(false); const [savedProduct, setSavedProduct] = useState<Product | null>(null); const [pendingImage, setPendingImage] = useState(false)
  async function retryImage() {
    if (!savedProduct || !imageFile) return
    setSubmitting(true); setError(null)
    try { const primary = product.images.find(image => image.is_primary) ?? product.images[0]; if (primary) await replaceProductImage(product.id, primary.id, imageFile, product.name); else await uploadProductImage(product.id, imageFile, product.name, true); toast.success('Product image replaced', 'The product gallery was refreshed after the retry.', { dedupeKey: 'product-image-retry' }); setPendingImage(false); onSaved({ ...product, ...savedProduct }) }
    catch { setError('The product details are saved, but the image is still pending. The previous image remains in place.') }
    finally { setSubmitting(false) }
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSubmitting(true); setError(null)
    try {
      const saved = await getApiClient().request(`products/${product.id}/`, { method: 'PATCH', body: { name: name.trim(), sku: sku.trim() || null, category: category.trim() || null, description: description.trim(), brand: brand.trim(), supplier_name: supplierName.trim(), selling_price: price, unit_cost: cost.trim() || null, is_active: isActive }, decode: decodeProduct })
      if (saved) { setSavedProduct(saved); if (imageFile) { try { const primary = product.images.find(image => image.is_primary) ?? product.images[0]; if (primary) await replaceProductImage(product.id, primary.id, imageFile, product.name); else await uploadProductImage(product.id, imageFile, product.name, true) } catch { setPendingImage(true); setError('Product details were saved, but the replacement image failed. The previous image was preserved; retry the image without saving the product again.'); return } } toast.success('Product updated', 'The catalogue record was saved on the server.', { dedupeKey: 'product-updated' }); onSaved({ ...product, ...saved }) }
    } catch (requestError) { setError(errorMessage(requestError, 'create')); const feedback = safeOperationError(requestError, 'product update'); toast.error(feedback.title, feedback.description, { dedupeKey: 'product-update-error' }) } finally { setSubmitting(false) }
  }
  return <Card className="product-create" aria-labelledby="edit-product-title"><div className="section-heading"><div><p className="eyebrow">CATALOGUE MAINTENANCE</p><h2 id="edit-product-title">Edit product</h2><p>Changes update this authorized store record immediately.</p></div><button className="table-action" onClick={onCancel}>Close</button></div>{error ? <p className="product-form-error" role="alert">{error}</p> : null}{pendingImage ? <p className="product-detail-footnote">Only the image is pending. The previous gallery image remains active while you retry.</p> : null}<form className="product-create-form" onSubmit={submit}><label>Product name<input className="input" value={name} onChange={event => setName(event.target.value)} required maxLength={160} disabled={pendingImage} /></label><label>SKU <span>(optional; unique in this store)</span><input className="input" value={sku} onChange={event => setSku(event.target.value)} maxLength={64} disabled={pendingImage} /></label><label>Category <span>(optional)</span><input className="input" value={category} onChange={event => setCategory(event.target.value)} maxLength={80} disabled={pendingImage} /></label><label>Brand <span>(optional)</span><input className="input" value={brand} onChange={event => setBrand(event.target.value)} maxLength={80} disabled={pendingImage} /></label><label>Supplier label <span>(optional)</span><input className="input" value={supplierName} onChange={event => setSupplierName(event.target.value)} maxLength={120} disabled={pendingImage} /></label><label>Description <span>(optional)</span><textarea className="input" value={description} onChange={event => setDescription(event.target.value)} maxLength={2000} disabled={pendingImage} /></label><label>Selling price (BDT)<input className="input" type="number" inputMode="decimal" min="0.01" step="0.01" value={price} onChange={event => setPrice(event.target.value)} required disabled={pendingImage} /></label><label>Unit cost (BDT) <span>(optional)</span><input className="input" type="number" inputMode="decimal" min="0" step="0.01" value={cost} onChange={event => setCost(event.target.value)} disabled={pendingImage} /></label><label>Replacement image <input className="input" type="file" accept="image/jpeg,image/png,image/webp" onChange={event => setImageFile(event.target.files?.[0] ?? null)} /></label><label className="product-check"><input type="checkbox" checked={isActive} onChange={event => setIsActive(event.target.checked)} disabled={pendingImage} />Active in catalogue</label><p className="product-detail-footnote">Variant configuration cannot be changed after creation because existing stock records must remain consistent.</p><div className="product-create-actions"><button className="button button-secondary" type="button" onClick={onCancel} disabled={submitting}>Close</button>{pendingImage ? <button className="button" type="button" onClick={() => void retryImage()} disabled={submitting || !imageFile}>{submitting ? 'Retrying…' : 'Retry image upload'}</button> : <button className="button" type="submit" disabled={submitting}>{submitting ? 'Saving…' : 'Save changes'}</button>}</div></form></Card>
}

function ProductDetails({ product, loading, error, onEdit, onStatusChanged, onVariantAdded }: { product: ProductDetail | null; loading: boolean; error: string | null; onEdit: () => void; onStatusChanged: () => void; onVariantAdded: (productId: string) => void }) {
  const toast = useToast()
  const [deleting, setDeleting] = useState(false); const [deleteError, setDeleteError] = useState<string | null>(null); const [confirming, setConfirming] = useState(false)
  async function updateStatus() { if (!product) return; const nextActive = !product.is_active; setDeleting(true); setDeleteError(null); try { await getApiClient().request(`products/${product.id}/`, { method: 'PATCH', body: { is_active: nextActive }, decode: decodeProduct }); toast.success(nextActive ? 'Product reactivated' : 'Product deactivated', nextActive ? 'The product is eligible for applicable catalogue operations again.' : 'Historical orders and inventory records were kept.', { dedupeKey: nextActive ? 'product-reactivated' : 'product-deactivated' }); setConfirming(false); onStatusChanged() } catch (requestError) { setDeleteError(errorMessage(requestError, 'create')); const feedback = safeOperationError(requestError, nextActive ? 'product reactivation' : 'product deactivation'); toast.error(feedback.title, feedback.description, { dedupeKey: 'product-status-error' }) } finally { setDeleting(false) } }
  return <aside className="product-detail-panel" aria-live="polite">{loading ? <Card className="product-detail-state"><span className="dashboard-spinner" aria-hidden="true" /><h2>Loading product details</h2></Card> : error ? <Card className="product-detail-state"><h2>Details unavailable</h2><p>{error}</p></Card> : product ? <Card><div className="section-heading"><div><p className="eyebrow">PRODUCT DETAILS</p><h2>{product.name}</h2><span className={`product-status ${product.is_active ? 'product-status-active' : 'product-status-inactive'}`}>{product.is_active ? 'Active' : 'Inactive'}</span></div><div><button className="table-action" onClick={onEdit}>Edit</button><button className="table-action" onClick={() => setConfirming(true)} disabled={deleting}>{deleting ? (product.is_active ? 'Deactivating…' : 'Reactivating…') : (product.is_active ? 'Deactivate product' : 'Reactivate product')}</button></div></div>{deleteError ? <p className="product-form-error" role="alert">{deleteError}</p> : null}<ProductMediaHero product={product} /><dl className="product-facts"><div><dt>SKU</dt><dd>{product.sku || 'Not recorded'}</dd></div><div><dt>Category</dt><dd>{displayCategory(product.category)}</dd></div><div><dt>Brand</dt><dd>{product.brand || 'Not recorded'}</dd></div><div><dt>Selling price</dt><dd>{money.format(Number(product.selling_price))}</dd></div><div><dt>Unit cost</dt><dd>{product.unit_cost === null ? 'Not recorded' : money.format(Number(product.unit_cost))}</dd></div><div><dt>Configuration</dt><dd>{product.has_variants ? 'Variant-based' : 'Standalone product'}</dd></div></dl>{product.description ? <p className="product-detail-footnote">{product.description}</p> : null}<ProductGallery product={product} onChanged={() => onVariantAdded(product.id)} /><div className="product-variants"><h3>Variants</h3>{product.variants.length === 0 ? <p>No variant records are returned for this product.</p> : <ul>{product.variants.map(variant => <li key={variant.id}><span>{variant.name} · {variant.sku || 'No SKU'}</span><span className={`product-status ${variant.is_active ? 'product-status-active' : 'product-status-inactive'}`}>{variant.is_active ? 'Active' : 'Inactive'}</span></li>)}</ul>}{product.has_variants && product.is_active ? <VariantForm productId={product.id} onAdded={() => onVariantAdded(product.id)} /> : null}</div><p className="product-detail-footnote">Each variant creates its own zero-balance inventory record. Record its opening balance from Inventory before creating an order. Deactivation preserves historical records and removes the product from active catalogue workflows.</p><ConfirmationDialog open={confirming} title={product.is_active ? 'Deactivate this product?' : 'Reactivate this product?'} description={product.is_active ? 'The product will leave active catalogue workflows. Historical orders and inventory records will remain available.' : 'Reactivation restores eligibility for applicable catalogue operations. Existing variants keep their current status.'} confirmLabel={product.is_active ? 'Deactivate product' : 'Reactivate product'} onConfirm={() => void updateStatus()} onCancel={() => setConfirming(false)} busy={deleting} /></Card> : <Card className="product-detail-state"><p className="eyebrow">PRODUCT DETAILS</p><h2>Select a product</h2><p>Choose View to inspect the record and its returned variants.</p></Card>}</aside>
}

function ProductMediaHero({ product }: { product: ProductDetail }) {
  const primary = product.images.find(image => image.is_primary) ?? product.images[0]
  return <section className="product-detail-media" aria-label="Product images"><ProductImageThumb productId={product.id} image={primary} className="product-detail-primary-image" /><div className="product-detail-thumbnails">{product.images.map(image => <ProductImageThumb key={image.id} productId={product.id} image={image} className={image.is_primary ? 'product-detail-thumbnail product-detail-thumbnail-primary' : 'product-detail-thumbnail'} />)}</div></section>
}

function VariantForm({ productId, onAdded }: { productId: string; onAdded: () => void }) { const toast = useToast(); const [name, setName] = useState(''); const [sku, setSku] = useState(''); const [error, setError] = useState<string | null>(null); const [saving, setSaving] = useState(false); async function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setSaving(true); setError(null); try { await getApiClient().request(`products/${productId}/variants/`, { method: 'POST', body: { name: name.trim(), sku: sku.trim() || null, is_active: true }, decode: decodeProductVariant }); toast.success('Variant added', 'The product detail will refresh with the new variant.', { dedupeKey: 'variant-created' }); setName(''); setSku(''); onAdded() } catch (requestError) { setError(errorMessage(requestError, 'create')); const feedback = safeOperationError(requestError, 'variant creation'); toast.error(feedback.title, feedback.description, { dedupeKey: 'variant-create-error' }) } finally { setSaving(false) } } return <form className="inventory-adjustment" onSubmit={submit}><h4>Add variant</h4>{error ? <p className="product-form-error" role="alert">{error}</p> : null}<label>Variant name<input className="input" value={name} onChange={event => setName(event.target.value)} required maxLength={80} placeholder="e.g. Blue / Medium" /></label><label>Variant SKU <span>(optional)</span><input className="input" value={sku} onChange={event => setSku(event.target.value)} maxLength={64} /></label><button className="button button-secondary" type="submit" disabled={saving}>{saving ? 'Adding…' : 'Add variant'}</button></form> }

function ProductsState({ title, description, action, loading = false }: { title: string; description: string; action?: ReactNode; loading?: boolean }) {
  return <Card className="products-state" aria-busy={loading || undefined}>{loading ? <span className="dashboard-spinner" aria-hidden="true" /> : <span className="products-state-mark" aria-hidden="true">□</span>}<h2>{title}</h2><p>{description}</p>{action ? <div>{action}</div> : null}</Card>
}
function ProductGallery({ product, onChanged }: { product: ProductDetail; onChanged: () => void }) {
  const toast = useToast(); const [busy, setBusy] = useState(false)
  async function add(files: File[]) { const file = files[0]; if (!file) return; setBusy(true); try { await uploadProductImage(product.id, file, product.name); toast.success("Product image saved", "The image is now part of the product gallery.", { dedupeKey: "product-image-saved" }); onChanged() } catch (error) { toast.error("Product image failed", error instanceof Error ? error.message : "Try another image.", { dedupeKey: "product-image-error" }) } finally { setBusy(false) } }
  async function replace(image: ProductImage, files: File[]) { const file = files[0]; if (!file) return; setBusy(true); try { await replaceProductImage(product.id, image.id, file, product.name); toast.success("Product image replaced", "The previous image was replaced atomically.", { dedupeKey: "product-image-replaced" }); onChanged() } catch (error) { toast.error("Product image failed", error instanceof Error ? error.message : "The old image was preserved; try again.", { dedupeKey: "product-image-replace-error" }) } finally { setBusy(false) } }
  async function makePrimary(image: ProductImage) { if (image.is_primary) return; setBusy(true); try { await updateProductImage(product.id, image.id, { is_primary: true }); toast.success("Primary image updated", "The catalogue now uses this image first.", { dedupeKey: "product-image-primary" }); onChanged() } catch { toast.error("Primary image failed", "The gallery could not be updated.", { dedupeKey: "product-image-primary-error" }) } finally { setBusy(false) } }
  async function remove(image: ProductImage) { setBusy(true); try { await deleteProductImage(product.id, image.id); toast.success("Product image removed", "The product gallery was updated.", { dedupeKey: "product-image-removed" }); onChanged() } catch { toast.error("Product image failed", "The image could not be removed.", { dedupeKey: "product-image-remove-error" }) } finally { setBusy(false) } }
  return <section className="product-gallery"><div className="section-heading"><div><p className="eyebrow">PRODUCT MEDIA</p><h3>Images</h3><p>{product.images.length}/5 images · stored securely with this product.</p></div><ImageUploader label="Add image" busy={busy} onFiles={add} /></div><div className="product-gallery-grid">{product.images.map(image => <div className="product-gallery-item" key={image.id}><ProductImageThumb productId={product.id} image={image} /><span>{image.is_primary ? "Primary" : "Gallery image"}</span><div className="product-gallery-actions"><button className="text-button" type="button" onClick={() => void makePrimary(image)} disabled={busy || image.is_primary}>{image.is_primary ? "Primary" : "Make primary"}</button><label className="text-button">Replace<input type="file" accept="image/jpeg,image/png,image/webp" hidden disabled={busy} onChange={event => { void replace(image, Array.from(event.target.files ?? [])); event.currentTarget.value = '' }} /></label><button className="text-button" type="button" onClick={() => void remove(image)} disabled={busy}>Remove</button></div></div>)}</div></section>
}

export function ProductDetailPage({ productId }: { productId: string }) {
  const [product, setProduct] = useState<ProductDetail | null>(null)
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  async function load() {
    setLoading(true); setError(null)
    try { setProduct(await getApiClient().request(`products/${productId}/`, { decode: decodeProductDetail }) ?? null) }
    catch (requestError) { setError(errorMessage(requestError, 'details')) }
    finally { setLoading(false) }
  }
  useEffect(() => { void load() }, [productId])
  return <><div className="detail-breadcrumb"><a href={safeReturnPath('/products')}>Products</a><span aria-hidden="true">/</span><span>{product?.name ?? 'Product details'}</span></div><a className="button button-secondary detail-back-action" href={safeReturnPath('/products')}>← Back to products</a>{editing && product ? <EditProduct product={product} onCancel={() => setEditing(false)} onSaved={saved => { setProduct(saved); setEditing(false); void load() }} /> : <ProductDetails product={product} loading={loading} error={error} onEdit={() => setEditing(true)} onStatusChanged={() => void load()} onVariantAdded={() => void load()} />}</>
}
