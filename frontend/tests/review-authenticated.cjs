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
const requireFixtures = process.env.REVIEW_REQUIRE_ISOLATED_FIXTURES === 'true'
if (requireFixtures && (!process.env.REVIEW_FOREIGN_PRODUCT_ID || !process.env.REVIEW_TEMP_AUTH_TOKEN || !process.env.REVIEW_TEMP_PRODUCT_ID)) {
  throw new Error('Cross-store and isolated-mutation fixtures are required for this acceptance run.')
}

;(async () => {
  const port = '5173'; const baseUrl = `http://127.0.0.1:${port}`; let browser
  try {
    browser = await chromium.launch({ channel: 'msedge', headless: true }); const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } }); const page = await context.newPage(); const errors = []; const unexpectedResponses = []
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

    async function apiStatus(endpoint, authToken, options = {}) {
      const response = await fetch(`${baseUrl}/api/v1/${endpoint}`, { ...options, headers: { Authorization: `Token ${authToken}`, ...(options.headers || {}) } })
      return response.status
    }

    async function waitForWorkspace(targetPage) {
      const workspaceIdentity = targetPage.locator('.store-topbar-copy strong').filter({ hasText: 'Rupkotha' })
      await workspaceIdentity.waitFor({ state: 'attached', timeout: 10000 })
      assert.equal((await workspaceIdentity.first().textContent()).trim(), 'Rupkotha', 'loaded store identity was not present')
      await targetPage.getByText(/Loading workspace…?/i).waitFor({ state: 'detached', timeout: 10000 })
    }

    async function settleProductImages(targetPage, selector) {
      await targetPage.waitForFunction((thumbSelector) => {
        const thumbs = [...document.querySelectorAll(thumbSelector)]
        return thumbs.length > 0 && thumbs.every(thumb => !thumb.classList.contains('product-thumb-loading'))
      }, selector, { timeout: 30000 })
      const loadingCount = await targetPage.locator(`${selector}.product-thumb-loading`).count()
      assert.equal(loadingCount, 0, `product media remained loading for ${selector}`)
    }

    async function sanitizeEvidence(targetPage) {
      await targetPage.evaluate(() => {
        for (const node of document.querySelectorAll('.profile-copy strong, .profile-menu-summary strong')) node.textContent = 'Seller'
        for (const node of document.querySelectorAll('.profile-copy > span, .profile-menu-summary > span')) {
          if (node.textContent?.includes('@') || /^[a-z0-9._-]{6,}$/i.test(node.textContent.trim())) node.textContent = 'Authorized account'
        }
        for (const node of document.querySelectorAll('.profile-facts dd')) if (node.textContent?.includes('@')) node.textContent = '[redacted for evidence]'
        for (const node of document.querySelectorAll('.settings-personal-copy p, .settings-readonly-grid strong')) if (node.textContent?.includes('@')) node.textContent = '[redacted for evidence]'
        for (const input of document.querySelectorAll('input[type="email"], #settings-email')) {
          input.value = '[redacted for evidence]'
          input.setAttribute('value', '[redacted for evidence]')
        }
      })
    }

    async function loadHistoricalDashboard(targetPage) {
      await targetPage.goto(`${baseUrl}/`)
      await waitForWorkspace(targetPage)
      await targetPage.locator('.dashboard-kpis').waitFor({ timeout: 10000 })
      await targetPage.getByLabel('From').fill('2026-08-01'); await targetPage.getByRole('textbox', { name: 'To' }).fill('2026-08-31')
      const responsePromise = targetPage.waitForResponse(response => response.url().includes('/api/v1/analytics/dashboard/') && response.url().includes('start_date=2026-08-01') && response.url().includes('end_date=2026-08-31') && response.status() === 200)
      await targetPage.getByRole('button', { name: 'Refresh overview' }).click()
      const payload = await (await responsePromise).json()
      await targetPage.getByText('Showing').waitFor({ timeout: 10000 })
      await targetPage.locator('.dashboard-kpis').waitFor({ timeout: 10000 })
      await targetPage.locator('.chart-point').first().waitFor({ timeout: 10000 })
      await targetPage.getByRole('heading', { name: 'Delivered net sales', exact: true }).waitFor({ timeout: 10000 })
      await targetPage.waitForFunction(({ netSales, orders, profit }) => {
        const text = (document.querySelector('.dashboard-kpis')?.textContent ?? '').replace(/\u00a0/g, ' ')
        const money = value => Number(value).toLocaleString('en-BD', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
        return text.includes(`BDT ${money(netSales)}`) && text.includes(String(orders)) && (profit === null || text.includes(`BDT ${money(profit)}`))
      }, { netSales: payload.sales.totals.delivered_net_sales_before_reversals, orders: payload.sales.totals.delivered_order_count, profit: payload.profit.estimated_operational_profit }, { timeout: 10000 })
      return payload
    }

    const historicalPayload = await loadHistoricalDashboard(page)
    const expectedNetSales = historicalPayload.sales.totals.delivered_net_sales_before_reversals
    const expectedOrders = String(historicalPayload.sales.totals.delivered_order_count)
    const expectedProfit = historicalPayload.profit.estimated_operational_profit
    const dashboardText = await page.locator('main').innerText(); const historicalKpis = await page.locator('.dashboard-kpis').innerText(); assert.match(dashboardText, /Delivered net sales/); assert.doesNotMatch(dashboardText, /Unable to load dashboard data/)

    await page.goto(`${baseUrl}/analytics`); await page.getByRole('heading', { name: 'Analytics', exact: true }).waitFor({ timeout: 10000 }); await page.getByLabel('Period start (store local)').fill('2026-08-01'); await page.getByLabel(/Period end/).fill('2026-09-01'); const analyticsResponse = page.waitForResponse(response => response.url().includes('/api/v1/analytics/sales-summary/') && response.url().includes('period_start=2026-08-01') && response.url().includes('period_end=2026-09-01') && response.status() === 200); await page.getByRole('button', { name: 'Refresh analytics' }).click(); const analyticsPayload = await (await analyticsResponse).json(); await page.locator('.analytics-products').waitFor({ timeout: 10000 }); await page.getByText('CALCULATION BOUNDARY').waitFor({ timeout: 10000 }); await page.waitForFunction(({ netSales, orders }) => { const text = (document.querySelector('.analytics-live-metrics')?.textContent ?? '').replace(/\u00a0/g, ' '); const money = value => Number(value).toLocaleString('en-BD', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); return text.includes(`BDT ${money(netSales)}`) && text.includes(String(orders)) }, { netSales: expectedNetSales, orders: analyticsPayload.totals.delivered_order_count }, { timeout: 10000 }); await page.getByRole('button', { name: 'Refresh analytics' }).waitFor({ timeout: 10000 }); await page.getByText('Loading analytics', { exact: true }).waitFor({ state: 'detached', timeout: 10000 }); const analyticsText = await page.locator('main').innerText(); assert.match(analyticsText, new RegExp(`Delivered net sales\\s+BDT\\s*${Number(expectedNetSales).toLocaleString('en-BD', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`)); assert.match(analyticsText, new RegExp(`Delivered orders\\s+${analyticsPayload.totals.delivered_order_count}`)); assert.equal(Number(analyticsPayload.totals.delivered_net_sales_before_reversals), Number(expectedNetSales))
    await waitForWorkspace(page); await sanitizeEvidence(page); await page.screenshot({ path: path.resolve(__dirname, `../../docs/testing/review-03-analytics-1440.png`), fullPage: true })
    await loadHistoricalDashboard(page); await page.getByRole('button', { name: 'Weekly' }).click(); await page.getByRole('button', { name: 'Daily' }).click(); const chartPoint = page.locator('.chart-point').first(); await chartPoint.focus(); await page.getByRole('status').filter({ hasText: 'orders' }).waitFor({ timeout: 5000 })
    await page.goto(`${baseUrl}/products`); await page.getByRole('heading', { name: /products/i }).first().waitFor({ timeout: 10000 }); await waitForWorkspace(page); await page.locator('.products-table').waitFor({ timeout: 10000 }); await settleProductImages(page, '.products-table .product-thumb'); const productId = await page.evaluate(async ({ token }) => { const response = await fetch('/api/v1/products/?page=1&page_size=100&ordering=name', { headers: { Authorization: `Token ${token}` } }); const payload = await response.json(); return payload.results?.find(product => product.images?.length === 1)?.id || payload.results?.find(product => product.images?.length)?.id || null }, { token }); assert.ok(productId, 'no product with authenticated media was returned'); const productHref = `/products/${productId}`
    await sanitizeEvidence(page); await page.screenshot({ path: path.resolve(__dirname, `../../docs/testing/review-03-products-1440.png`), fullPage: true })
    await page.goto(`${baseUrl}${productHref}`); await page.getByRole('heading', { name: /Images|Product details/i }).first().waitFor({ timeout: 10000 }); await waitForWorkspace(page); await page.locator('.product-gallery').waitFor({ timeout: 10000 }); await settleProductImages(page, '.product-thumb'); const imageCount = await page.locator('.product-thumb img').count(); assert.ok(imageCount > 0, 'product detail did not expose an authenticated image element'); await sanitizeEvidence(page); await page.screenshot({ path: path.resolve(__dirname, `../../docs/testing/review-03-product-detail-1440.png`), fullPage: true })
    const detailRoutes = [['orders', 'orders'], ['customers', 'customers'], ['inventory', 'inventory'], ['expenses', 'expenses']]
    for (const [label, endpoint] of detailRoutes) { const id = await firstId(endpoint); assert.ok(id, `missing ${label} id`); await page.goto(`${baseUrl}/${label}/${id}`); await page.locator('main').waitFor({ timeout: 10000 }); await waitForWorkspace(page); const detailText = await page.locator('main').innerText(); assert.ok(detailText.length > 40, `${label} detail did not render actual content`); assert.doesNotMatch(detailText, /Details unavailable|Unable to load|not found/i, `${label} detail reported unavailable`); if (label === 'orders') { await page.locator('.order-panel .order-items').waitFor({ timeout: 10000 }); await page.getByRole('heading', { name: 'Item snapshots', exact: true }).waitFor({ timeout: 10000 }); await sanitizeEvidence(page); await page.screenshot({ path: path.resolve(__dirname, `../../docs/testing/review-03-order-detail-1440.png`), fullPage: true }) } }
    for (const route of ['/notifications', '/forecast']) { await page.goto(`${baseUrl}${route}`); await page.locator('main').waitFor({ timeout: 10000 }); assert.ok((await page.locator('main').innerText()).length > 20) }
    await page.goto(`${baseUrl}/settings`); await page.getByRole('heading', { name: 'Settings', exact: true }).waitFor({ timeout: 10000 }); await page.locator('#settings-store-panel').waitFor({ timeout: 10000 }); await page.getByRole('heading', { name: 'Make your storefront recognizable', exact: true }).waitFor({ timeout: 10000 }); await page.getByRole('tab', { name: 'Personal profile', exact: true }).click(); await page.locator('#settings-account-panel').waitFor({ timeout: 10000 }); await page.locator('#settings-personal-header').waitFor({ timeout: 10000 }); await waitForWorkspace(page); await sanitizeEvidence(page); await page.screenshot({ path: path.resolve(__dirname, `../../docs/testing/review-03-settings-1440.png`), fullPage: true })
    if (process.env.REVIEW_FOREIGN_PRODUCT_ID) {
      const foreignResponse = await apiStatus(`products/${process.env.REVIEW_FOREIGN_PRODUCT_ID}/`, token)
      assert.equal(foreignResponse, 404, 'cross-store product retrieval was not rejected')
    }
    if (process.env.REVIEW_TEMP_AUTH_TOKEN && process.env.REVIEW_TEMP_PRODUCT_ID) {
      const tempPage = await context.newPage()
      const tempErrors = []; const tempUnexpected = []
      tempPage.on('pageerror', error => tempErrors.push(error.message)); tempPage.on('console', message => { if (message.type() === 'error') tempErrors.push(message.text()) }); tempPage.on('response', response => { if (response.status() >= 400) tempUnexpected.push(`${response.status()} ${response.url()}`) })
      await tempPage.addInitScript(({ authToken }) => window.sessionStorage.setItem('selleros.auth.session.v1', JSON.stringify({ account: { id: 'review-03-temporary', email: 'review-03-temporary@example.test', display_name: 'Review Three' }, token: authToken })), { authToken: process.env.REVIEW_TEMP_AUTH_TOKEN })
      await tempPage.goto(`${baseUrl}/products/${process.env.REVIEW_TEMP_PRODUCT_ID}`); await tempPage.getByRole('heading', { name: /Product details/i }).waitFor({ timeout: 10000 }); await tempPage.locator('.product-gallery').waitFor({ timeout: 10000 })
      const red = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGP8zwACTGCSAQANHQEDgslx/wAAAABJRU5ErkJggg==', 'base64')
      const blue = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEklEQVR4nGNkYPjPwMDAxAAGAAsfAQMU4wsAAAAAAElFTkSuQmCC', 'base64')
      const uploadResponse = tempPage.waitForResponse(response => response.url().includes(`/products/${process.env.REVIEW_TEMP_PRODUCT_ID}/images/`) && response.request().method() === 'POST' && response.status() === 201)
      await tempPage.getByLabel('Add image').locator('input[type=file]').setInputFiles({ name: 'review-red.png', mimeType: 'image/png', buffer: red }); await uploadResponse
      await tempPage.locator('.product-gallery-item').waitFor({ timeout: 10000 }); const firstMeta = await (await fetch(`${baseUrl}/api/v1/products/${process.env.REVIEW_TEMP_PRODUCT_ID}/`, { headers: { Authorization: `Token ${process.env.REVIEW_TEMP_AUTH_TOKEN}` } })).json(); const firstImage = firstMeta.images[0]; const firstBytes = Buffer.from(await (await fetch(`${baseUrl}/api/v1/products/${process.env.REVIEW_TEMP_PRODUCT_ID}/images/${firstImage.id}/content/`, { headers: { Authorization: `Token ${process.env.REVIEW_TEMP_AUTH_TOKEN}` } })).arrayBuffer()); assert.ok(firstBytes.length > 0)
      const replacementResponse = tempPage.waitForResponse(response => response.url().includes(`/images/${firstImage.id}/`) && response.request().method() === 'PUT' && response.status() === 200)
      await tempPage.locator('.product-gallery-actions input[type=file]').first().setInputFiles({ name: 'review-blue.png', mimeType: 'image/png', buffer: blue }); await replacementResponse
      await tempPage.waitForFunction(({ imageId }) => [...document.querySelectorAll('.product-gallery-item')].some(item => item.textContent?.includes('Primary') && item.querySelector(`input[type=file]`)), { imageId: firstImage.id })
      const replacedMeta = await (await fetch(`${baseUrl}/api/v1/products/${process.env.REVIEW_TEMP_PRODUCT_ID}/`, { headers: { Authorization: `Token ${process.env.REVIEW_TEMP_AUTH_TOKEN}` } })).json(); const replacedImage = replacedMeta.images.find(image => image.id === firstImage.id); const replacedBytes = Buffer.from(await (await fetch(`${baseUrl}/api/v1/products/${process.env.REVIEW_TEMP_PRODUCT_ID}/images/${firstImage.id}/content/`, { headers: { Authorization: `Token ${process.env.REVIEW_TEMP_AUTH_TOKEN}` } })).arrayBuffer()); assert.ok(replacedBytes.length > 0); assert.equal(replacedImage.mime_type, firstImage.mime_type); assert.notDeepEqual(replacedBytes, firstBytes, 'replacement bytes did not change')
      const removeResponse = tempPage.waitForResponse(response => response.url().includes(`/images/${firstImage.id}/`) && response.request().method() === 'DELETE' && response.status() === 204); await tempPage.getByRole('button', { name: 'Remove' }).click(); await removeResponse
      await tempPage.goto(`${baseUrl}/settings`); await tempPage.getByRole('heading', { name: 'Settings', exact: true }).waitFor({ timeout: 10000 }); await tempPage.locator('#settings-store-panel').waitFor({ timeout: 10000 }); const logoInput = tempPage.locator('#settings-store-panel input[type=file]').first()
      const logoUpload = tempPage.waitForResponse(response => response.url().includes('/stores/current/branding/') && response.request().method() === 'POST' && response.status() === 200); await logoInput.setInputFiles({ name: 'review-logo-red.png', mimeType: 'image/png', buffer: red }); await logoUpload
      const logoReplace = tempPage.waitForResponse(response => response.url().includes('/stores/current/branding/') && response.request().method() === 'POST' && response.status() === 200); await logoInput.setInputFiles({ name: 'review-logo-blue.png', mimeType: 'image/png', buffer: blue }); await logoReplace
      await tempPage.getByRole('tab', { name: 'Personal profile', exact: true }).click(); await tempPage.locator('#settings-account-panel').waitFor({ timeout: 10000 }); const avatarInput = tempPage.locator('#settings-account-panel input[type=file]').first()
      const avatarUpload = tempPage.waitForResponse(response => response.url().includes('/auth/me/image/') && response.request().method() === 'POST' && response.status() === 200); await avatarInput.setInputFiles({ name: 'review-avatar-red.png', mimeType: 'image/png', buffer: red }); await avatarUpload
      assert.equal(await tempPage.locator('.platform-logo').innerText(), 'S'); assert.equal(await tempPage.locator('#settings-store-panel .settings-store-logo img').count(), 0); assert.equal(await tempPage.locator('#settings-account-panel .settings-personal-avatar img').count(), 1)
      await tempPage.getByRole('tab', { name: 'Store profile', exact: true }).click(); await tempPage.locator('#settings-store-panel').waitFor({ timeout: 10000 }); const logoRemove = tempPage.waitForResponse(response => response.url().includes('/stores/current/branding/') && response.request().method() === 'DELETE' && response.status() === 200); await tempPage.getByRole('button', { name: 'Remove', exact: true }).click(); await logoRemove
      await tempPage.getByRole('tab', { name: 'Personal profile', exact: true }).click(); await tempPage.locator('#settings-account-panel').waitFor({ timeout: 10000 }); const avatarRemove = tempPage.waitForResponse(response => response.url().includes('/auth/me/image/') && response.request().method() === 'DELETE' && response.status() === 200); await tempPage.getByRole('button', { name: 'Remove', exact: true }).click(); await avatarRemove
      assert.deepEqual(tempErrors, []); assert.deepEqual(tempUnexpected, []); await tempPage.close()
    }
    await page.goto(`${baseUrl}/`); await page.locator('.dashboard-kpis').waitFor({ timeout: 10000 }); await page.getByLabel('From').fill('2030-01-01'); await page.getByRole('textbox', { name: 'To' }).fill('2030-02-28'); const emptyResponse = page.waitForResponse(response => response.url().includes('/api/v1/analytics/dashboard/') && response.url().includes('start_date=2030-01-01') && response.url().includes('end_date=2030-02-28') && response.status() === 200); await page.getByRole('button', { name: 'Refresh overview' }).click(); await emptyResponse; await page.getByRole('status').filter({ hasText: 'No eligible delivery events were recorded in this period' }).waitFor({ timeout: 10000 }); const emptyLatestText = await page.locator('main').innerText(); assert.match(emptyLatestText, /historical completeness is unknown/i)
    for (const width of [375, 1440]) { await page.setViewportSize({ width, height: 900 }); const payload = await loadHistoricalDashboard(page); const chartGeometry = await page.evaluate(() => { const toggle = document.querySelector('.chart-toggle')?.getBoundingClientRect(); const donut = document.querySelector('.donut')?.getBoundingClientRect(); return { toggleFits: Boolean(toggle && toggle.right <= window.innerWidth + 1), donutCircular: Boolean(donut && Math.abs(donut.width - donut.height) <= 2) } }); assert.equal(chartGeometry.toggleFits, true, `chart controls clipped at ${width}px`); assert.equal(chartGeometry.donutCircular, true, `order-status donut lost circular geometry at ${width}px`); await sanitizeEvidence(page); await page.screenshot({ path: path.resolve(__dirname, `../../docs/testing/review-03-dashboard-${width}.png`), fullPage: true }); assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), `No horizontal overflow at ${width}px`); assert.ok(Number(payload.sales.totals.delivered_order_count) > 0, 'historical screenshot was not populated') }
    assert.deepEqual(errors, []); assert.deepEqual(unexpectedResponses, [], JSON.stringify(unexpectedResponses))
    console.log(JSON.stringify({ status: 'PASS', routes: ['dashboard', 'analytics', 'products', 'product-detail', 'orders', 'customers', 'inventory', 'expenses', 'settings', 'notifications', 'forecast'], dashboard_period: '2026-08-01..2026-08-31', analytics_period: '2026-08-01..2026-09-01', ui_kpis: historicalKpis, empty_latest_60_coverage: 'unknown', viewport_checks: [375, 1440], screenshots: ['review-03-dashboard-375.png', 'review-03-dashboard-1440.png', 'review-03-analytics-1440.png', 'review-03-products-1440.png', 'review-03-product-detail-1440.png', 'review-03-order-detail-1440.png', 'review-03-settings-1440.png'], chart_controls: ['daily', 'weekly', 'keyboard-tooltip'], authenticated_response_policy: 'unexpected 4xx/5xx fail; explicit 404 fixture asserted' }))
  } finally { if (browser) await browser.close() }
})().catch(error => { console.error(error); process.exitCode = 1 })
