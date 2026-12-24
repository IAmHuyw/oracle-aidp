import React, { useMemo, useRef, useState } from 'react'
import { Bot, Cable, Play, Plus, RefreshCw, Pause, Pencil, Trash2 } from 'lucide-react'
import { Modal } from '../components/OverlayPrimitives'
import { useResource } from '../components/Operations'
import { req } from '../lib/api'
import { ConfirmModal, ROLE_LABELS } from '../lib/theme'
import '../components/agent-workspace.css'

const kinds = ['API', 'Function', 'MCP']
const targets = {
  API: 'Endpoint',
  Function: 'Tên hàm',
  MCP: 'Máy chủ / công cụ MCP',
}
const ALL_ROLE_KEYS = Object.keys(ROLE_LABELS)

const DEFAULT_SPECS = {
  customer_profile_search: {
    kind: 'API',
    method: 'GET',
    target: '/v1/customers/{cif}',
    auth: 'OAuth 2.0',
    seconds: 5,
    input: 'cif',
    output: 'profile',
  },
  holdings_and_cards_lookup: {
    kind: 'API',
    method: 'GET',
    target: '/v1/customers/{cif}/holdings',
    auth: 'OAuth 2.0',
    seconds: 5,
    input: 'cif',
    output: 'holdings, cards',
  },
  interaction_history_lookup: {
    kind: 'API',
    method: 'GET',
    target: '/v1/customers/{cif}/interactions',
    auth: 'OAuth 2.0',
    seconds: 5,
    input: 'cif',
    output: 'interactions',
  },
  nbo_nba_recommend: {
    kind: 'Function',
    method: 'GET',
    target: 'nbo_nba_recommend',
    auth: 'Nội bộ',
    seconds: 5,
    input: 'cif',
    output: 'offer, action',
  },
  policy_rag_search: {
    kind: 'MCP',
    method: 'GET',
    target: 'knowledge/search',
    auth: 'OAuth 2.0',
    seconds: 8,
    input: 'query',
    output: 'documents, citations',
  },
  kb_list_documents: {
    kind: 'MCP',
    method: 'GET',
    target: 'knowledge/list',
    auth: 'OAuth 2.0',
    seconds: 5,
    input: 'domain',
    output: 'documents',
  },
  portfolio_analytics_query: {
    kind: 'Function',
    method: 'GET',
    target: 'portfolio_analytics_query',
    auth: 'Nội bộ',
    seconds: 8,
    input: 'period',
    output: 'rows',
  },
  lead_create_propose: {
    kind: 'Function',
    method: 'POST',
    target: 'lead_create_propose',
    auth: 'Nội bộ',
    seconds: 5,
    input: 'cif, product',
    output: 'proposal',
  },
}

const norm = (s) =>
  String(s || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')

const parseFields = (s) =>
  String(s || '')
    .split(',')
    .map((x) => x.trim())
    .filter(Boolean)

function ToolTest({ tool, onClose }) {
  const schema = tool.declaration?.parameters
  const seed = useMemo(() => {
    if (tool.isSystem && schema?.properties) {
      const reqKeys = schema.required?.length ? schema.required : Object.keys(schema.properties).slice(0, 2)
      return Object.fromEntries(
        reqKeys.map((k) => [
          k,
          schema.properties[k]?.enum?.[0] ??
            (k === 'cif' ? '200001' : schema.properties[k]?.type === 'INTEGER' ? 1 : 'Mẫu'),
        ]),
      )
    }
    return Object.fromEntries(parseFields(tool.input).map((k) => [k, k === 'cif' ? '200001' : 'Mẫu']))
  }, [tool, schema])

  const [inputVal, setInputVal] = useState(() => JSON.stringify(seed, null, 2))
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)

  const runTest = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const data = JSON.parse(inputVal)
      if (!data || Array.isArray(data) || typeof data !== 'object') {
        throw Error('Cần nhập một đối tượng JSON hợp lệ.')
      }
      if (tool.isSystem) {
        const res = await req('/tools/' + tool.code + '/test', {
          method: 'POST',
          body: JSON.stringify(data),
        })
        const resolvedTarget = tool.target.replace(/\{(\w+)\}/g, (_, k) => encodeURIComponent(data[k] ?? ''))
        const sampleOut = Object.fromEntries(parseFields(tool.output).map((k) => [k, 'Dữ liệu mẫu']))
        setResult({
          ok: true,
          text:
            res.message +
            '\n' +
            (tool.kind === 'API' ? `${tool.method} ` : '') +
            resolvedTarget +
            '\n\nĐầu ra minh họa\n' +
            JSON.stringify(sampleOut, null, 2),
        })
      } else {
        const missing = parseFields(tool.input).filter(
          (k) => !Object.hasOwn(data, k) || !String(data[k] ?? '').trim(),
        )
        if (missing.length) {
          throw Error('Thiếu trường đầu vào bắt buộc: ' + missing.join(', '))
        }
        const resolvedTarget = tool.target.replace(/\{(\w+)\}/g, (_, k) => encodeURIComponent(data[k]))
        const sampleOut = Object.fromEntries(parseFields(tool.output).map((k) => [k, 'Dữ liệu mẫu']))
        setResult({
          ok: true,
          text:
            'Đủ tham số đầu vào (công cụ tùy chỉnh chưa có bộ thực thi máy chủ)\n' +
            (tool.kind === 'API' ? `${tool.method} ` : '') +
            resolvedTarget +
            '\n\nĐầu ra minh họa\n' +
            JSON.stringify(sampleOut, null, 2),
        })
      }
    } catch (err) {
      setResult({ ok: false, text: err.message || 'JSON không hợp lệ.' })
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title="Kiểm thử công cụ"
      subtitle={`${tool.label} · ${tool.code}`}
      maxWidthClass="max-w-xl"
    >
      <form className="tr-app tr-form" onSubmit={runTest}>
        <p>
          {tool.isSystem
            ? 'Chỉ kiểm tra dữ liệu đầu vào, không ghi giao dịch thật.'
            : 'Công cụ tùy chỉnh chưa được kết nối để chạy thật. Màn này chỉ kiểm tra trường đầu vào.'}
        </p>
        <label>
          Tham số đầu vào (JSON)
          <textarea
            aria-label="Dữ liệu JSON"
            rows={6}
            required
            value={inputVal}
            onChange={(e) => {
              setInputVal(e.target.value)
              setResult(null)
            }}
          />
        </label>
        {result && (
          <pre
            className="tr-target"
            role={result.ok ? 'status' : 'alert'}
            style={{
              borderLeft: `3px solid ${result.ok ? '#19945e' : '#ec2227'}`,
            }}
          >
            {result.text}
          </pre>
        )}
        <div className="tr-actions">
          <button
            type="button"
            onClick={() => {
              setInputVal(JSON.stringify(seed, null, 2))
              setResult(null)
            }}
          >
            Dữ liệu mẫu
          </button>
          <button type="button" onClick={onClose}>
            Đóng
          </button>
          <button type="submit" className="tr-primary" disabled={loading}>
            {loading ? 'Đang chạy…' : 'Chạy thử'}
          </button>
        </div>
      </form>
    </Modal>
  )
}

export default function ToolRegistryPage({ showToast }) {
  const r = useResource('/tools')
  const cfg = useResource('/tools/config')
  const details = useRef(null)
  const [q, search] = useState('')
  const [kind, filter] = useState('Tất cả')
  const [status, limit] = useState('')
  const [code, select] = useState('')
  const [tab, view] = useState(0)
  const [draft, setDraft] = useState(null)
  const [testing, setTesting] = useState(false)
  const [pending, pause] = useState(null)
  const [confirmDelete, setConfirmDelete] = useState(null)

  const ext = useMemo(
    () => ({
      overrides: cfg.data?.overrides || {},
      custom: Array.isArray(cfg.data?.custom) ? cfg.data.custom : [],
    }),
    [cfg.data],
  )

  const rows = useMemo(() => {
    const apiRows = (r.data || []).map((x) => {
      const def = DEFAULT_SPECS[x.code] || {
        kind: x.kind || 'Function',
        method: 'GET',
        target: x.code,
        auth: 'Nội bộ',
        seconds: 5,
        input: Object.keys(x.declaration?.parameters?.properties || {}).join(', ') || 'query',
        output: 'result',
      }
      const ov = ext.overrides[x.code] || {}
      const defaultRoles =
        x.code === 'lead_create_propose'
          ? ALL_ROLE_KEYS.filter((k) => k !== 'DATA_ANALYST')
          : [...ALL_ROLE_KEYS]
      return {
        ...x,
        isSystem: true,
        label: ov.label || x.label,
        kind: x.kind || ov.kind || def.kind,
        method: ov.method || def.method,
        target: ov.target || def.target,
        auth: ov.auth || def.auth,
        seconds: ov.seconds ?? def.seconds,
        input: ov.input || def.input,
        output: ov.output || def.output,
        roles: ov.roles || defaultRoles,
        version: ov.version || 1,
      }
    })
    const customRows = ext.custom.map((c) => ({
      code: c.code,
      label: c.label,
      kind: c.kind,
      method: c.method || 'GET',
      target: c.target,
      auth: c.auth || 'OAuth 2.0',
      seconds: c.seconds || 5,
      input: c.input,
      output: c.output,
      roles: c.roles || ['HO_ADMIN'],
      enabled: c.enabled ?? true,
      version: c.version || 1,
      agents: [],
      isSystem: false,
      declaration: {
        description: c.description || 'Công cụ tùy chỉnh.',
        parameters: {
          type: 'OBJECT',
          required: parseFields(c.input),
          properties: Object.fromEntries(
            parseFields(c.input).map((k) => [k, { type: 'STRING', description: `Tham số ${k}` }]),
          ),
        },
      },
    }))
    return [...customRows, ...apiRows]
  }, [r.data, ext])

  const matches = rows.filter(
    (x) =>
      (!status || String(x.enabled) === status) &&
      norm([x.code, x.label, x.target, ...(x.agents || [])].join(' ')).includes(norm(q.trim())),
  )
  const list = matches.filter((x) => kind === 'Tất cả' || kind === x.kind)
  const item = list.find((x) => x.code === code) || list[0]
  const schema = item?.declaration?.parameters

  function reset() {
    search('')
    filter('Tất cả')
    limit('')
  }

  function openNew() {
    setDraft({
      isNew: true,
      isSystem: false,
      code: '',
      label: '',
      kind: 'API',
      method: 'GET',
      target: '',
      auth: 'OAuth 2.0',
      seconds: 5,
      input: '',
      output: '',
      roles: ['HO_ADMIN'],
      enabled: true,
      version: 0,
      error: '',
    })
  }

  function openEdit(row) {
    setDraft({
      isNew: false,
      isSystem: row.isSystem,
      code: row.code,
      label: row.label,
      kind: row.kind,
      method: row.method || 'GET',
      target: row.target,
      auth: row.auth,
      seconds: row.seconds,
      input: row.input,
      output: row.output,
      roles: [...row.roles],
      enabled: row.enabled,
      version: row.version || 1,
      error: '',
    })
  }

  const patchDraft = (data) => setDraft((prev) => ({ ...prev, ...data, error: '' }))

  async function saveDraft(e) {
    e.preventDefault()
    const d = {
      ...draft,
      code: draft.code.trim(),
      label: draft.label.trim(),
      target: draft.target.trim(),
      seconds: Number(draft.seconds),
      version: (draft.version || 0) + 1,
    }
    const fail = (msg) => setDraft((prev) => ({ ...prev, error: msg }))
    if (!d.label || !d.code || !d.target || !d.roles.length) {
      return fail('Nhập đủ thông tin và chọn ít nhất một vai trò.')
    }
    if (d.isNew) {
      if (!/^[a-z][a-z0-9_]{1,63}$/.test(d.code)) {
        return fail('Mã công cụ gồm 2–64 ký tự, bắt đầu bằng chữ thường (a-z, 0-9, _).')
      }
      if (rows.some((x) => x.code === d.code)) {
        return fail('Mã công cụ đã tồn tại.')
      }
    }
    if (d.kind === 'API' && !/^(?:https:\/\/[^\s/]+|\/(?!\/))\S*$/i.test(d.target)) {
      return fail('Endpoint API cần bắt đầu bằng / hoặc https://')
    }
    for (const key of ['input', 'output']) {
      const names = parseFields(d[key])
      if (!names.length || names.some((n) => !/^\w+$/.test(n)) || new Set(names).size !== names.length) {
        return fail(
          'Tên trường đầu vào/đầu ra phải khác nhau, chỉ dùng chữ không dấu, số hoặc dấu gạch dưới.',
        )
      }
      d[key] = names.join(', ')
    }
    if ([...d.target.matchAll(/\{(\w+)\}/g)].some((m) => !parseFields(d.input).includes(m[1]))) {
      return fail('Thiếu tham số đầu vào tương ứng với đường dẫn endpoint.')
    }

    if (d.isSystem) {
      const okKind = await r.act('/tools', 'POST', { code: d.code, kind: d.kind })
      if (!okKind) return fail(r.error || 'Không lưu được loại công cụ.')
      const prevRow = rows.find((x) => x.code === d.code)
      if (prevRow && prevRow.enabled !== d.enabled) {
        await r.act('/tools/' + d.code + '/status', 'PATCH', {
          enabled: d.enabled,
        })
      }
      const nextExt = {
        ...ext,
        overrides: {
          ...ext.overrides,
          [d.code]: {
            label: d.label,
            kind: d.kind,
            method: d.method,
            target: d.target,
            auth: d.auth,
            seconds: d.seconds,
            input: d.input,
            output: d.output,
            roles: d.roles,
            version: d.version,
          },
        },
      }
      const okExt = await cfg.act('/tools/config', 'PUT', nextExt)
      if (!okExt) return fail(cfg.error || 'Không lưu được siêu dữ liệu công cụ.')
    } else {
      const itemData = {
        code: d.code,
        label: d.label,
        kind: d.kind,
        method: d.method,
        target: d.target,
        auth: d.auth,
        seconds: d.seconds,
        input: d.input,
        output: d.output,
        roles: d.roles,
        enabled: d.enabled,
        version: d.version,
      }
      const nextCustom = d.isNew
        ? [itemData, ...ext.custom]
        : ext.custom.map((c) => (c.code === d.code ? itemData : c))
      const okExt = await cfg.act('/tools/config', 'PUT', { ...ext, custom: nextCustom })
      if (!okExt) return fail(cfg.error || 'Không lưu được công cụ tùy chỉnh.')
    }

    reset()
    select(d.code)
    view(0)
    setDraft(null)
    showToast?.(`Đã lưu công cụ ${d.label} (v${d.version}.0)`)
  }

  // Dialogs sit outside .tr-app so its button and form rules do not restyle them
  return (
    <>
    <div className="tr-app fade-up">
      <div className="tr-head">
        <p role="status">
          {r.notice ||
            (rows.length
              ? rows.filter((x) => x.enabled).length + ' / ' + rows.length + ' công cụ đang hoạt động'
              : '')}
        </p>
        <div className="tr-actions">
          <button type="button" className="tr-primary" onClick={openNew}>
            <Plus size={16} /> Đăng ký công cụ
          </button>
        </div>
      </div>
      {(r.error || cfg.error) && (
        <p role="alert">
          {r.error || cfg.error}{' '}
          <button
            type="button"
            onClick={() => {
              r.reload()
              cfg.reload()
            }}
          >
            Thử lại
          </button>
        </p>
      )}
      <div className="tr-grid">
        <section className="tr-panel">
          <div className="tr-search">
            <input
              type="search"
              placeholder="Tìm tên hoặc mã công cụ…"
              aria-label="Tìm công cụ"
              value={q}
              onChange={(e) => search(e.target.value)}
            />
            <select aria-label="Trạng thái" value={status} onChange={(e) => limit(e.target.value)}>
              <option value="">Mọi trạng thái</option>
              <option value="true">Hoạt động</option>
              <option value="false">Tạm dừng</option>
            </select>
          </div>
          <div className="tr-tabs">
            {['Tất cả', ...kinds].map((t) => (
              <button key={t} type="button" aria-pressed={t === kind} onClick={() => filter(t)}>
                {t}
                <small>{t === 'Tất cả' ? matches.length : matches.filter((x) => x.kind === t).length}</small>
              </button>
            ))}
          </div>
          <div className="tr-row tr-label">
            <span>Công cụ</span>
            <span>Loại</span>
            <span>Trạng thái</span>
          </div>
          {list.map((x) => (
            <button
              type="button"
              className="tr-row"
              key={x.code}
              aria-pressed={item?.code === x.code}
              onClick={() => {
                select(x.code)
                view(0)
                if (details.current?.parentElement.clientWidth < 870)
                  details.current.scrollIntoView({ block: 'start' })
              }}
            >
              <span>
                <strong>{x.label}</strong>
                <code>
                  {x.code}
                  {!x.isSystem ? ' · Chưa có bộ thực thi BE' : ''}
                </code>
              </span>
              <span className={'tr-badge ' + x.kind}>{x.kind}</span>
              <span className={x.enabled ? 'tr-on' : 'tr-off'}>{x.enabled ? 'Hoạt động' : 'Tạm dừng'}</span>
            </button>
          ))}
          {!r.data && !r.error && <p role="status">Đang tải danh mục…</p>}
          {r.data && !list.length && (
            <div className="tr-empty">
              Không tìm thấy công cụ.{' '}
              <button type="button" onClick={reset}>
                Xóa bộ lọc
              </button>
            </div>
          )}
        </section>

        {item && (
          <aside className="tr-panel tr-detail" ref={details}>
            <div className="tr-head">
              <Cable />
              <div className="tr-name">
                <h2>{item.label}</h2>
                <code className="whitespace-nowrap truncate">
                  v{item.version}.0 · {item.code}
                </code>
              </div>
              <button type="button" onClick={() => openEdit(item)}>
                <Pencil size={15} /> Chỉnh sửa
              </button>
            </div>
            <div className="tr-tabs">
              {['Tổng quan', 'Tham số', 'Phân quyền'].map((s, i) => (
                <button key={s} type="button" aria-pressed={i === tab} onClick={() => view(i)}>
                  {s}
                </button>
              ))}
            </div>
            <div className="tr-info">
              {tab === 0 && (
                <>
                  <div className="tr-line">
                    <span>Trạng thái · {item.enabled ? 'Hoạt động' : 'Tạm dừng'}</span>{' '}
                    <button type="button" disabled={r.busy || cfg.busy} onClick={() => pause(item)}>
                      {item.enabled ? <Pause size={14} /> : <Play size={14} />}{' '}
                      {item.enabled ? 'Tạm dừng' : 'Kích hoạt'}
                    </button>
                  </div>
                  <p>{targets[item.kind] || 'Đích thực thi'}</p>
                  <div className="tr-target">
                    <b>{item.kind === 'API' ? item.method : item.kind}</b> {item.target}
                  </div>
                  <div className="tr-line">
                    <span>Chế độ thực thi</span>
                    <strong>{item.isSystem ? 'Core AI' : 'Chưa kết nối bộ thực thi'}</strong>
                  </div>
                  <div className="tr-line">
                    <span>Xác thực</span>
                    <strong>{item.auth}</strong>
                  </div>
                  <div className="tr-line">
                    <span>Thời gian chờ</span>
                    <strong>{item.seconds} giây</strong>
                  </div>
                  <p>Địa chỉ, xác thực và thời gian chờ chỉ để mô tả. Hệ thống không đọc các giá trị này khi chạy công cụ.</p>
                  {item.declaration?.description && <p>{item.declaration.description}</p>}
                  <h3>Agent sử dụng ({item.agents.length})</h3>
                  {item.agents.map((a, i) => (
                    <div key={i} className="tr-agent">
                      <Bot size={17} />
                      {a}
                    </div>
                  ))}
                  {!item.agents.length && <p>Chưa gán cho Agent nào.</p>}
                </>
              )}
              {tab === 1 && (
                <>
                  <h3>Đầu vào bắt buộc</h3>
                  <div className="tr-target">{item.input}</div>
                  <h3>Đầu ra</h3>
                  <div className="tr-target">{item.output}</div>
                  {schema?.properties && Object.keys(schema.properties).length > 0 && (
                    <details className="mt-4">
                      <summary className="cursor-pointer font-semibold">Chi tiết Schema JSON</summary>
                      <pre className="tr-target">{JSON.stringify(schema, null, 2)}</pre>
                    </details>
                  )}
                </>
              )}
              {tab === 2 && (
                <>
                  <h3>Vai trò được sử dụng</h3>
                  <div className="tr-roles mt-2 mb-3">
                    {ALL_ROLE_KEYS.map((roleKey) => (
                      <label key={roleKey} className="inline-flex items-center text-xs">
                        <input type="checkbox" disabled checked={item.roles.includes(roleKey)} />
                        {ROLE_LABELS[roleKey]}
                      </label>
                    ))}
                  </div>
                  <p>Quyền nghiệp vụ của từng tài khoản và phạm vi chi nhánh (RLS) vẫn áp dụng.</p>
                  {item.code === 'lead_create_propose' && (
                    <p>Tài khoản phải có quyền tạo Lead và cần xác nhận trước khi ghi nhận.</p>
                  )}
                </>
              )}
            </div>
            <div className="tr-actions">
              {!item.isSystem && (
                <button
                  type="button"
                  style={{ color: 'var(--vab-error-dark)' }}
                  onClick={() => setConfirmDelete(item)}
                >
                  <Trash2 size={14} /> Xóa
                </button>
              )}
              <button
                type="button"
                className="tr-primary"
                disabled={!item.enabled}
                onClick={() => setTesting(true)}
              >
                <Play size={15} /> Kiểm thử công cụ
              </button>
            </div>
          </aside>
        )}
      </div>

    </div>

      {testing && item && <ToolTest tool={item} onClose={() => setTesting(false)} />}

      {draft && (
        <Modal
          open
          title={draft.isNew ? 'Đăng ký công cụ' : 'Chỉnh sửa công cụ'}
          onClose={() => setDraft(null)}
          maxWidthClass="max-w-2xl"
        >
          <form className="tr-app tr-form" onSubmit={saveDraft}>
            <div className="tr-pair">
              <label>
                Tên công cụ
                <input
                  required
                  maxLength={80}
                  value={draft.label}
                  onChange={(e) => patchDraft({ label: e.target.value })}
                  placeholder="VD: Tra cứu hồ sơ khách hàng"
                />
              </label>
              <label>
                Mã công cụ
                <input
                  required
                  readOnly={!draft.isNew}
                  pattern="[a-z][a-z0-9_]{1,63}"
                  placeholder="customer_lookup"
                  title="2–64 ký tự, bắt đầu bằng chữ thường, chỉ dùng a-z, 0-9 và _"
                  value={draft.code}
                  onChange={(e) => patchDraft({ code: e.target.value })}
                />
              </label>
            </div>
            <div className="tr-pair">
              <label>
                Loại
                <select
                  value={draft.kind}
                  onChange={(e) => {
                    const nextKind = e.target.value
                    patchDraft({
                      kind: nextKind,
                      auth: nextKind === 'Function' ? 'Nội bộ' : 'OAuth 2.0',
                    })
                  }}
                >
                  {kinds.map((k) => (
                    <option key={k} value={k}>
                      {k}
                    </option>
                  ))}
                </select>
              </label>
              {draft.kind === 'API' && (
                <label>
                  Phương thức
                  <select value={draft.method} onChange={(e) => patchDraft({ method: e.target.value })}>
                    {['GET', 'POST', 'PUT', 'PATCH', 'DELETE'].map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </div>
            <label>
              {targets[draft.kind]}
              <input
                required
                value={draft.target}
                onChange={(e) => patchDraft({ target: e.target.value })}
                placeholder={draft.kind === 'API' ? '/v1/customers/{cif}' : 'Tên hàm hoặc đường dẫn MCP'}
              />
            </label>
            <div className="tr-pair">
              <label>
                Xác thực
                <select value={draft.auth} onChange={(e) => patchDraft({ auth: e.target.value })}>
                  {['OAuth 2.0', 'API Key', 'Nội bộ', 'Không'].map((a) => (
                    <option key={a} value={a}>
                      {a}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Thời gian chờ (giây)
                <input
                  type="number"
                  min={1}
                  max={300}
                  required
                  value={draft.seconds}
                  onChange={(e) => patchDraft({ seconds: e.target.value })}
                />
              </label>
            </div>
            <div className="tr-pair">
              <label>
                Đầu vào
                <input
                  required
                  value={draft.input}
                  onChange={(e) => patchDraft({ input: e.target.value })}
                  placeholder="cif, product"
                />
              </label>
              <label>
                Đầu ra
                <input
                  required
                  value={draft.output}
                  onChange={(e) => patchDraft({ output: e.target.value })}
                  placeholder="id, name"
                />
              </label>
            </div>
            <p>Tách các tên trường bằng dấu phẩy. Không nhập khóa hoặc mật khẩu.</p>
            <p>Địa chỉ, xác thực và thời gian chờ chỉ để mô tả, không đổi cách công cụ chạy.</p>
            <strong>Vai trò được sử dụng</strong>
            <div className="tr-roles">
              {ALL_ROLE_KEYS.map((roleKey) => (
                <label key={roleKey} className="inline-flex items-center text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={draft.roles.includes(roleKey)}
                    onChange={(e) =>
                      patchDraft({
                        roles: e.target.checked
                          ? [...draft.roles, roleKey]
                          : draft.roles.filter((x) => x !== roleKey),
                      })
                    }
                  />
                  {ROLE_LABELS[roleKey]}
                </label>
              ))}
            </div>
            <label className="inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={draft.enabled}
                onChange={(e) => patchDraft({ enabled: e.target.checked })}
              />
              Hoạt động
            </label>
            {draft.error && <p role="alert">{draft.error}</p>}
            <div className="tr-actions">
              <button type="button" onClick={() => setDraft(null)}>
                Hủy
              </button>
              <button type="submit" disabled={r.busy || cfg.busy} className="tr-primary">
                Lưu công cụ
              </button>
            </div>
          </form>
        </Modal>
      )}

      <ConfirmModal
        open={!!confirmDelete}
        danger
        title="Xóa công cụ tùy chỉnh?"
        message={
          confirmDelete
            ? `Gỡ công cụ "${confirmDelete.label}" (${confirmDelete.code})? Thao tác này không hoàn tác được.`
            : ''
        }
        confirmLabel="Xóa công cụ"
        onCancel={() => setConfirmDelete(null)}
        onConfirm={async () => {
          const target = confirmDelete
          setConfirmDelete(null)
          const nextExt = {
            ...ext,
            custom: ext.custom.filter((c) => c.code !== target.code),
          }
          if (await cfg.act('/tools/config', 'PUT', nextExt)) {
            select('')
            showToast?.(`Đã xóa công cụ ${target.label}`)
          }
        }}
      />

      <ConfirmModal
        open={!!pending}
        danger={pending?.enabled}
        title={pending?.enabled ? 'Tạm dừng công cụ?' : 'Kích hoạt công cụ?'}
        confirmLabel={pending?.enabled ? 'Tạm dừng' : 'Kích hoạt'}
        message={
          pending
            ? pending.label +
              ' · ' +
              (pending.agents.length
                ? (pending.enabled ? 'Agent sẽ không dùng được công cụ này gồm ' : 'Agent dùng công cụ này gồm ') + pending.agents.join(', ')
                : 'Chưa gán cho Agent nào.')
            : ''
        }
        onCancel={() => pause(null)}
        onConfirm={async () => {
          const target = pending
          pause(null)
          if (target.isSystem) {
            if (
              await r.act('/tools/' + target.code + '/status', 'PATCH', {
                enabled: !target.enabled,
              })
            ) {
              showToast?.(
                target.enabled
                  ? `Đã tạm dừng công cụ ${target.label}`
                  : `Đã kích hoạt công cụ ${target.label}`,
              )
            }
          } else {
            const nextExt = {
              ...ext,
              custom: ext.custom.map((c) => (c.code === target.code ? { ...c, enabled: !c.enabled } : c)),
            }
            if (await cfg.act('/tools/config', 'PUT', nextExt)) {
              showToast?.(
                target.enabled
                  ? `Đã tạm dừng công cụ ${target.label}`
                  : `Đã kích hoạt công cụ ${target.label}`,
              )
            }
          }
        }}
      />
    </>
  )
}
