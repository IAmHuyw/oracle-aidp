const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const origin = process.env.VAB_UI || 'http://127.0.0.1:5173'
async function run() {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    const page = await browser.newPage()
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    const user = {
      username: 'fixture',
      display_name: 'QA',
      role_name: 'HO_ADMIN',
      branch_id: 'ALL',
      permissions: {
        tabs: [
          'dashboard',
          'list',
          'portfolio',
          'leads',
          'ai',
          'agents',
          'agent',
          'tools',
          'kbm',
          'knowledge-admin',
          'gateway',
          'ingestion',
          'admin',
        ],
        capabilities: ['manage_kb', 'manage_all_users', 'view_audit'],
      },
    }
    const agents = ['Trợ lý VietABank Tổng hợp', 'Trợ lý tư vấn tín dụng', 'Trợ lý CSKH & Xử lý Sự cố'].map(
      (name, i) => ({
        id: i ? 'agent_' + i : 'general_rm',
        agent_id: i ? 'agent_' + i : 'general_rm',
        name,
        short_name: name,
        version: 1,
        rpm: 30,
        description: 'Tra cứu hồ sơ khách hàng, kiểm tra chính sách và gợi ý phương án tư vấn phù hợp.',
        can_edit: true,
        created_by: user.username,
        status: i === 1 ? 'DRAFT' : 'PUBLISHED',
        is_system: i !== 1,
        badge: 'RM',
        memory_enabled: true,
        model_name: 'gemini-test',
        kb_scope: 'ALL',
        kb_scope_label: 'Kho tri thức',
        tools: ['policy_rag_search', 'customer_profile_search'],
      }),
    )
    const fixtures = {
      'auth/me': { user },
      tools: [
        {
          code: 'policy_rag_search',
          label: 'Tra cứu kho tri thức',
          kind: 'Function',
          enabled: true,
          agents: ['Trợ lý RM'],
          declaration: { parameters: { type: 'OBJECT', properties: { query: { type: 'STRING' } } } },
        },
      ],
      'kb/ingestion/sources': [
        { source: 'File Server', connected: false },
        { source: 'Google Drive', connected: false },
      ],
      'kb/ingestion/jobs': [],
      'kb/ingestion/runs': [],
      'kb/ingestion/pipeline': { source: 'File Server', mode: 'FIXED', minutes: 60 },
      'kb/groups': [{ group_name: 'Khối bán lẻ', members: ['fixture'] }],
      'admin/users': { users: [{ ...user, is_active: true }], meta: {} },
      'agent/catalog': {
        agents,
        prompt_groups: [
          {
            id: 'analytics',
            title: 'Phân tích danh mục',
            prompts: [
              { text: 'Liệt kê các khoản tiền gửi sắp đáo hạn', tag: 'THỐNG KÊ' },
              { text: 'Khách hàng nào cần liên hệ hôm nay?', tag: 'CHĂM SÓC' },
            ],
          },
        ],
      },
      'kb/grants': [],
      'kb/effective-access': ['VIEW', 'RETRIEVE', 'DOWNLOAD'].map((action) => ({
        action,
        allowed: action === 'VIEW',
        scope: ['NHBL'],
        reason: 'Phạm vi thử nghiệm',
      })),
      'kb/documents': {
        documents: [
          {
            doc_id: 1,
            doc_code: 'QA-01',
            title: 'Hướng dẫn đăng ký Smart OTP',
            version_no: 2,
            status: 'ACTIVE',
            domains: [],
          },
        ],
      },
      'gateway/config': {
        mask: [],
        input: '',
        providers: [
          {
            id: 'gem',
            name: 'Gemini',
            enabled: true,
            supported_driver: true,
            key_configured: true,
            models: [],
          },
        ],
        apps: [
          {
            id: 'agent',
            name: 'Agent',
            enabled: true,
            routeChain: [{ providerId: 'gem', enabled: true, modelCode: 'gemini-test' }],
          },
        ],
      },
      'gateway/providers': ['gemini-test'],
      'gateway/logs': [503, 503, 200].map((status, i) => ({
        status,
        model: 'gemini-test',
        created_at: new Date(Date.now() - 240000 * i).toISOString(),
        request_id: 'testrequest',
        feature: 'agent',
        latency_ms: 30,
        tokens: 40,
        attempt: i + 1,
      })),
      'gateway/metrics': { requests: 1, successes: 1, attempts: 3, tokens: 120, blocked: 0 },
      'gateway/policies': { enabled: true, fallback: '', price_per_million: 0 },
      'gateway/playground': ['1 · HTTP 503', '2 · HTTP 503', '3 · HTTP 200'],
      'agent/agents': { agents, meta: {} },
      'menu-permissions': [
        { role: user.role_name, default_tab: 'dashboard', tabs: user.permissions.tabs, hidden: [] },
      ],
      reconciliation: [],
    }
    await page.route('**/api/**', (route) => {
      const path = new URL(route.request().url()).pathname.slice(5)
      return route.fulfill({
        json: fixtures[path] || {},
        headers: { 'Access-Control-Allow-Credentials': 'true', 'Access-Control-Allow-Origin': origin },
      })
    })
    for (const width of [1440, 1024, 390]) {
      await page.setViewportSize({ width, height: 900 })
      for (const [path, selector] of Object.entries({
        agent: '.assist-picks button',
        tools: '.tr-grid button.tr-row',
        gateway: '.ops-tabs',
        ingestion: '.ops-tabs',
        'knowledge-admin': '.ops-tabs',
        kbm: '.ops-tabs',
        agents: 'input[placeholder*="mã Agent"]',
        admin: 'button:has-text("Phân quyền menu")',
      })) {
        await page.goto(origin + '/' + path)
        await page
          .locator(selector)
          .first()
          .waitFor({ timeout: 5000 })
          .catch((err) => {
            throw Error(path + ' ' + errors.join(',') + ' ' + err.message)
          })
        await page.waitForTimeout(250)
        if (process.env.VAB_CAPTURE)
          await page.screenshot({ path: process.env.VAB_CAPTURE + '/' + path + width + '-start.png' })
        if (path === 'agents') {
          await page.locator('.vab-ah-tab').filter({ hasText: 'Bản nháp' }).click()
          assert.equal(await page.locator('.vab-ah-card').count(), 1)
          await page.getByRole('button', { name: 'Hạn mức', exact: true }).click()
          await page
            .locator('.vab-ah-detail')
            .filter({ hasText: '30 yêu cầu / phút' })
            .waitFor({ timeout: 2000 })
        }
        if (path === 'kbm') {
          await page.getByRole('button', { name: 'Đóng góp tài liệu' }).click()
          await page.getByText('Soạn thảo trực tiếp').click()
          await page.locator('.contribution textarea').fill('Nội dung thử')
          await page.getByText('Tiếp tục phân loại').click()
          await page.locator('.contribution input[name=title]').fill('Văn bản mẫu')
          for (let i = 0; i < 3; i++) await page.locator('.contribution').getByText('Quay lại').click()
          await page.getByRole('button', { name: 'Đăng ký Smart OTP', exact: true }).click()
          await page.locator('[placeholder="Đặt câu hỏi về tài liệu..."]').waitFor({ timeout: 2000 })
          assert.equal(
            await page.locator('[placeholder="Đặt câu hỏi về tài liệu..."]').inputValue(),
            'Đăng ký Smart OTP',
          )
        }
        if (path === 'tools') {
          await page.locator('.tr-search input[type=search]').fill('policy_rag_search')
          assert.equal(await page.locator('.tr-panel button.tr-row').count(), 1)
          await page.getByRole('button', { name: 'Tham số', exact: true }).click()
          await page.getByText('Schema JSON').waitFor({ timeout: 2000 })
          await page.getByText('Kiểm thử công cụ').click()
          await page.locator('[role=dialog]').waitFor({ timeout: 2000 })
          await page.keyboard.press('Escape')
        }
        if (['gateway', 'ingestion', 'knowledge-admin', 'kbm'].includes(path)) {
          for (const button of await page.locator('.ops-tabs').first().locator('button').all()) {
            await button.click()
            await page.waitForTimeout(70)
          }
        }
        if (path === 'admin') await page.locator(selector).first().click()
        if (path === 'gateway') {
          await page.getByLabel('Tình huống').click()
          await page.getByRole('option', { name: 'Mô hình chính bị lỗi' }).click()
          await page.getByRole('button', { name: 'Chạy thử', exact: true }).click()
          await page.getByText(/3 · HTTP 200/).waitFor({ timeout: 2000 })
        }
        if (process.env.VAB_CAPTURE)
          await page.screenshot({ path: process.env.VAB_CAPTURE + '/' + path + width + '.png' })
        assert.equal(
          await page.evaluate(() => document.documentElement.scrollWidth > innerWidth),
          false,
          path + ' overflow ' + width,
        )
        assert.deepEqual(errors, [])
      }
      console.log(width, 'passed')
    }
  } finally {
    await browser.close()
  }
}
run().catch((err) => {
  console.error(err)
  process.exitCode = 1
})
