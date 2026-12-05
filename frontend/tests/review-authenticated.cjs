// Authenticated localhost acceptance smoke. The token is supplied only by the
// caller environment and is never written to source, screenshots, or logs.
const { chromium } = require('playwright')
const { spawn } = require('node:child_process')
const assert = require('node:assert/strict')
const path = require('node:path')

const token = process.env.REVIEW_AUTH_TOKEN
const accountId = process.env.REVIEW_AUTH_ACCOUNT_ID
const accountEmail = process.env.REVIEW_AUTH_EMAIL
if (!token || !accountId || !accountEmail) throw new Error('REVIEW_AUTH_TOKEN, REVIEW_AUTH_ACCOUNT_ID and REVIEW_AUTH_EMAIL are required for this local-only test.')

;(async () => {
  const port = '5173'; let browser
  try {
    browser = await chromium.launch({ channel: 'msedge', headless: true }); const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } }); const errors = []; const unexpectedResponses = []
    page.on('response', response => { if (response.status() >= 400) unexpectedResponses.push(`${response.status()} ${response.url()}`) })
    page.on('pageerror', error => errors.push(error.message)); page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
    await page.addInitScript(({ authToken, id, email }) => window.sessionStorage.setItem('selleros.auth.session.v1', JSON.stringify({ account: { id, email }, token: authToken })), { authToken: token, id: accountId, email: accountEmail })

    async function firstId(endpoint) {
      return page.evaluate(async ({ endpoint, token }) => {
        const response = await fetch(`/api/v1/${endpoint}?page=1&page_size=1`, { headers: { Authorization: `Token ${token}` } })
        if (!response.ok) throw new Error(`${response.status} ${endpoint}`)
        const payload = await response.json(); return payload.results?.[0]?.id || null
      }, { endpoint, token })
    }

    await page.goto(`http://127.0.0.1:${port}/`)
    await page.locator('.dashboard-kpis').waitFor({ timeout: 10000 }).catch(async () => { throw new Error(`Dashboard data did not render: ${await page.locator('main').innerText()} | errors=${JSON.stringify(errors)}`) })
    await page.getByLabel('From').fill('2026-08-01'); await page.getByRole('textbox', { name: 'To' }).fill('2026-08-31')
    const historicalResponse = page.waitForResponse(response => response.url().includes('/api/v1/analytics/dashboard/') && response.url().includes('start_date=2026-08-01') && response.url().includes('end_date=2026-08-31') && response.status() === 200)
    await page.getByRole('button', { name: 'Refresh overview' }).click()
    const historicalPayload = await (await historicalResponse).json()
    const expectedNetSales = historicalPayload.sales.totals.delivered_net_sales_before_reversals
    const expectedOrders = String(historicalPayload.sales.totals.delivered_order_count)
    const expectedProfit = historicalPayload.profit.estimated_operational_profit
    await page.waitForFunction(({ netSales, orders, profit }) => {
      const text = document.querySelector('.dashboard-kpis')?.textContent ?? ''
      const currency = (value) => new Intl.NumberFormat('en-BD', { style: 'currency', currency: 'BDT' }).format(Number(value))
      return text.includes(currency(netSales)) && text.includes(orders) && (profit === null || text.includes(currency(profit)))
    }, { netSales: expectedNetSales, orders: expectedOrders, profit: expectedProfit }, { timeout: 10000 })
    const dashboardText = await page.locator('main').innerText(); const historicalKpis = await page.locator('.dashboard-kpis').innerText(); assert.match(dashboardText, /Delivered net sales/); assert.doesNotMatch(dashboardText, /Unable to load dashboard data/)

    await page.goto(`http://127.0.0.1:${port}/analytics`); await page.getByRole('heading', { name: 'Analytics', exact: true }).waitFor({ timeout: 10000 }); await page.getByLabel('Period start (store local)').fill('2026-08-01'); await page.getByLabel(/Period end/).fill('2026-09-01'); const analyticsResponse = page.waitForResponse(response => response.url().includes('/api/v1/analytics/sales-summary/') && response.status() === 200); await page.getByRole('button', { name: 'Refresh analytics' }).click(); const analyticsPayload = await (await analyticsResponse).json(); await page.getByText('Delivered net sales', { exact: true }).waitFor(); assert.match(await page.locator('main').innerText(), new RegExp(String(analyticsPayload.totals.delivered_order_count)))
    await page.goto(`http://127.0.0.1:${port}/`); await page.getByRole('button', { name: 'Weekly' }).click(); await page.getByRole('button', { name: 'Daily' }).click(); const chartPoint = page.locator('.chart-point').first(); await chartPoint.focus(); await page.getByRole('status').filter({ hasText: 'orders' }).waitFor({ timeout: 5000 })
    await page.goto(`http://127.0.0.1:${port}/products`); await page.getByRole('heading', { name: /products/i }).first().waitFor({ timeout: 10000 }); const productId = await page.evaluate(async ({ token }) => { const response = await fetch('/api/v1/products/?page=1&page_size=100&ordering=name', { headers: { Authorization: `Token ${token}` } }); const payload = await response.json(); return payload.results?.find(product => product.images?.length)?.id || null }, { token }); assert.ok(productId, 'no product with authenticated media was returned'); const productHref = `/products/${productId}`
    await page.goto(`http://127.0.0.1:${port}${productHref}`); await page.getByRole('heading', { name: /Images|Product details/i }).first().waitFor({ timeout: 10000 }); await page.locator('.product-gallery').waitFor({ timeout: 10000 }); await page.locator('.product-thumb img').first().waitFor({ timeout: 10000 }); const imageCount = await page.locator('.product-thumb img').count(); await page.waitForFunction(() => [...document.querySelectorAll('.product-thumb img')].every(image => image.complete && image.naturalWidth > 0), null, { timeout: 10000 }); assert.ok(imageCount > 0, 'product detail did not expose an authenticated image element')
    const detailRoutes = [['orders', 'orders'], ['customers', 'customers'], ['inventory', 'inventory'], ['expenses', 'expenses']]
    for (const [label, endpoint] of detailRoutes) { const id = await firstId(endpoint); assert.ok(id, `missing ${label} id`); await page.goto(`http://127.0.0.1:${port}/${label}/${id}`); await page.locator('main').waitFor({ timeout: 10000 }); assert.ok((await page.locator('main').innerText()).length > 20, `${label} detail did not render`) }
    for (const route of ['/settings', '/notifications', '/forecast']) { await page.goto(`http://127.0.0.1:${port}${route}`); await page.locator('main').waitFor({ timeout: 10000 }); assert.ok(await page.locator('main').innerText()) }
    if (process.env.REVIEW_FOREIGN_PRODUCT_ID) {
      const foreignResponse = await page.evaluate(async ({ id, token }) => fetch(`/api/v1/products/${id}/`, { headers: { Authorization: `Token ${token}` } }).then(response => response.status), { id: process.env.REVIEW_FOREIGN_PRODUCT_ID, token })
      assert.equal(foreignResponse, 404, 'cross-store product retrieval was not rejected')
    }
    if (process.env.REVIEW_TEMP_AUTH_TOKEN && process.env.REVIEW_TEMP_PRODUCT_ID) {
      const mutationResult = await page.evaluate(async ({ token, productId }) => {
        const headers = { Authorization: `Token ${token}` }
        const png = Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='), character => character.charCodeAt(0))
        const makeImage = name => { const form = new FormData(); form.append('image', new Blob([png], { type: 'image/png' }), name); form.append('alt_text', 'Temporary review image'); return form }
        const upload = await fetch(`/api/v1/products/${productId}/images/`, { method: 'POST', headers, body: makeImage('review-a.png') }); if (upload.status !== 201) throw new Error(`temporary upload ${upload.status}`); const first = await upload.json()
        const duplicate = await fetch(`/api/v1/products/${productId}/images/`, { method: 'POST', headers, body: makeImage('review-duplicate.png') }); if (duplicate.status !== 200) throw new Error(`temporary duplicate ${duplicate.status}`)
        const replacement = await fetch(`/api/v1/products/${productId}/images/${first.id}/`, { method: 'PUT', headers, body: makeImage('review-replacement.png') }); if (replacement.status !== 200) throw new Error(`temporary replacement ${replacement.status}`)
        const primary = await fetch(`/api/v1/products/${productId}/images/${first.id}/`, { method: 'PATCH', headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify({ is_primary: true }) }); if (primary.status !== 200) throw new Error(`temporary primary ${primary.status}`)
        const removed = await fetch(`/api/v1/products/${productId}/images/${first.id}/`, { method: 'DELETE', headers }); if (removed.status !== 204) throw new Error(`temporary remove ${removed.status}`)
        const logo = await fetch('/api/v1/stores/current/branding/', { method: 'POST', headers, body: makeImage('review-logo.png') }); if (logo.status !== 200) throw new Error(`temporary logo ${logo.status}`)
        const avatar = await fetch('/api/v1/auth/me/image/', { method: 'POST', headers, body: makeImage('review-avatar.png') }); if (avatar.status !== 200) throw new Error(`temporary avatar ${avatar.status}`)
        const profile = await fetch('/api/v1/stores/current/', { headers }).then(response => response.json()); if (!profile.logo_image_data_url) throw new Error('temporary logo was not persisted')
        await fetch('/api/v1/stores/current/branding/', { method: 'DELETE', headers }); await fetch('/api/v1/auth/me/image/', { method: 'DELETE', headers })
        return { upload: upload.status, duplicate: duplicate.status, replacement: replacement.status, primary: primary.status, remove: removed.status, logo: logo.status, avatar: avatar.status }
      }, { token: process.env.REVIEW_TEMP_AUTH_TOKEN, productId: process.env.REVIEW_TEMP_PRODUCT_ID })
      assert.deepEqual(mutationResult, { upload: 201, duplicate: 200, replacement: 200, primary: 200, remove: 204, logo: 200, avatar: 200 })
    }
    for (const width of [375, 1440]) { await page.setViewportSize({ width, height: 900 }); await page.goto(`http://127.0.0.1:${port}/`); await page.getByRole('heading', { name: 'Automatic business overview' }).waitFor({ timeout: 10000 }); await page.screenshot({ path: path.resolve(__dirname, `../../docs/testing/review-02-dashboard-${width}.png`), fullPage: true }); assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), `No horizontal overflow at ${width}px`) }
    assert.deepEqual(errors, []); assert.deepEqual(unexpectedResponses, [], JSON.stringify(unexpectedResponses))
    console.log(JSON.stringify({ status: 'PASS', routes: ['dashboard', 'analytics', 'products', 'product-detail', 'orders', 'customers', 'inventory', 'expenses', 'settings', 'notifications', 'forecast'], dashboard_period: '2026-08-01..2026-08-31', analytics_period: '2026-08-01..2026-09-01', ui_kpis: historicalKpis, viewport_checks: [375, 1440], chart_controls: ['daily', 'weekly', 'keyboard-tooltip'], authenticated_response_policy: 'all 4xx/5xx fail' }))
  } finally { if (browser) await browser.close() }
})().catch(error => { console.error(error); process.exitCode = 1 })
