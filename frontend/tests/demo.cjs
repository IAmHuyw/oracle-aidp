const user = {
  username: 'minhanh_demo',
  display_name: 'Nguyễn Minh Anh',
  role_name: 'HO_ADMIN',
  branch_id: 'ALL',
  permissions: {
    tabs: [
      'dashboard',
      'list',
      'c360',
      'smart-note',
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
    model_name: 'gemini-3.5-flash',
    kb_scope: 'ALL',
    kb_scope_label: 'Kho tri thức',
    tools: ['policy_rag_search', 'customer_profile_search'],
  }),
)
const fixtures = {
  ...require('./business-demo.cjs')(),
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
  'kb/ingestion/sources': [{ source: 'File Server', connected: true }],
  'kb/ingestion/jobs': [],
  'kb/ingestion/runs': [],
  'kb/ingestion/pipeline': { source: 'File Server', enabled: true, mode: 'FIXED', minutes: 60 },
  'kb/groups': [{ group_name: 'Khối bán lẻ', members: ['minhanh_demo'] }],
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
  'gateway/playground': ['1 · HTTP 503', '2 · HTTP 503', '3 · HTTP 200'],
  'agent/agents': { agents, meta: {} },
  'menu-permissions': [
    { role: user.role_name, default_tab: 'dashboard', tabs: user.permissions.tabs, hidden: [] },
  ],
  reconciliation: [],
}
const now = (i) => new Date(Date.now() - i * 60000).toISOString()
const domains = ['Ngân hàng bán lẻ', 'Khách hàng doanh nghiệp', 'Vận hành và công nghệ'].map((name, i) => ({
  id: i + 1,
  name,
  status: 'ACTIVE',
  code: ['NHBL', 'NHDN', 'VH'][i],
}))
fixtures['kb/taxonomy'] = { business_domains: domains }
const titles = [
  'Hướng dẫn lưu hồ sơ điện tử',
  'Bảng đối soát cuối ngày',
  'Kinh nghiệm hướng dẫn chuyển đổi thiết bị Smart OTP',
  'Báo cáo lý do khách hàng gọi lại tổng đài',
  'Hướng dẫn đăng ký và sử dụng Smart OTP',
  'Hướng dẫn giao dịch đặc thù tại CN TP.HCM 01',
  'Tiếp nhận phản ánh khách hàng tại quầy',
  'Checklist hội nhập dành cho RM mới',
  'Xử lý khiếu nại và nguyên tắc tạm dừng bán 48 giờ',
  'Quy chế tiền gửi tiết kiệm cá nhân',
  'Phê duyệt trước thẻ tín dụng cá nhân',
  'Hướng dẫn phát hành thẻ',
  'Bảo lãnh khách hàng doanh nghiệp',
  'Hồ sơ cấp tín dụng doanh nghiệp',
  'Thanh toán quốc tế',
  'An toàn bảo mật hệ thống thông tin',
  'Hướng dẫn phân loại chứng từ',
  'Bàn giao cuối ca',
  'Tra soát giao dịch',
  'Phân quyền tài khoản',
  'Biên bản kiểm kê',
  'Quản lý sự cố',
  'Đối soát cuối ngày tại chi nhánh',
  'Hướng dẫn tổ chức buổi đào tạo hội nhập',
  'Báo cáo giao dịch liên ngân hàng',
  'Quy trình tiếp nhận hồ sơ vay',
  'Biểu mẫu ký nhận',
  'Đề xuất thay đổi lịch trực',
  'Hướng dẫn sử dụng biểu mẫu điện tử',
]
const docs = titles.map((title, i) => {
  const doc_id = i + 1,
    version_no = i === 22 ? 3 : 1,
    domain = domains[i < 2 || i === 7 || i >= 15 ? 2 : i < 12 ? 0 : 1]
  const file_format = ['TXT', 'TXT', 'MD', 'XLSX'][i] || 'PDF'
  const doc = {
    title,
    doc_id,
    doc_code: domain.code + '-' + String(doc_id).padStart(3, '0'),
    current_version_id: doc_id * 10 + version_no,
    version_no,
    file_format,
    file_name: title + '.' + file_format.toLowerCase(),
    status: i < 22 ? 'ACTIVE' : i < 27 ? 'IN_REVIEW' : 'DRAFT',
    assigned_reviewer: i === 22 || i === 23 ? user.username : null,
    return_reason: i === 28 ? 'Bổ sung người ký' : null,
    domains: [domain],
    units: [{ code: 'TOAN_HANG', name: 'Toàn hàng' }],
    updated_at: now(i * 18),
    created_by: i < 14 || i >= 27 ? user.username : 'Trần Tuấn Hải',
    security_code: 'INTERNAL',
    security_name: 'Nội bộ',
    effective_from: '2026-12-17',
    effective_to: '2027-06-15',
  }
  fixtures['kb/documents/' + doc_id + '/versions'] = {
    versions: [version_no, ...(version_no > 1 ? [2] : [])].map((v) => ({
      ...doc,
      version_no: v,
      version_id: doc_id * 10 + v,
      chunk_count: 4,
      created_at: now(60 * v),
    })),
  }
  return doc
})
fixtures['kb/documents'] = { documents: docs }
const members = [
  'Nguyễn Minh Anh',
  'Trần Tuấn Hải',
  'Trần Ngọc Anh',
  'Vũ Thị Hà',
  'Lê Mai Hương',
  'Nguyễn Văn Trung',
].map((display_name, i) => ({
  ...user,
  display_name,
  username: i ? 'nv0' + i : user.username,
  role_name: i ? 'RM' : 'HO_ADMIN',
  branch_id: ['Hội sở', 'CN Hà Nội 01', 'CN Hà Nội 01', 'CN Hà Nội 01', 'Hội sở', 'CN Đà Nẵng 01'][i],
  is_active: true,
}))
fixtures['admin/users'].users = members
fixtures['kb/groups'] = [
  'Quản trị Hội sở',
  'Quản lý Chi nhánh',
  'Nhóm RM (QHKH)',
  'Tư vấn & Bán hàng Bán lẻ',
  'Phân tích dữ liệu',
  'Nhân sự mới',
].map((group_name, i) => ({ group_name, members: [members[i].username] }))
fixtures['kb/grants'] = fixtures['kb/groups'].slice(0, 5).flatMap(({ group_name }, i) =>
  [1, 3, 13].slice(0, i === 3 ? 2 : 3).flatMap((doc_id) =>
    ['VIEW', 'RETRIEVE', 'DOWNLOAD'].slice(0, i < 2 ? 3 : 2).map((action) => ({
      subject_type: 'GROUP',
      subject_value: group_name,
      doc_id,
      action,
      effect: 'ALLOW',
    })),
  ),
)
fixtures['kb/audit'] = {
  logs: ['DOCUMENT_UPLOADED', 'DOCUMENT_APPROVED', 'SEARCH', 'DOWNLOAD', 'CHAT'].map((action_type, i) => ({
    id: i,
    created_at: now(21 * i),
    username: members[i].display_name,
    doc_id: i ? i : 23,
    action_type,
    detail_json: { status: ['Chờ duyệt', 'Đã xuất bản', 'Đã xem', 'Đã tải', 'Đã trích dẫn'][i] },
  })),
}
fixtures['kb/ingestion/jobs'] = docs.slice(0, 4).map((d, i) => ({
  id: i,
  run_id: 42,
  doc_id: d.doc_id,
  filename: d.file_name,
  status: 'DONE',
  updated_at: now(15 + i),
}))
fixtures['kb/ingestion/runs'] = [{ id: 42, actor: 'File Server', created_at: now(20), pending: 4, files: 4 }]
const providers = [
  ['gem', 'Google Gemini', 'Cloud', 'gemini-3.5-flash', 'gemini-3.5-flash-lite'],
  ['router', 'OpenRouter / OpenAI Compatible', 'Cloud', 'google/gemma-4-26b-a4b-it:free', 'openrouter/free'],
  ['oci', 'Oracle OCI GenAI / OpenAI Compatible', 'Private Cloud', 'gpt-4o-mini'],
  ['local', 'LLM Nội bộ VietABank', 'On-Premise', 'qwen2.5-32b-instruct-onprem'],
].map(([id, name, hosting, ...codes], i) => ({
  id,
  name,
  hosting,
  enabled: i < 2,
  connected: i < 2,
  supported_driver: true,
  key_configured: i < 2,
  models: codes.map((code) => ({ code, display: code, enabled: true })),
}))
const apps = [
  ['agent', 'AI Assistant', 'WORKSPACE', 'AI Workspace'],
  ['chat', 'Copilot', 'C360', 'Customer 360'],
  ['smart-note', 'Smart Note', 'C360', 'Customer 360'],
  ['knowledge', 'Hỏi AI trong kho', 'KBM', 'Knowledge Hub'],
].map(([id, name, code, label]) => ({
  id,
  name,
  enabled: true,
  subsystem: { code, label },
  routeChain: providers
    .slice(0, 2)
    .flatMap((p) =>
      p.models.map((m) => ({ providerId: p.id, modelCode: m.code, modelDisplay: m.code, enabled: true })),
    ),
  prompts: [],
}))
fixtures['gateway/config'] = {
  providers,
  apps,
  input: '',
  output: '',
  mask: [true, true, true, true, true],
  token_budget: 5000000,
  rpm: 60,
  timeout: 35,
  retry: 2,
  limits: {},
}
fixtures['gateway/providers'] = apps[0].routeChain.map((r) => r.modelCode)
fixtures['gateway/policies'] = { enabled: true, fallback: '', price_per_million: 1 }
fixtures['gateway/logs'] = Array.from({ length: 42 }, (_, i) => ({
  request_id: 'REQ-' + (2042 - i),
  feature: apps[i % 4].id,
  model: apps[0].routeChain[i % 3].modelCode,
  status: i % 11 === 2 ? 403 : 200,
  created_at: now(i * 2),
  tokens: i % 11 === 2 ? 0 : 360 + i,
  latency_ms: i % 11 === 2 ? 0 : 210 + ((i * 79) % 450),
  attempt: 1,
}))
const tokens = fixtures['gateway/logs'].reduce((n, x) => n + x.tokens, 0)
fixtures['gateway/metrics'] = {
  requests: 42,
  attempts: 42,
  successes: 38,
  blocked: 4,
  tokens,
  estimated_cost: tokens / 1e6,
}
const changes = [
  [
    'Phân loại chênh lệch',
    'Lập danh sách chênh lệch trong ngày.',
    'Lập danh sách và phân loại theo mức ưu tiên.',
  ],
  ['Hạn đối chiếu', 'Đối chiếu lại trong ngày làm việc.', 'Đối chiếu lại trước 17h30.'],
  [
    'Báo cáo trưởng ca',
    'Lưu tại quầy.',
    'Gửi danh sách chênh lệch chưa xử lý cho trưởng ca trước khi bàn giao.',
  ],
  ['Lưu trữ hồ sơ', 'Lưu biên bản tại tủ hồ sơ chi nhánh.', 'Lưu biên bản ký số trên kho điện tử chi nhánh.'],
]
async function start() {
  const { createServer } = await import('vite')
  const server = await createServer({
    define: {
      'import.meta.env.VITE_API_BASE_URL': JSON.stringify('/api'),
      'import.meta.env.VITE_C360_DEMO': 'true',
    },
    server: { port: 15176, strictPort: true, host: '127.0.0.1' },
    plugins: [
      {
        name: 'demo',
        configureServer(s) {
          s.middlewares.use('/api', async (req, res) => {
            try {
              res.setHeader('Content-Type', 'application/json')
              const send = (data) => res.end(JSON.stringify(data))
              const url = new URL(req.url, 'http://localhost'),
                path = url.pathname.slice(1),
                q = url.searchParams
              const doc = docs.find((d) => path.split('/')[2] === String(d.doc_id))
              if (path === 'kb/effective-access') {
                const group = fixtures['kb/groups'].find((g) => g.members.includes(q.get('target')))
                return send(
                  ['VIEW', 'RETRIEVE', 'DOWNLOAD'].map((action) => {
                    const rules = fixtures['kb/grants']
                      .filter(
                        (g) =>
                          (g.subject_type === 'USER' && g.subject_value === q.get('target')) ||
                          (g.subject_type === 'GROUP' && g.subject_value === group?.group_name),
                      )
                      .filter(
                        (g) =>
                          Number(g.doc_id) === Number(q.get('doc_id')) && [action, 'ALL'].includes(g.action),
                      )
                    const allowed =
                      !rules.some((g) => g.effect === 'DENY') && rules.some((g) => g.effect === 'ALLOW')
                    return {
                      action,
                      allowed,
                      scope: ['Toàn hàng'],
                      reason: allowed ? 'Quy tắc demo' : 'Chưa cấp',
                    }
                  }),
                )
              }
              if (path.endsWith('/chunks') && doc)
                return send({
                  chunks:
                    doc.doc_id === 23
                      ? changes.map(([section_title, a, b]) => ({
                          section_title,
                          content: q.get('version_id') === '232' ? a : b,
                        }))
                      : [{ content: doc.title + ' · Tài liệu mô phỏng.' }],
                })
              if (req.method === 'POST' && path === 'kb/documents') {
                const form = await new Response(req, {
                  headers: { 'content-type': req.headers['content-type'] },
                }).formData()
                const file = form.get('file'),
                  doc_id = docs.length + 1
                const added = {
                  doc_id,
                  title: form.get('title'),
                  doc_code: 'DEMO-' + doc_id,
                  version_no: 1,
                  current_version_id: doc_id * 10 + 1,
                  status: 'IN_REVIEW',
                  assigned_reviewer: null,
                  created_by: user.username,
                  updated_at: now(0),
                  file_name: file.name,
                  security_code: form.get('security_code'),
                  domains: domains.filter((d) => d.code === form.get('domain_codes')),
                  units: [{ code: form.get('owner_unit_code') }],
                  effective_from: form.get('effective_from'),
                }
                docs.unshift(added)
                fixtures[path + '/' + doc_id + '/versions'] = {
                  versions: [{ ...added, version_id: added.current_version_id }],
                }
                return send({ document: added })
              }
              if (req.method === 'PUT' && ['kb/groups', 'kb/grants'].includes(path)) {
                const item = JSON.parse(await read(req))
                const keys =
                  path === 'kb/groups'
                    ? ['group_name']
                    : ['subject_type', 'subject_value', 'doc_id', 'action']
                const existing = fixtures[path].find((row) => keys.every((k) => row[k] === item[k]))
                if (existing) Object.assign(existing, item)
                else fixtures[path].push(item)
                return send({ ok: true })
              }
              if (req.method === 'GET') return send(fixtures[path] || {})
              if (path === 'kb/ingestion/runs') {
                fixtures[path].unshift({
                  id: 43 + fixtures[path].length,
                  actor: user.username,
                  created_at: now(0),
                  pending: 0,
                  files: 0,
                })
                return send({ ok: true, message: 'Đã đồng bộ mẫu' })
              }
              if (path === 'gateway/playground')
                return send(
                  {
                    normal: ['1 · HTTP 200'],
                    first: ['1 · HTTP 503', '2 · HTTP 200'],
                    route: fixtures[path],
                    timeout: ['1 · Timeout'],
                    all: ['1 · HTTP 503', '2 · HTTP 503'],
                  }[JSON.parse(await read(req)).scenario] || [],
                )
              if (
                req.method === 'PUT' &&
                ['gateway/config', 'gateway/policies', 'kb/ingestion/pipeline'].includes(path)
              ) {
                Object.assign(fixtures[path], JSON.parse(await read(req)))
                return send({ ok: true })
              }
              if (doc && path.startsWith('kb/documents/')) {
                if (path.endsWith('/approve')) doc.status = 'ACTIVE'
                else if (req.method === 'PATCH') {
                  const patch = JSON.parse(await read(req))
                  if (patch.claim_review) doc.assigned_reviewer = user.username
                  else Object.assign(doc, patch)
                }
                return send({ document: doc, ok: true })
              }
              res.statusCode = 400
              send({ detail: 'Thao tác này cần máy chủ thật.' })
            } catch {
              res.statusCode = 400
              res.end(JSON.stringify({ detail: 'Dữ liệu demo không hợp lệ' }))
            }
          })
        },
      },
    ],
  })
  await server.listen()
  server.printUrls()
}
async function read(req) {
  let text = ''
  for await (const chunk of req) text += chunk
  return text
}
start()
