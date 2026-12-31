import React, { useEffect, useMemo, useState } from 'react'
import { Plus, X } from 'lucide-react'
import { req } from '../../lib/api'
import { ConfirmModal } from '../../lib/theme'
import { Modal } from '../OverlayPrimitives'
import { Switch, enabledModels, featuresUsing, isInternal, num, providerState, usableRoutes } from './shared'
import { Select } from '../VabSelect'

const PRESETS = [
  { name: 'OpenRouter', driver: 'openai', hosting: 'Cloud', endpoint: 'https://openrouter.ai/api/v1', key: 'OPENROUTER_API_KEY' },
  { name: 'OpenAI', driver: 'openai', hosting: 'Cloud', endpoint: 'https://api.openai.com/v1', key: 'OPENAI_API_KEY' },
  { name: 'Google Gemini', driver: 'gemini', hosting: 'Cloud', endpoint: 'https://generativelanguage.googleapis.com/v1beta', key: 'GEMINI_API_KEY' },
  { name: 'Máy chủ nội bộ', driver: 'openai', hosting: 'On-Premise', endpoint: 'http://localhost:11434/v1', key: 'OLLAMA_API_KEY' },
  { name: 'Dịch vụ khác', driver: 'openai', hosting: 'Cloud', endpoint: 'https://', key: 'CUSTOM_AI_KEY' },
]
const HOSTING = [
  ['Cloud', 'Bên ngoài (Cloud)'],
  ['Private Cloud', 'Cloud riêng'],
  ['Customer VPC', 'VPC của ngân hàng'],
  ['On-Premise', 'Máy chủ nội bộ'],
]
const DATA_KINDS = [
  ['public_kb', 'Tài liệu và quy định'],
  ['masked_c360', 'Hồ sơ khách hàng'],
  ['confidential_pii', 'Tài liệu Mật'],
]
const MODEL_CODE = /^[a-zA-Z0-9._:/-]{2,100}$/
const names = (apps) => apps.map((a) => a.name).join(', ')

function ConnectionFields({ form, setForm, hasKey, builtin }) {
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })
  return (
    <div className="gwx-fields">
      <label className="gwx-field">
        Tên
        <input required value={form.name} onChange={set('name')} />
      </label>
      <label className="gwx-field">
        Nơi chạy
        <Select value={form.hosting} disabled={builtin} onChange={set('hosting')}>
          {HOSTING.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </Select>
      </label>
      <label className="gwx-field">
        Địa chỉ API
        <input required value={form.endpoint} onChange={set('endpoint')} />
      </label>
      <label className="gwx-field">
        API Key
        <input
          type="password"
          autoComplete="new-password"
          placeholder={hasKey ? 'Đã lưu, nhập để đổi' : 'Dán API Key'}
          value={form.apiKey}
          onChange={set('apiKey')}
        />
      </label>
    </div>
  )
}

function AddProvider({ onClose, onCreate, busy }) {
  const [preset, setPreset] = useState(PRESETS[0])
  const [form, setForm] = useState({ ...PRESETS[0], apiKey: '' })
  return (
    <Modal open onClose={onClose} title="Thêm nhà cung cấp" maxWidthClass="max-w-xl">
      <form
        className="gwx"
        style={{ padding: 18 }}
        onSubmit={(e) => {
          e.preventDefault()
          onCreate(form)
        }}
      >
        <label className="gwx-field">
          Dịch vụ
          <Select
            value={preset.name}
            onChange={(e) => {
              const next = PRESETS.find((p) => p.name === e.target.value)
              setPreset(next)
              setForm({ ...next, apiKey: form.apiKey })
            }}
          >
            {PRESETS.map((p) => (
              <option key={p.name}>{p.name}</option>
            ))}
          </Select>
        </label>
        <ConnectionFields form={form} setForm={setForm} />
        <div className="gwx-actions" style={{ justifyContent: 'flex-end' }}>
          <button type="button" className="gwx-btn" onClick={onClose}>
            Hủy
          </button>
          <button type="submit" className="gwx-btn primary" disabled={busy || !form.apiKey.trim()}>
            {busy ? 'Đang kiểm tra…' : 'Lưu và kiểm tra'}
          </button>
        </div>
      </form>
    </Modal>
  )
}

function ModelPicker({ provider, onClose, onAdd, busy }) {
  const [found, setFound] = useState(null)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [picked, setPicked] = useState([])
  useEffect(() => {
    let alive = true
    req(`/gateway/providers/${encodeURIComponent(provider.id)}/sync-models`, { method: 'POST' })
      .then((res) => {
        if (!alive) return
        setFound(res.models || [])
        if (!res.ok) setError(res.message)
      })
      .catch((err) => {
        if (!alive) return
        setFound([])
        setError(err.message)
      })
    return () => {
      alive = false
    }
  }, [provider.id])

  const owned = new Set((provider.models || []).map((m) => m.code))
  const text = search.trim()
  const matches = (found || []).filter(
    (m) => !owned.has(m.code) && `${m.display} ${m.code}`.toLowerCase().includes(text.toLowerCase()),
  )
  const typed =
    found && MODEL_CODE.test(text) && !owned.has(text) && !found.some((m) => m.code === text)
      ? [{ code: text, display: text, caps: ['Văn bản'], enabled: true }]
      : []
  const toggle = (m) =>
    setPicked(picked.some((x) => x.code === m.code) ? picked.filter((x) => x.code !== m.code) : [...picked, m])

  return (
    <Modal open onClose={onClose} title={`Thêm mô hình · ${provider.name}`} maxWidthClass="max-w-lg">
      <div className="gwx" style={{ padding: 18 }}>
        <input
          type="search"
          autoFocus
          aria-label="Tìm hoặc nhập mã mô hình"
          placeholder="Tìm hoặc nhập mã mô hình"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        {error && <div className="bad">{error}</div>}
        <div className="gwx-pick">
          {!found && <p className="muted">Đang lấy danh sách…</p>}
          {[...matches.slice(0, 100), ...typed].map((m) => (
            <label key={m.code} className="gwx-check">
              <input type="checkbox" checked={picked.some((x) => x.code === m.code)} onChange={() => toggle(m)} />
              <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>
                {m.display}
                {m.display !== m.code && <span className="muted"> · {m.code}</span>}
              </span>
            </label>
          ))}
          {found && !matches.length && !typed.length && <p className="muted">Không có mô hình phù hợp.</p>}
          {matches.length > 100 && <p className="muted">Còn {num(matches.length - 100)} mô hình, hãy gõ để tìm.</p>}
        </div>
        <div className="gwx-actions" style={{ justifyContent: 'flex-end' }}>
          <button type="button" className="gwx-btn" onClick={onClose}>
            Hủy
          </button>
          <button type="button" className="gwx-btn primary" disabled={!picked.length || busy} onClick={() => onAdd(picked)}>
            Thêm{picked.length ? ` ${picked.length} mô hình` : ''}
          </button>
        </div>
      </div>
    </Modal>
  )
}

const formOf = (p) => ({ name: p.name, hosting: p.hosting, endpoint: p.endpoint, driver: p.driver, key: p.key, apiKey: '' })

function ProviderDetail({ config, provider: p, save, reload, showToast, onRemoved, setDirty }) {
  const [form, setForm] = useState(() => formOf(p))
  const [busy, setBusy] = useState(false)
  const [picking, setPicking] = useState(false)
  const [confirm, setConfirm] = useState(null)
  const builtin = p.id === 'gem'
  const state = providerState(p)
  const models = p.models || []
  const using = featuresUsing(config, p.id)
  const changed = JSON.stringify(form) !== JSON.stringify(formOf(p))
  useEffect(() => {
    setDirty(changed)
    return () => setDirty(false)
  }, [changed])

  const update = (patch, message) =>
    save((cfg) => ({ ...cfg, providers: cfg.providers.map((x) => (x.id === p.id ? { ...x, ...patch(x) } : x)) }), message)
  const updateModel = (code, patch) =>
    update((x) => ({ models: x.models.map((m) => (m.code === code ? { ...m, ...patch } : m)) }))

  /** Features that would be left without any model once `gone` routes stop working. */
  const stranded = (gone) =>
    using.filter((a) => {
      const usable = usableRoutes(a, config)
      return a.enabled && usable.length > 0 && usable.every(gone)
    })
  const guard = (gone, title, action) => {
    const lost = stranded(gone)
    if (!lost.length) return action()
    setConfirm({ title, message: `${names(lost)} sẽ không còn mô hình đã chọn.`, action })
  }

  const saveAndTest = async (e) => {
    e?.preventDefault()
    setBusy(true)
    try {
      const { apiKey, ...fields } = form
      if (changed) {
        const ok = await update(() => ({
          ...fields,
          allowedData: { ...p.allowedData, ...(fields.hosting === 'On-Premise' ? {} : { confidential_pii: false }) },
        }))
        if (!ok) return
      }
      if (apiKey.trim())
        await req(`/gateway/providers/${encodeURIComponent(p.id)}/key`, {
          method: 'PUT',
          body: JSON.stringify({ api_key: apiKey.trim() }),
        })
      const res = await req(`/gateway/providers/${encodeURIComponent(p.id)}/test`, { method: 'POST' })
      setForm({ ...form, apiKey: '' })
      showToast?.(res.message, res.ok ? 'success' : 'error')
      await reload()
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="gwx-card">
      <div className="gwx-row">
        <div>
          <h3>{p.name}</h3>
          <span className={state.tone}>{state.text}</span>
          {p.lastChecked && <span className="muted"> · kiểm tra {p.lastChecked}</span>}
        </div>
        <Switch
          label={`Bật ${p.name}`}
          checked={p.enabled && p.key_configured}
          disabled={!p.key_configured}
          onClick={() =>
            p.enabled
              ? guard((r) => r.providerId === p.id, `Tắt ${p.name}?`, () => update(() => ({ enabled: false }), `Đã tắt ${p.name}`))
              : update(() => ({ enabled: true }), `Đã bật ${p.name}`)
          }
        />
      </div>
      {p.lastChecked && !p.lastOk && p.key_configured && (
        <p className="bad" style={{ marginTop: 8 }}>
          {p.lastMessage}
        </p>
      )}

      <form className="gwx-section" onSubmit={saveAndTest}>
        <ConnectionFields form={form} setForm={setForm} hasKey={p.key_configured} builtin={builtin} />
        <div className="gwx-actions" style={{ marginTop: 14 }}>
          <button type="submit" className={'gwx-btn ' + (changed ? 'primary' : '')} disabled={busy || (!p.key_configured && !form.apiKey.trim())}>
            {busy ? 'Đang kiểm tra…' : changed ? 'Lưu và kiểm tra' : 'Kiểm tra kết nối'}
          </button>
          {changed && (
            <button type="button" className="gwx-btn" onClick={() => setForm(formOf(p))}>
              Hoàn tác
            </button>
          )}
        </div>
      </form>

      <div className="gwx-section">
        <div className="gwx-row" style={{ marginBottom: 4 }}>
          <h4>Mô hình</h4>
          <button type="button" className="gwx-btn" disabled={!p.key_configured} onClick={() => setPicking(true)}>
            <Plus size={14} /> Thêm mô hình
          </button>
        </div>
        {models.map((m) => {
          const users = featuresUsing(config, p.id, m.code)
          const isModel = (r) => r.providerId === p.id && r.modelCode === m.code
          return (
            <div className="gwx-line" key={m.code}>
              <div>
                {m.display || m.code}
                <div className="muted">{[m.display !== m.code && m.code, users.length && `Dùng cho ${names(users)}`].filter(Boolean).join(' · ')}</div>
              </div>
              <div className="gwx-actions">
                {!m.builtin && !users.length && (
                  <button
                    type="button"
                    className="gwx-icon"
                    aria-label={`Gỡ ${m.display || m.code}`}
                    title="Gỡ mô hình"
                    onClick={() => update((x) => ({ models: x.models.filter((y) => y.code !== m.code) }), 'Đã gỡ mô hình')}
                  >
                    <X size={15} />
                  </button>
                )}
                <Switch
                  label={`Bật ${m.display || m.code}`}
                  checked={m.enabled !== false}
                  onClick={() =>
                    m.enabled !== false
                      ? guard(isModel, `Tắt ${m.display || m.code}?`, () => updateModel(m.code, { enabled: false }))
                      : updateModel(m.code, { enabled: true })
                  }
                />
              </div>
            </div>
          )
        })}
        {!models.length && <p className="muted">Chưa có mô hình.</p>}
      </div>

      <div className="gwx-section">
        <h4>Được nhận</h4>
        {DATA_KINDS.filter(([key]) => key !== 'confidential_pii' || isInternal(p)).map(([key, label]) => (
          <label key={key} className="gwx-check">
            <input
              type="checkbox"
              checked={key === 'confidential_pii' ? !!p.allowedData?.[key] : p.allowedData?.[key] !== false}
              onChange={(e) => {
                const allowed = e.target.checked
                update((x) => ({ allowedData: { ...x.allowedData, [key]: allowed } }))
              }}
            />
            {label}
          </label>
        ))}
        {!isInternal(p) && <p className="muted">Nội dung tài liệu Mật không bao giờ gửi ra ngoài.</p>}
      </div>

      <details className="gwx-section">
        <summary>Nâng cao</summary>
        <div className="gwx-fields" style={{ marginTop: 12 }}>
          <label className="gwx-field">
            Chuẩn API
            <Select value={form.driver} disabled={builtin} onChange={(e) => setForm({ ...form, driver: e.target.value })}>
              <option value="openai">OpenAI</option>
              <option value="gemini">Google Gemini</option>
            </Select>
          </label>
          <label className="gwx-field">
            Biến môi trường chứa API Key
            <input value={form.key || ''} onChange={(e) => setForm({ ...form, key: e.target.value })} />
          </label>
        </div>
        <div className="gwx-line" style={{ marginTop: 12 }}>
          <div>
            Giả lập lỗi 503
            <div className="muted">Yêu cầu thật tới nhà cung cấp này sẽ bị lỗi.</div>
          </div>
          <Switch label="Giả lập lỗi 503" checked={p.down} onClick={() => update((x) => ({ down: !x.down }))} />
        </div>
        <div className="gwx-actions" style={{ marginTop: 10 }}>
          {p.key_source === 'UI' && (
            <button
              type="button"
              className="gwx-link bad"
              onClick={() =>
                setConfirm({
                  title: 'Xóa API Key?',
                  message: 'Hệ thống sẽ dùng biến môi trường nếu có.',
                  action: async () => {
                    await req(`/gateway/providers/${encodeURIComponent(p.id)}/key`, { method: 'PUT', body: JSON.stringify({ api_key: '' }) })
                    await reload()
                  },
                })
              }
            >
              Xóa API Key
            </button>
          )}
          {!builtin && (
            <button
              type="button"
              className="gwx-link bad"
              onClick={() =>
                setConfirm({
                  title: `Xóa ${p.name}?`,
                  message: using.length ? `Đang dùng cho ${names(using)}.` : 'Không tính năng nào đang dùng.',
                  action: async () => {
                    const ok = await save(
                      (cfg) => ({
                        ...cfg,
                        providers: cfg.providers.filter((x) => x.id !== p.id),
                        apps: cfg.apps.map((a) => ({ ...a, routeChain: (a.routeChain || []).filter((r) => r.providerId !== p.id) })),
                      }),
                      `Đã xóa ${p.name}`,
                    )
                    if (ok) onRemoved()
                  },
                })
              }
            >
              Xóa nhà cung cấp
            </button>
          )}
        </div>
      </details>

      {picking && (
        <ModelPicker
          provider={p}
          onClose={() => setPicking(false)}
          onAdd={async (added) => {
            const ok = await update(
              (x) => ({ models: [...(x.models || []), ...added.filter((m) => !(x.models || []).some((y) => y.code === m.code))] }),
              `Đã thêm ${added.length} mô hình`,
            )
            if (ok) setPicking(false)
          }}
        />
      )}
      <ConfirmModal
        open={!!confirm}
        title={confirm?.title}
        message={confirm?.message}
        confirmLabel="Đồng ý"
        danger
        onCancel={() => setConfirm(null)}
        onConfirm={async () => {
          const { action } = confirm
          setConfirm(null)
          try {
            await action()
          } catch (err) {
            showToast?.(err.message, 'error')
          }
        }}
      />
    </section>
  )
}

export default function Providers({ config, save, reload, showToast, selected, select, setDirty }) {
  const [adding, setAdding] = useState(false)
  const [busy, setBusy] = useState(false)
  const providers = useMemo(() => config.providers || [], [config])
  const current = providers.find((p) => p.id === selected) || providers[0]

  const create = async ({ apiKey, ...fields }) => {
    setBusy(true)
    const id = `prov-${Date.now()}`
    try {
      const ok = await save((cfg) => ({
        ...cfg,
        providers: [
          ...cfg.providers,
          { ...fields, id, enabled: true, down: false, models: [], allowedData: { public_kb: true, masked_c360: true, confidential_pii: false } },
        ],
      }))
      if (!ok) return
      const path = `/gateway/providers/${encodeURIComponent(id)}`
      await req(`${path}/key`, { method: 'PUT', body: JSON.stringify({ api_key: apiKey.trim() }) })
      const res = await req(`${path}/test`, { method: 'POST' })
      showToast?.(res.ok ? 'Đã kết nối. Hãy thêm mô hình để dùng.' : res.message, res.ok ? 'success' : 'error')
      setAdding(false)
      select(id)
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      await reload()
      setBusy(false)
    }
  }

  return (
    <div className="gwx-split">
      <nav className="gwx-list" aria-label="Nhà cung cấp">
        {providers.map((p) => {
          const state = providerState(p)
          return (
            <button key={p.id} type="button" className="item" aria-current={p.id === current?.id} onClick={() => select(p.id)}>
              <strong>{p.name}</strong>
              <small className={state.tone === 'muted' ? '' : state.tone}>
                {state.text === 'Sẵn sàng' ? `Sẵn sàng · ${enabledModels(p).length} mô hình` : state.text}
              </small>
            </button>
          )
        })}
        <button type="button" className="gwx-btn" onClick={() => setAdding(true)}>
          <Plus size={14} /> Thêm nhà cung cấp
        </button>
      </nav>
      {current && (
        <ProviderDetail
          key={current.id}
          config={config}
          provider={current}
          save={save}
          reload={reload}
          showToast={showToast}
          onRemoved={() => select(null)}
          setDirty={setDirty}
        />
      )}
      {adding && <AddProvider busy={busy} onClose={() => setAdding(false)} onCreate={create} />}
    </div>
  )
}
