const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const paths = [
  'dashboard',
  'ai',
  'list',
  'c360/200001',
  'portfolio',
  'leads',
  'smart-note',
  'agent',
  'agents',
  'tools',
  'kbm',
  'knowledge-admin',
  'ingestion',
  'gateway',
  'admin',
  'kbm-portal',
  'login',
]
const dir = process.env.VAB_CAPTURE
if (dir) fs.mkdirSync(dir, { recursive: true })
async function run() {
  const b = await chromium.launch({ channel: 'chrome' })
  const failures = []
  try {
    for (const [width, theme] of [
      [1440, 'light'],
      [390, 'light'],
      [1024, 'dark'],
    ]) {
      const p = await b.newPage({ viewport: { width, height: 960 } })
      await p.addInitScript((value) => localStorage.setItem('vab_theme_mode', value), theme)
      let id
      p.on('pageerror', (e) => failures.push([width, id, e.message.slice(0, 130)]))
      for (const path of paths) {
        id = path.split('/')[0]
        if (id === 'login')
          await p.route('**/api/auth/me', (r) => r.fulfill({ status: 401, json: { detail: 'Đăng nhập' } }))
        await p.goto('http://127.0.0.1:15176/' + path)
        await p
          .locator(
            id === 'login'
              ? 'input[type=password]'
              : id === 'kbm-portal'
                ? 'header:has-text("KBM Platform")'
                : 'main',
          )
          .first()
          .waitFor({ timeout: 3000 })
          .catch(() => failures.push([width, id, 'missing screen']))
        await p.waitForTimeout(370)
        const info = await p.evaluate(() => [
          document.documentElement.scrollWidth - innerWidth,
          ...[...document.querySelectorAll('main,main>div,header h1')]
            .filter((x) => x.clientWidth && x.scrollWidth > x.clientWidth + 4)
            .map((x) => x.tagName + ' ' + (x.scrollWidth - x.clientWidth)),
        ])
        if (
          info.length > 1 ||
          info[0] ||
          !(await p.locator('body').innerText()) ||
          (!p.url().includes(path) && id !== 'login')
        )
          failures.push([width, id, info, p.url()])
        if (dir) await p.screenshot({ path: dir + '/' + id + width + '.png' })
      }
      console.log(width, theme, failures)
      await p.close()
    }
    assert.deepEqual(failures, [])
  } finally {
    await b.close()
  }
}
run().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
