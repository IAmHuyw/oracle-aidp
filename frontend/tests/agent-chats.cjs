// Conversations must keep running while the user chats elsewhere. API answers are mocked and released by hand.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const origin = process.env.VAB_UI || 'http://127.0.0.1:5173'

async function run() {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
    page.setDefaultTimeout(6000)
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    const user = {
      username: 'fixture', display_name: 'QA', role_name: 'HO_ADMIN', branch_id: 'ALL',
      permissions: { tabs: ['dashboard', 'agent', 'tools'], capabilities: [] },
    }
    const agent = { id: 'general_rm', name: 'Trợ lý', short_name: 'Trợ lý', tools: ['policy_rag_search'] }
    const fixtures = { 'auth/me': { user }, 'agent/catalog': { agents: [agent], prompt_groups: [] }, tools: [] }
    const waiting = {}
    const asked = []
    await page.route('**/api/**', async (route) => {
      const path = new URL(route.request().url()).pathname.slice(5)
      const headers = { 'Access-Control-Allow-Credentials': 'true', 'Access-Control-Allow-Origin': origin }
      if (path !== 'agent/chat') return route.fulfill({ json: fixtures[path] || {}, headers })
      const body = route.request().postDataJSON()
      asked.push(body)
      const status = await new Promise((resolve) => (waiting[body.question] = resolve))
      const json = status === 200
        ? { answer: 'Trả lời cho ' + body.question, session_id: body.session_id, active_cif: body.question === 'Câu A' ? '200001' : null }
        : { detail: 'Lỗi thử nghiệm' }
      return route.fulfill({ status, json, headers }).catch(() => {})
    })

    const box = page.getByRole('textbox', { name: 'Tin nhắn' })
    const row = (title) => page.locator('.vab-gpt-hist-item').filter({ hasText: title })
    const answer = (q) => page.locator('.vab-gpt-ai-row').filter({ hasText: 'Trả lời cho ' + q })
    const newChat = () => page.locator('.vab-gpt-newchat-btn').click()
    const send = async (q) => {
      await box.fill(q)
      await box.press('Enter')
      await row(q).getByText('Đang trả lời').waitFor()
    }
    const release = async (q, status = 200) => {
      while (!waiting[q]) await page.waitForTimeout(20)
      waiting[q](status)
      delete waiting[q]
    }

    await page.goto(origin + '/agent')
    await send('Câu A')
    assert.equal(await box.isDisabled(), true, 'the waiting chat takes no second question')
    await newChat()
    assert.equal(await box.isDisabled(), false, 'a new chat is usable at once')
    await send('Câu B')
    assert.notEqual(asked[0].session_id, asked[1].session_id)
    assert.deepEqual(asked[1].history, [], 'history does not leak between chats')

    // A finishes while B is open
    await release('Câu A')
    await row('Câu A').locator('.is-unread').waitFor()
    assert.equal(await answer('Câu A').count(), 0, 'the answer to A is not shown in B')
    assert.equal(await box.isDisabled(), true, 'B is still waiting')
    await row('Câu A').locator('.vab-gpt-hist-main').click()
    await answer('Câu A').waitFor()
    await page.getByText('CIF 200001').first().waitFor()
    await newChat()
    assert.equal(await row('Câu A').locator('.is-unread').count(), 0, 'opening a chat marks it read')

    // B finishes while the assistant tab is closed
    await page.evaluate(() => { history.pushState({}, '', '/tools'); dispatchEvent(new PopStateEvent('popstate')) })
    await box.waitFor({ state: 'detached' })
    await release('Câu B')
    await page.waitForTimeout(200)
    await page.evaluate(() => { history.pushState({}, '', '/agent'); dispatchEvent(new PopStateEvent('popstate')) })
    await row('Câu B').locator('.is-unread').waitFor()
    await row('Câu B').locator('.vab-gpt-hist-main').click()
    await answer('Câu B').waitFor()

    // Errors land in their own chat too
    await newChat()
    await send('Câu C')
    await newChat()
    await release('Câu C', 500)
    await row('Câu C').locator('.is-unread').click()
    await row('Câu C').locator('.vab-gpt-hist-main').click()
    await page.getByText('Lỗi thử nghiệm').waitFor()

    // A reload drops the request: the chat must offer to ask again instead of waiting forever
    await newChat()
    await send('Câu D')
    if (process.env.VAB_CAPTURE) await page.screenshot({ path: process.env.VAB_CAPTURE + '/agent-chats.png' })
    await page.reload()
    delete waiting['Câu D']
    await row('Câu D').locator('.vab-gpt-hist-main').click()
    await page.getByRole('button', { name: 'Gửi lại' }).click()
    await release('Câu D')
    await answer('Câu D').waitFor()
    assert.equal(await page.locator('.vab-gpt-user-bubble').filter({ hasText: 'Câu D' }).count(), 1, 'asking again does not repeat the question')
    assert.deepEqual(errors, [])
    console.log('agent chats passed')
  } finally {
    await browser.close()
  }
}
run().catch((err) => {
  console.error(err)
  process.exitCode = 1
})
