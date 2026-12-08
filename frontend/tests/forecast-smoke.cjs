// Exercises the real Forecast route with localhost API mocks; no seller data is used.
const { chromium } = require('playwright')
const { spawn } = require('node:child_process')
const assert = require('node:assert/strict')
const path = require('node:path')
const productId = '00000000-0000-4000-8000-000000000801'
const unavailable = { product_id: productId, as_of: '2026-11-29', horizon_days: 7, result_state: 'unavailable', observed_history: { start_date: null, end_date: '2026-11-29', coverage_state: 'unknown', observed_day_count: 0 }, source: null, eligibility: { eligible: false, reasons: ['history_coverage_unknown'] }, estimates: [], interval: null, model: { policy_version: 'forecast-v1-daily', artifact_id: null, model_version: null, provenance: 'not_available', ml_artifact_state: 'unavailable_synthetic_research_only' }, warnings: ['history_coverage_unknown'] }
const product = { id: productId, name: 'Synthetic research product', sku: 'RUP-SYN-P-0001', category: 'Research', description: '', brand: '', supplier_name: '', selling_price: '100.00', unit_cost: '50.00', has_variants: false, is_active: true, created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z', images: [] }
;(async () => {
  const root = path.resolve(__dirname, '..'); const port = '18779'
  const server = spawn(process.execPath, [path.join(root, 'node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', port, '--strictPort'], { cwd: root, stdio: 'pipe', windowsHide: true, env: { ...process.env, VITE_API_BASE_URL: `http://127.0.0.1:${port}/api/v1/` } })
  let output = ''; server.stdout.on('data', value => { output += value }); server.stderr.on('data', value => { output += value }); let browser
  try {
    for (let attempt = 0; attempt < 60 && !/Local:\s+http:\/\/127\.0\.0\.1:18779\//.test(output); attempt++) await new Promise(resolve => setTimeout(resolve, 250))
    assert.ok(/Local:\s+http:\/\/127\.0\.0\.1:18779\//.test(output), `Forecast test server starts. ${output}`)
    browser = await chromium.launch({ channel: 'msedge', headless: true }); const page = await browser.newPage(); const errors = []
    page.on('pageerror', error => errors.push(error.message)); page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
    await page.goto(`http://127.0.0.1:${port}/forecast`); assert.equal(await page.getByRole('heading', { name: 'Forecasts are store-scoped', exact: true }).count(), 1)
    await page.route('**/api/v1/**', route => { const url = route.request().url(); if (url.includes('/forecasts/products/')) return route.fulfill({ contentType: 'application/json', body: JSON.stringify(unavailable) }); if (url.includes('/products/')) return route.fulfill({ contentType: 'application/json', body: JSON.stringify({ count: 1, next: null, previous: null, results: [product] }) }); return route.fulfill({ contentType: 'application/json', body: JSON.stringify({}) }) })
    await page.addInitScript(() => window.sessionStorage.setItem('selleros.auth.session.v1', JSON.stringify({ account: { id: '00000000-0000-4000-8000-000000000001', email: 'seller@example.test' }, token: 'test-token' })))
    await page.goto(`http://127.0.0.1:${port}/forecast`); await page.getByRole('tab', { name: 'Product detail' }).click(); await page.locator('label').filter({ hasText: 'Authorized product' }).locator('select').selectOption(productId); await page.getByLabel('Completed history through').fill('2026-11-29'); await page.getByRole('button', { name: 'Check forecast' }).click()
    await page.getByRole('heading', { name: 'Numerical forecast unavailable' }).waitFor(); assert.ok((await page.locator('body').innerText()).includes('Synthetic-trained ML artifacts are not used for seller forecasts'))
    for (const width of [375, 1280]) { await page.setViewportSize({ width, height: 800 }); await page.goto(`http://127.0.0.1:${port}/forecast`); await page.getByRole('tab', { name: 'Product detail' }).click(); assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)) }
    assert.deepEqual(errors, []); console.log('PASS: forecast sign-in, unavailable safety state, and responsive route')
  } finally { if (browser) await browser.close(); if (server.exitCode === null) { const exited = new Promise(resolve => server.once('exit', resolve)); server.kill(); await exited } }
})().catch(error => { console.error(error); process.exitCode = 1 })
