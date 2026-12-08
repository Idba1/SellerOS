// Verifies the current application shell (store-centric navigation), not the
// retired static preview shell that this check originally exercised.
const { chromium } = require('playwright')
const { spawn } = require('node:child_process')
const assert = require('node:assert/strict')
const path = require('node:path')

;(async () => {
  const root = path.resolve(__dirname, '..')
  const port = '18767'
  const server = spawn(process.execPath, [path.join(root, 'node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', port, '--strictPort'], { cwd: root, stdio: 'pipe', windowsHide: true })
  let browser
  try {
    let ready = false
    for (let attempt = 0; attempt < 60; attempt++) {
      if (server.exitCode !== null) throw new Error('Test server exited')
      try { ready = (await fetch(`http://127.0.0.1:${port}/`)).ok } catch {}
      if (ready) break
      await new Promise(resolve => setTimeout(resolve, 250))
    }
    assert.ok(ready, 'Test server starts')
    browser = await chromium.launch({ channel: 'msedge', headless: true })
    const page = await browser.newPage()
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    page.on('console', message => { if (message.type() === 'error' && !/server responded with a status of (401|404) \((Unauthorized|Not Found)\)/i.test(message.text())) errors.push(message.text()) })
    await page.goto(`http://127.0.0.1:${port}/`)
    assert.equal(await page.locator('aside .brand').count(), 1)
    assert.equal(await page.locator('.topbar-title').textContent(), 'Dashboard')
    assert.equal(await page.locator('.store-topbar-button').getAttribute('aria-label'), 'Open store menu')
    assert.equal(await page.locator('.nav-group').count(), 3)
    assert.deepEqual(await page.locator('.nav-label').allTextContents(), ['Workspace', 'Intelligence', 'Manage'])
    assert.equal(await page.locator('nav a').count(), 15)
    await page.getByRole('button', { name: 'Open store menu' }).click()
    assert.equal(await page.getByRole('menuitem', { name: 'Sign in' }).count(), 1)
    await page.keyboard.press('Escape')
    assert.equal(await page.getByRole('menuitem', { name: 'Sign in' }).count(), 0)
    for (const width of [375, 768, 1280, 1440, 1920]) {
      await page.setViewportSize({ width, height: 800 })
      await page.goto(`http://127.0.0.1:${port}/`)
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), `No horizontal overflow at ${width}px`)
      if (width <= 640) {
        assert.equal(await page.locator('.sidebar.sidebar-open').count(), 0)
        await page.getByRole('button', { name: 'Open navigation menu' }).click()
        assert.equal(await page.locator('.sidebar.sidebar-open').count(), 1)
        assert.equal(await page.getByRole('link', { name: 'Notifications' }).count(), 1)
        await page.getByRole('button', { name: 'Close navigation menu' }).click()
      }
    }
    await page.goto(`http://127.0.0.1:${port}/products`)
    await page.goBack(); await page.goForward()
    assert.equal(await page.locator('.topbar-title').textContent(), 'Products')
    assert.deepEqual(errors, [])
    console.log('PASS: current shell branding, three navigation groups, store menu, mobile drawer, responsive widths, and browser history')
  } finally {
    if (browser) await browser.close()
    if (server.exitCode === null) {
      const exited = new Promise(resolve => server.once('exit', resolve))
      server.kill()
      await exited
    }
  }
})().catch(error => { console.error(error); process.exitCode = 1 })
