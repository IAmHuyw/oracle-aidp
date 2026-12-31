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
      username: 'rm_hn01',
      display_name: 'Nguyễn Thu Hà',
      role_name: 'BRANCH_RM',
      branch_id: 'HN01',
      can_view_pii: 1,
      permissions: {
        tabs: ['dashboard', 'list', 'c360', 'portfolio', 'leads', 'agent'],
        capabilities: ['create_lead', 'create_smart_note', 'close_incident', 'export_data'],
      },
    }

    const baseProfile = {
      cif: '200012',
      full_name: 'Khách Không Nhu Cầu',
      segment: 'Mass',
      branch_id: 'HN01',
      branch_name: 'CN Hà Nội',
      rm_name: 'Nguyễn Thu Hà',
      age: 35,
      dob: '1991-05-10',
      phone: '0912345678',
      id_card: '001088001234',
      total_assets: 0,
      casa_balance: 0,
      deposit_balance: 0,
      loan_remaining_balance: 0,
      credit_rating: 'UNKNOWN',
      sales_suppressed: 0,
      sales_block_kind: null,
      open_incident_count: 0,
    }

    const noActionDetail = {
      user,
      decision_id: 'DEC-NO-ACTION-1',
      profile: {
        ...baseProfile,
        next_best_action: 'NO_ACTION',
        next_best_offer_code: 'NO_OFFER',
        next_best_offer: 'Không có đề xuất sản phẩm',
        has_offer: false,
        decision_outcome: 'NO_ACTION',
        propensity_score: null,
        contact_policy_status: 'ALLOWED',
        rm_action_guidance: 'Hiện chưa có tín hiệu nhu cầu, sự cố dịch vụ hay hồ sơ cần bổ sung.',
        eligibility_summary: {
          VAB_TD_RENEWAL_VIP: { status: 'INELIGIBLE', reason: 'Không có sổ' },
          VAB_VISA_CLASSIC: { status: 'UNKNOWN', reason: 'Thiếu xếp hạng tín dụng' },
        },
      },
      portfolio_summary: {},
      profitability: {},
      unified_products: [],
      signals: [],
      relationships: { companies: [], individuals: [] },
      risk_snapshot: { cic: {}, aml: [], fraud: [] },
      spending: { categories: [], monthly_trend: [], top_merchants: [] },
      ai_insights: [],
      nbo_drivers: ['Hiện chưa có tín hiệu nhu cầu.'],
      care_steps: [{ title: 'Chưa cần liên hệ chủ động', timing: 'Theo dõi hồ sơ', tone: 'neutral' }],
      timeline: [],
      deposits: [],
      loans: [],
      cards: [],
      holdings: [],
      interactions: [],
      offers: [],
      leads: [],
      decision_history: [],
    }

    const salesDetail = {
      ...noActionDetail,
      decision_id: 'DEC-SALES-1',
      profile: {
        ...baseProfile,
        cif: '200003',
        full_name: 'Khách Đủ Điều Kiện',
        segment: 'Priority',
        total_assets: 2200000000,
        credit_rating: 'A',
        next_best_action: 'PROACTIVE_RETENTION_CALL',
        next_best_offer_code: 'VAB_TD_RENEWAL_VIP',
        next_best_offer: 'Gói Tái tục Tiết kiệm Ưu đãi Priority',
        has_offer: true,
        decision_outcome: 'NBA_WITH_NBO',
        propensity_score: 93,
        contact_policy_status: 'ALLOWED',
        offer_details: {
          offer_id: 'OFF_TD_RENEWAL_VIP_2026',
          effective_to: '2027-12-31',
          fee_policy: 'Theo biểu phí tiền gửi hiện hành',
        },
        rm_action_guidance: 'Sổ đáo hạn sau 8 ngày. Xác nhận nhu cầu tái tục.',
        eligibility_summary: {
          VAB_TD_RENEWAL_VIP: { status: 'ELIGIBLE', reason: 'Đạt điều kiện sơ bộ' },
          VAB_VISA_PLATINUM: { status: 'ELIGIBLE', reason: 'Đạt điều kiện sơ bộ' },
          VAB_CREDIT_LIMIT_UP: { status: 'INELIGIBLE', reason: 'Chưa có thẻ' },
        },
      },
      decision_history: [
        {
          decision_id: 'DEC-SALES-1',
          decided_at: '2026-12-30 11:00:00',
          decision_kind: 'RECOMMENDED',
          snapshot_version: 'v2',
          replayable: true,
          offer_code: 'VAB_TD_RENEWAL_VIP',
          offer_name: 'Gói Tái tục Tiết kiệm Ưu đãi Priority',
          action_code: 'PROACTIVE_RETENTION_CALL',
          release_id: 'DEMO',
          signal_codes: ['DEPOSIT_MATURITY_DUE'],
          events: [],
        },
      ],
    }

    const replayPayload = {
      decision_id: 'DEC-SALES-1',
      snapshot_version: 'v2',
      replayable: true,
      limitations: [],
      input_facts: { segment: 'Priority', credit_rating: 'A' },
      contact_policy_status: 'ALLOWED',
      evaluated_candidates: [
        { product_code: 'VAB_TD_RENEWAL_VIP', status: 'SELECTED', eligibility_status: 'ELIGIBLE', reason_codes: ['DEPOSIT_MATURITY_DUE'] },
        { product_code: 'VAB_VISA_PLATINUM', status: 'ELIGIBLE_ALTERNATIVE', eligibility_status: 'ELIGIBLE', reason_codes: ['CARD_CROSS_SELL_PLATINUM'] },
      ],
    }

    let currentDetail = noActionDetail
    await page.route('**/api/**', (route) => {
      const url = new URL(route.request().url())
      const p = url.pathname.slice(5)
      let body = {}
      if (p === 'auth/me') body = { user }
      else if (p === 'system/status') body = { mode: 'POSTGRESQL', message: 'Fixture' }
      else if (p === 'customers') body = { user, total: 2, customers: [noActionDetail.profile, salesDetail.profile], summary_kpis: [], filter_options: {} }
      else if (p === 'alerts') body = { alerts: [], unread_count: 0, total: 0 }
      else if (p.endsWith('/replay')) body = replayPayload
      else if (p.startsWith('customers/')) body = currentDetail
      return route.fulfill({
        json: body,
        headers: { 'Access-Control-Allow-Credentials': 'true', 'Access-Control-Allow-Origin': origin },
      })
    })

    // 1. Verify NO_ACTION hides sales CTA buttons and score ring
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.goto(`${origin}/c360`)
    await page.getByText('Khách Không Nhu Cầu').first().waitFor({ timeout: 5000 })
    await page.getByRole('button', { name: /Phân tích AI/i }).click()
    await page.getByText('Không chào bán').waitFor({ timeout: 5000 })
    assert.equal(await page.getByRole('button', { name: 'Tạo Lead ngay' }).count(), 0)
    assert.equal(await page.getByText('ĐIỂM ƯU TIÊN').count(), 0)
    assert.equal(await page.getByText('Thiếu dữ liệu').count() >= 1, true)

    // 2. Verify valid NBO shows Offer Catalog ID, 3-state eligibility, 4-way feedback modal, and Decision Replay
    currentDetail = salesDetail
    await page.goto(`${origin}/c360`)
    await page.getByText('Khách Đủ Điều Kiện').first().waitFor({ timeout: 5000 })
    await page.getByRole('button', { name: /Phân tích AI/i }).click()
    await page.getByText('OFF_TD_RENEWAL_VIP_2026').waitFor({ timeout: 5000 })
    assert.equal(await page.getByRole('button', { name: 'Tạo Lead ngay' }).count(), 1)

    // Expand Decision History & click Replay
    await page.getByText(/Lịch sử quyết định/).click()
    await page.getByRole('button', { name: 'Tái hiện quyết định' }).click()
    await page.getByText(/Phương án đã đánh giá \(2\)/).waitFor({ timeout: 3000 })

    // Open 4-way Feedback Modal and confirm all 4 scopes render
    await page.getByRole('button', { name: 'Từ chối', exact: true }).click()
    await page.getByText('RM bỏ qua đề xuất này').waitFor({ timeout: 3000 })
    await page.getByText('Khách từ chối sản phẩm này').waitFor({ timeout: 3000 })
    await page.getByText('Khách ngừng tiếp thị qua 1 kênh').waitFor({ timeout: 3000 })
    await page.getByText('Khách yêu cầu ngừng mọi tiếp thị').waitFor({ timeout: 3000 })

    assert.deepEqual(errors, [])
    console.log('c360-decision-ui passed')
  } finally {
    await browser.close()
  }
}

run().catch((err) => {
  console.error(err)
  process.exitCode = 1
})
