// Authenticated localhost acceptance smoke. The token is supplied only by the
// caller environment and is never written to source, screenshots, or logs.
const { chromium } = require('playwright')
const { spawn } = require('node:child_process')
const assert = require('node:assert/strict')
const path = require('node:path')

const token = process.env.REVIEW_AUTH_TOKEN
if (!token) throw new Error('REVIEW_AUTH_TOKEN is required for this local-only test.')

;(async () => {
  const port = '5173'; let browser
  try {
    browser = await chromium.launch({ channel: 'msedge', headless: true }); const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } }); const errors = []; const unexpectedResponses = []
    page.on('response', response => { if (response.status() >= 400 && response.status() !== 401) unexpectedResponses.push(`${response.status()} ${response.url()}`) })
    page.on('pageerror', error => errors.push(error.message)); page.on('console', message => { if (message.type() === 'error' && !/401 \(Unauthorized\)/i.test(message.text())) errors.push(message.text()) })
    await page.addInitScript(value => window.sessionStorage.setItem('selleros.auth.session.v1', JSON.stringify({ account: { id: 'de185d9f-a0dd-44db-bbce-783a9c841a3f', email: 'moniraislam793@gmail.com' }, token: value })), token)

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

    await page.goto(`http://127.0.0.1:${port}/analytics`); await page.getByRole('heading', { name: 'Analytics', exact: true }).waitFor({ timeout: 10000 }); assert.equal(await page.locator('main').count(), 1)
    await page.goto(`http://127.0.0.1:${port}/products`); await page.getByRole('heading', { name: /products/i }).first().waitFor({ timeout: 10000 }); const productHref = await page.evaluate(async () => { const session = JSON.parse(window.sessionStorage.getItem('selleros.auth.session.v1') || '{}'); const response = await fetch('/api/v1/products/?page=1&page_size=1&ordering=name', { headers: { Authorization: `Token ${session.token}` } }); const payload = await response.json(); return payload.results?.[0]?.id ? `/products/${payload.results[0].id}` : null }); assert.ok(productHref)
    await page.goto(`http://127.0.0.1:${port}${productHref}`); await page.getByRole('heading', { name: /Images|Product details/i }).first().waitFor({ timeout: 10000 })
    for (const route of ['/orders', '/customers', '/inventory', '/expenses', '/settings', '/notifications', '/forecast']) { await page.goto(`http://127.0.0.1:${port}${route}`); await page.locator('main').waitFor({ timeout: 10000 }); assert.ok(await page.locator('main').innerText()) }
    for (const width of [375, 1440]) { await page.setViewportSize({ width, height: 900 }); await page.goto(`http://127.0.0.1:${port}/`); await page.getByRole('heading', { name: 'Automatic business overview' }).waitFor({ timeout: 10000 }); await page.screenshot({ path: path.resolve(__dirname, `../../docs/testing/review-01-dashboard-${width}.png`), fullPage: true }); assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), `No horizontal overflow at ${width}px`) }
    assert.deepEqual(errors, []); assert.deepEqual(unexpectedResponses, [], JSON.stringify(unexpectedResponses))
    console.log(JSON.stringify({ status: 'PASS', routes: ['dashboard', 'analytics', 'products', 'product-detail', 'orders', 'customers', 'inventory', 'expenses', 'settings', 'notifications', 'forecast'], dashboard_period: '2026-08-01..2026-08-31', ui_kpis: historicalKpis, viewport_checks: [375, 1440] }))
  } finally { if (browser) await browser.close() }
})().catch(error => { console.error(error); process.exitCode = 1 })
