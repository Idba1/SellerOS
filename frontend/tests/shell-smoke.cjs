// Uses an externally supplied Playwright installation; no project dependency added.
const { chromium } = require('playwright')
const { spawn } = require('node:child_process')
const assert = require('node:assert/strict')
const path = require('node:path')

;(async () => {
  const root = path.resolve(__dirname, '..')
  const server = spawn(process.execPath, [path.join(root, 'node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', '18767', '--strictPort'], { cwd: root, stdio: 'pipe', windowsHide: true })
  let browser
  try {
    let ready = false
    for (let attempt = 0; attempt < 60; attempt++) {
      if (server.exitCode !== null) throw new Error('Test server exited')
      try { ready = (await fetch('http://127.0.0.1:18767/')).ok } catch {}
      if (ready) break
      await new Promise(resolve => setTimeout(resolve, 250))
    }
    assert.ok(ready, 'Test server starts')
    browser = await chromium.launch({ channel: 'msedge', headless: true })
    const page = await browser.newPage()
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
    await page.goto('http://127.0.0.1:18767/')
    assert.equal(await page.locator('aside .brand').count(), 1)
    assert.equal(await page.locator('.topbar-title').textContent(), 'Dashboard')
    assert.equal(await page.locator('.profile').getAttribute('aria-label'), 'Open seller account menu')
    assert.equal(await page.locator('.profile strong').textContent(), 'Guest seller')
    assert.equal(await page.locator('.profile-copy > span').textContent(), 'Sign in required')
    await page.getByRole('button', { name: 'Open seller account menu' }).click()
    assert.equal(await page.getByRole('link', { name: 'Sign in' }).count(), 1)
    await page.keyboard.press('Escape')
    assert.equal(await page.getByRole('link', { name: 'Sign in' }).count(), 0)
    assert.equal(await page.locator('.kpi-card').count(), 4)
    assert.equal(await page.locator('.kpi-value').first().textContent(), '720')
    await page.getByLabel('Demo period').selectOption('3')
    assert.equal(await page.locator('.kpi-value').first().textContent(), '240')
    assert.equal(await page.locator('.kpi-value').nth(1).textContent(), '2')
    for (const state of ['loading', 'empty', 'error', 'unavailable']) {
      await page.getByLabel('Preview state').selectOption(state)
      assert.equal(await page.locator('.kpi-card').count(), 0)
      assert.equal(await page.locator('.dashboard-state').count(), 1)
    }
    await page.getByRole('button', { name: 'Show synthetic sample' }).click()
    await page.getByLabel('Demo period').selectOption('7')
    await page.goto('http://127.0.0.1:18767/products')
    assert.equal(await page.locator('.product-table tbody tr').count(), 4)
    await page.getByLabel('Search demo products').fill('  TOTE  ')
    assert.equal(await page.locator('.product-table tbody tr').count(), 1)
    await page.getByRole('button', { name: 'Clear filters' }).click()
    await page.getByRole('combobox', { name: /^Category/ }).selectOption('Accessories')
    assert.equal(await page.locator('.product-table tbody tr').count(), 2)
    await page.getByRole('combobox', { name: /^Recorded stock/ }).selectOption('zero')
    assert.equal(await page.locator('.product-table tbody tr').count(), 1)
    assert.ok((await page.locator('.product-table tbody').textContent()).includes('Travel pouch'))
    const detail = page.getByLabel('View demo details for Travel pouch')
    await detail.focus()
    await page.keyboard.press('Enter')
    assert.equal(await page.locator('.product-details').getAttribute('open'), '')
    await page.getByLabel('Search demo products').fill('no-match')
    assert.equal(await page.locator('.product-empty').count(), 1)
    for (const state of ['loading', 'empty', 'error', 'unavailable']) {
      await page.getByLabel('Preview state').selectOption(state)
      assert.equal(await page.locator('.product-table').count(), 0)
      assert.equal(await page.locator('.dashboard-state').count(), 1)
    }
    await page.getByRole('button', { name: 'Show synthetic sample' }).click()
    await page.getByRole('button', { name: 'Clear filters' }).click()
    await page.goto('http://127.0.0.1:18767/inventory')
    assert.equal(await page.locator('.product-table tbody tr').count(), 4)
    await page.goto('http://127.0.0.1:18767/orders')
    assert.equal(await page.locator('.order-table tbody tr').count(), 4)
    await page.goto('http://127.0.0.1:18767/analytics')
    assert.equal(await page.locator('.analytics-value').first().textContent(), '720')
    await page.getByLabel('From date').fill('2026-10-12')
    assert.equal(await page.locator('.analytics-value').first().textContent(), '240')
    assert.equal(await page.locator('.analytics-value').nth(1).textContent(), '1')
    await page.getByLabel('To date').fill('2026-10-11')
    assert.equal(await page.locator('.date-error').count(), 1)
    assert.equal(await page.locator('.analytics-metrics').count(), 0)
    await page.getByRole('button', { name: 'Reset range' }).click()
    await page.getByLabel('From date').fill('2027-01-01')
    await page.getByLabel('To date').fill('2027-01-02')
    assert.equal(await page.getByRole('heading', { name: 'No demo records in this range' }).count(), 1)
    await page.getByRole('button', { name: 'Reset range' }).click()
    for (const state of ['loading', 'empty', 'error', 'unavailable']) {
      await page.getByLabel('Preview state', { exact: true }).selectOption(state)
      assert.equal(await page.locator('.analytics-metrics').count(), 0)
    }
    await page.getByRole('button', { name: 'Show synthetic sample' }).click()
    assert.equal(await page.locator('.analytics-unavailable .badge').count(), 5)
    await page.getByText('View chart values as a table', { exact: true }).click()
    assert.equal(await page.locator('.chart-data tbody tr').count(), 7)
    await page.goto('http://127.0.0.1:18767/orders')
    assert.equal(await page.locator('.order-count').first().textContent(), '4')
    await page.getByLabel('Search demo orders').fill(' CUSTOMER B ')
    assert.equal(await page.locator('.order-table tbody tr').count(), 1)
    await page.getByRole('button', { name: 'Clear filters' }).click()
    await page.getByLabel('Fulfillment status', { exact: true }).selectOption('Shipped')
    assert.ok((await page.locator('.order-table tbody').textContent()).includes('DEMO-O103'))
    await page.getByRole('button', { name: 'Clear filters' }).click()
    await page.getByLabel('From date').fill('2026-10-12')
    await page.getByLabel('To date').fill('2026-10-13')
    assert.equal(await page.locator('.order-table tbody tr').count(), 2)
    await page.getByLabel('To date').fill('2026-10-11')
    assert.equal(await page.locator('.date-error').count(), 1)
    assert.equal(await page.locator('.order-table').count(), 0)
    await page.getByRole('button', { name: 'Clear filters' }).click()
    const orderDetail = page.getByLabel('View demo details for DEMO-O104')
    await orderDetail.focus()
    await page.keyboard.press('Enter')
    assert.equal(await page.locator('.order-details').first().getAttribute('open'), '')
    await page.getByLabel('Search demo orders').fill('no-match')
    assert.equal(await page.locator('.order-empty').count(), 1)
    for (const state of ['loading', 'empty', 'error', 'unavailable']) {
      await page.getByLabel('Preview state', { exact: true }).selectOption(state)
      assert.equal(await page.locator('.order-table').count(), 0)
      assert.equal(await page.locator('.order-summary').count(), 0)
    }
    await page.getByRole('button', { name: 'Show synthetic sample' }).click()
    await page.getByRole('button', { name: 'Clear filters' }).click()
    assert.equal(await page.locator('.order-table tbody tr').count(), 4)
    await page.goto('http://127.0.0.1:18767/')
    const links = await page.locator('nav a').evaluateAll(items => items.map(item => ({ path: item.getAttribute('href'), title: item.textContent })))
    assert.equal(links.length, 14)
    for (const link of links) {
      await page.goto(`http://127.0.0.1:18767${link.path}`)
      assert.equal(await page.locator('h1').textContent(), link.title)
      assert.equal(await page.locator('nav a[aria-current="page"]').count(), 1)
      assert.equal(await page.title(), `${link.title} | SellerOS`)
      assert.equal(await page.locator('.topbar-title').textContent(), link.title)
      assert.equal(await page.locator('main').count(), 1)
    }
    await page.goto('http://127.0.0.1:18767/products/?example=1')
    assert.equal(await page.locator('h1').textContent(), 'Products')
    await page.goto('http://127.0.0.1:18767/missing-page')
    assert.equal(await page.locator('h1').textContent(), 'Page not found')
    assert.equal(await page.locator('nav a[aria-current]').count(), 0)
    await page.getByRole('link', { name: 'Return to dashboard' }).click()
    assert.equal(await page.locator('h1').textContent(), 'Dashboard')
    await page.goto('http://127.0.0.1:18767/')
    await page.keyboard.press('Tab')
    assert.equal(await page.locator(':focus').textContent(), 'Skip to main content')
    await page.keyboard.press('Enter')
    assert.equal(await page.locator(':focus').getAttribute('id'), 'main-content')
    await page.goto('http://127.0.0.1:18767/')
    await page.keyboard.press('Tab') // skip link
    await page.keyboard.press('Tab') // brand
    await page.keyboard.press('Tab') // dashboard
    await page.keyboard.press('Tab') // products
    assert.equal(await page.locator(':focus').textContent(), 'Products')
    await page.keyboard.press('Enter')
    await page.waitForURL('**/products')
    assert.equal(await page.locator('h1').textContent(), 'Products')
    for (const width of [375, 1280]) {
      await page.setViewportSize({ width, height: 800 })
      for (const route of links.map(link => link.path)) {
        await page.goto(`http://127.0.0.1:18767${route}`)
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), `No horizontal overflow at ${width} on ${route}`)
      }
    }
    assert.deepEqual(errors, [])
    if (process.env.SELLEROS_SCREENSHOT) {
      await page.goto('http://127.0.0.1:18767/analytics')
      await page.screenshot({ path: process.env.SELLEROS_SCREENSHOT, fullPage: true })
    }
    console.log('PASS: 14 routes/titles, dashboard/catalogue/orders/analytics interactions, preview states, keyboard navigation, 404 recovery, all-route mobile/desktop overflow, and console checks')
  } finally {
    if (browser) await browser.close()
    if (server.exitCode === null) {
      const exited = new Promise(resolve => server.once('exit', resolve))
      server.kill()
      await exited
    }
  }
})().catch(error => { console.error(error); process.exitCode = 1 })
