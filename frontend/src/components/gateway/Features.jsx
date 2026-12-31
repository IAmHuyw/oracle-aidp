import React, { useEffect, useState } from 'react'
import { Plus, X } from 'lucide-react'
import { Modal } from '../OverlayPrimitives'
import { Switch, modelOptions, routeKey, useApi, usableRoutes } from './shared'
import { Select } from '../VabSelect'

const BUILTIN = {
  agent: ['AI Assistant', 'WORKSPACE', 'AI Workspace'],
  chat: ['AI Copilot (Customer 360)', 'C360', 'CUSTOMER 360'],
  'smart-note': ['Smart Note', 'C360', 'CUSTOMER 360'],
  knowledge: ['Hỏi đáp tri thức (KBM)', 'KBM', 'KNOWLEDGE HUB'],
}
const isOwn = (app) => app.id.startsWith('agent:')
const agentId = (a) => a.agent_id || a.id
const activePrompt = (app) => (app.prompts || []).find((p) => p.ver === app.activePromptVer) || app.prompts?.[0]
const formOf = (app) => ({
  // Fixed key order: the database returns keys in its own order, and the form is compared as text
  routes: (app.routeChain || [])
    .filter((r) => r.enabled !== false)
    .map(({ providerId, modelCode, modelDisplay }) => ({ providerId, modelCode, modelDisplay, enabled: true })),
  prompt: activePrompt(app)?.text || '',
})

function FeatureDetail({ config, app, save, openLogs, onRemoved, setDirty }) {
  const [form, setForm] = useState(() => formOf(app))
  const [busy, setBusy] = useState(false)
  const options = modelOptions(config)
  const changed = JSON.stringify(form) !== JSON.stringify(formOf(app))
  useEffect(() => {
    setDirty(changed)
    return () => setDirty(false)
  }, [changed])

  const update = (patch, message) =>
    save((cfg) => ({ ...cfg, apps: cfg.apps.map((a) => (a.id === app.id ? { ...a, ...patch(a) } : a)) }), message)

  const pick = (index, key) => {
    const option = options.find((o) => o.key === key)
    if (!option) return
    const { providerId, modelCode, modelDisplay } = option
    const routes = [...form.routes]
    routes[index] = { providerId, modelCode, modelDisplay, enabled: true }
    setForm({ ...form, routes })
  }
  const spare = options.filter((o) => !form.routes.some((r) => routeKey(r) === o.key))

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    const today = new Date().toLocaleDateString('vi-VN')
    const text = form.prompt.trim()
    const ok = await update((a) => {
      const patch = { routeChain: form.routes }
      if (text === (activePrompt(a)?.text || '').trim()) return patch
      const same = (a.prompts || []).find((p) => p.text.trim() === text)
      if (same) return { ...patch, activePromptVer: same.ver }
      const ver = Math.max(0, ...(a.prompts || []).map((p) => p.ver)) + 1
      const temp = activePrompt(a)?.temp ?? 0.2
      return { ...patch, activePromptVer: ver, prompts: [...(a.prompts || []), { ver, label: `Bản ${ver}`, updated: today, temp, text }] }
    }, `Đã lưu ${app.name}`)
    if (ok) setForm({ ...form, prompt: text })
    setBusy(false)
  }

  return (
    <form className="gwx-card" onSubmit={submit}>
      <div className="gwx-row">
        <h3>{app.name}</h3>
        <div className="gwx-actions">
          <button type="button" className="gwx-link" onClick={() => openLogs({ feature: app.id })}>
            Xem nhật ký
          </button>
          <Switch
            label={`Bật ${app.name}`}
            checked={app.enabled}
            onClick={() => update((a) => ({ enabled: !a.enabled }), app.enabled ? `Đã tắt ${app.name}` : `Đã bật ${app.name}`)}
          />
        </div>
      </div>

      <div className="gwx-section">
        <h4>Mô hình, gọi lần lượt từ trên xuống</h4>
        <div style={{ display: 'grid', gap: 8, marginTop: 10 }}>
          {form.routes.map((r, i) => {
            const known = options.some((o) => o.key === routeKey(r))
            return (
              <div key={routeKey(r)} style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                <span className="muted" style={{ width: 62, flexShrink: 0 }}>
                  {i ? 'Dự phòng' : 'Chính'}
                </span>
                <Select aria-label={i ? `Mô hình dự phòng ${i}` : 'Mô hình chính'} value={routeKey(r)} onChange={(e) => pick(i, e.target.value)}>
                  {!known && <option value={routeKey(r)}>{r.modelDisplay || r.modelCode} (không dùng được)</option>}
                  {options
                    .filter((o) => o.key === routeKey(r) || spare.includes(o))
                    .map((o) => (
                      <option key={o.key} value={o.key}>
                        {o.label}
                      </option>
                    ))}
                </Select>
                <button
                  type="button"
                  className="gwx-icon"
                  aria-label="Bỏ mô hình này"
                  disabled={form.routes.length < 2}
                  style={form.routes.length < 2 ? { visibility: 'hidden' } : undefined}
                  onClick={() => setForm({ ...form, routes: form.routes.filter((_, j) => j !== i) })}
                >
                  <X size={15} />
                </button>
              </div>
            )
          })}
        </div>
        {spare.length > 0 && (
          <button type="button" className="gwx-link" style={{ marginTop: 10 }} onClick={() => pick(form.routes.length, spare[0].key)}>
            {form.routes.length ? 'Thêm mô hình dự phòng' : 'Chọn mô hình'}
          </button>
        )}
      </div>

      <label className="gwx-field gwx-section">
        Chỉ dẫn thêm cho AI
        <textarea rows={4} value={form.prompt} onChange={(e) => setForm({ ...form, prompt: e.target.value })} />
      </label>
      {(app.prompts || []).length > 1 && (
        <Select
          aria-label="Lấy lại chỉ dẫn cũ"
          style={{ marginTop: 8, maxWidth: 260 }}
          value=""
          onChange={(e) => setForm({ ...form, prompt: app.prompts.find((p) => String(p.ver) === e.target.value).text })}
        >
          <option value="">Lấy lại chỉ dẫn cũ</option>
          {[...app.prompts].reverse().map((p) => (
            <option key={p.ver} value={p.ver}>
              Bản {p.ver} · {p.updated}
            </option>
          ))}
        </Select>
      )}

      <div className="gwx-row gwx-section">
        <div className="gwx-actions">
          <button type="submit" className="gwx-btn primary" disabled={!changed || busy}>
            {busy ? 'Đang lưu…' : 'Lưu'}
          </button>
          {changed && (
            <button type="button" className="gwx-btn" onClick={() => setForm(formOf(app))}>
              Hoàn tác
            </button>
          )}
        </div>
        {isOwn(app) && (
          <button
            type="button"
            className="gwx-link bad"
            onClick={async () => {
              if (await save((cfg) => ({ ...cfg, apps: cfg.apps.filter((a) => a.id !== app.id) }), `${app.name} dùng lại cấu hình chung`)) onRemoved()
            }}
          >
            Dùng lại cấu hình chung
          </button>
        )}
      </div>
    </form>
  )
}

export default function Features({ config, save, openLogs, selected, select, setDirty }) {
  const [adding, setAdding] = useState(false)
  const catalog = useApi('/agent/catalog')
  const apps = config.apps || []
  const current = apps.find((a) => a.id === selected) || apps[0]
  const taken = new Set(apps.flatMap((a) => a.agentIds || []))
  const choices = [
    ...Object.keys(BUILTIN)
      .filter((id) => !apps.some((a) => a.id === id))
      .map((id) => [id, BUILTIN[id][0]]),
    ...(catalog.data?.agents || [])
      .filter((a) => !taken.has(agentId(a)) && !apps.some((x) => x.id === `agent:${agentId(a)}`))
      .map((a) => [`agent:${agentId(a)}`, a.name]),
  ]
  const options = modelOptions(config)

  const add = async (e) => {
    e.preventDefault()
    const { target, model } = Object.fromEntries(new FormData(e.currentTarget))
    const { providerId, modelCode, modelDisplay } = options.find((o) => o.key === model)
    const [name, code, label] = BUILTIN[target] || [choices.find(([id]) => id === target)[1], 'WORKSPACE', 'AI Workspace']
    const app = {
      id: target,
      name,
      subsystem: { code, label },
      agentIds: BUILTIN[target] ? [] : [target.slice('agent:'.length)],
      enabled: true,
      routeChain: [{ providerId, modelCode, modelDisplay, enabled: true }],
      prompts: [],
    }
    if (await save((cfg) => ({ ...cfg, apps: [...cfg.apps, app] }), `Đã thêm ${name}`)) {
      select(target)
      setAdding(false)
    }
  }

  return (
    <div className="gwx-split">
      <nav className="gwx-list" aria-label="Tính năng">
        {apps.map((a) => {
          const usable = usableRoutes(a, config)
          return (
            <button key={a.id} type="button" className="item" aria-current={a.id === current?.id} onClick={() => select(a.id)}>
              <strong>{a.name}</strong>
              <small className={a.enabled && !usable.length ? 'bad' : ''}>
                {!a.enabled ? 'Đang tắt' : usable.length ? usable[0].modelDisplay || usable[0].modelCode : 'Chưa có mô hình dùng được'}
              </small>
            </button>
          )
        })}
        {choices.length > 0 && (
          <button type="button" className="gwx-btn" onClick={() => setAdding(true)}>
            <Plus size={14} /> Cấu hình riêng cho Agent
          </button>
        )}
      </nav>
      {current && (
        <FeatureDetail
          key={current.id}
          config={config}
          app={current}
          save={save}
          openLogs={openLogs}
          onRemoved={() => select(null)}
          setDirty={setDirty}
        />
      )}
      {adding && (
        <Modal open onClose={() => setAdding(false)} title="Cấu hình riêng" maxWidthClass="max-w-md">
          <form className="gwx" style={{ padding: 18 }} onSubmit={add}>
            <label className="gwx-field">
              Áp dụng cho
              <Select name="target" required defaultValue="">
                <option value="" disabled>
                  Chọn Agent
                </option>
                {choices.map(([id, name]) => (
                  <option key={id} value={id}>
                    {name}
                  </option>
                ))}
              </Select>
            </label>
            <label className="gwx-field">
              Mô hình chính
              <Select name="model" required defaultValue="">
                <option value="" disabled>
                  Chọn mô hình
                </option>
                {options.map((o) => (
                  <option key={o.key} value={o.key}>
                    {o.label}
                  </option>
                ))}
              </Select>
            </label>
            <div className="gwx-actions" style={{ justifyContent: 'flex-end' }}>
              <button type="button" className="gwx-btn" onClick={() => setAdding(false)}>
                Hủy
              </button>
              <button type="submit" className="gwx-btn primary">
                Thêm
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}
