import React, { useEffect, useState } from 'react'
import { Pencil, Plus, X } from 'lucide-react'
import { req } from '../../lib/api'
import { Modal } from '../OverlayPrimitives'
import { Switch, matchTerm, modelOptions, num, percent, useApi } from './shared'
import { Select } from '../VabSelect'

/** Local copy of saved values with one Save button. */
function useForm(saved, setDirty) {
  const key = JSON.stringify(saved)
  const [form, setForm] = useState(saved)
  const [busy, setBusy] = useState(false)
  const changed = JSON.stringify(form) !== key
  useEffect(() => setForm(saved), [key])
  useEffect(() => {
    setDirty(changed)
    return () => setDirty(false)
  }, [changed])
  const submit = (action) => async (e) => {
    e.preventDefault()
    setBusy(true)
    await action(form)
    setBusy(false)
  }
  const buttons = (
    <div className="gwx-actions" style={{ marginTop: 18 }}>
      <button type="submit" className="gwx-btn primary" disabled={!changed || busy}>
        {busy ? 'Đang lưu…' : 'Lưu'}
      </button>
      {changed && (
        <button type="button" className="gwx-btn" onClick={() => setForm(saved)}>
          Hoàn tác
        </button>
      )}
    </div>
  )
  return { form, setForm, submit, buttons }
}

function Limits({ config, policy, savePolicy, month, save, setDirty }) {
  const limitOf = (id) => Number(config.limits?.[`app:${id}`]?.tokens) || 0
  const { form, setForm, submit, buttons } = useForm(
    {
      token_budget: String(config.token_budget ?? 0),
      rpm: String(config.rpm ?? 60),
      retry: String(config.retry ?? 2),
      timeout: String(config.timeout ?? 35),
      fallback: policy?.fallback || '',
      apps: Object.fromEntries((config.apps || []).map((a) => [a.id, String(limitOf(a.id))])),
    },
    setDirty,
  )
  const used = month?.tokens || 0
  const usedBy = (id) => month?.by_feature?.find((f) => f.feature === id)?.tokens || 0
  const ratio = config.token_budget > 0 ? used / config.token_budget : 0
  const models = [...new Map(modelOptions(config).map((o) => [o.modelCode, o])).values()]
  const number = (key, label, min, max) => (
    <label className="gwx-field">
      {label}
      <input type="number" required min={min} max={max} value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
    </label>
  )

  const onSubmit = submit(async ({ apps, fallback, ...numbers }) => {
    const ok = await save((cfg) => {
      const limits = { ...cfg.limits }
      for (const [id, tokens] of Object.entries(apps)) {
        if (Number(tokens) > 0) limits[`app:${id}`] = { ...limits[`app:${id}`], tokens: Number(tokens) }
        else delete limits[`app:${id}`]
      }
      return { ...cfg, ...Object.fromEntries(Object.entries(numbers).map(([k, v]) => [k, Number(v)])), limits }
    }, 'Đã lưu hạn mức')
    if (ok && fallback !== (policy?.fallback || '')) await savePolicy({ fallback })
  })

  return (
    <form className="gwx-card" onSubmit={onSubmit}>
      <div className="gwx-row">
        <h3>Token tháng này</h3>
        <span className={ratio >= 1 ? 'bad' : ''}>
          {num(used)}
          {config.token_budget > 0 && ` / ${num(config.token_budget)} (${percent(used, config.token_budget)})`}
        </span>
      </div>
      {config.token_budget > 0 && (
        <div className="gwx-meter" style={{ marginTop: 10 }}>
          <i className={ratio >= 1 ? 'bad' : ''} style={{ width: `${Math.min(100, ratio * 100)}%` }} />
        </div>
      )}
      <div className="gwx-table" style={{ marginTop: 14 }}>
        <table>
          <thead>
            <tr>
              <th>Phạm vi</th>
              <th className="num">Đã dùng</th>
              <th style={{ width: 170 }}>Hạn mức</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>
                <strong>Toàn hệ thống</strong>
              </td>
              <td className="num">{num(used)}</td>
              <td>
                <input
                  type="number"
                  min={0}
                  required
                  aria-label="Hạn mức toàn hệ thống"
                  value={form.token_budget}
                  onChange={(e) => setForm({ ...form, token_budget: e.target.value })}
                />
              </td>
            </tr>
            {(config.apps || []).map((a) => (
              <tr key={a.id}>
                <td>{a.name}</td>
                <td className={'num ' + (limitOf(a.id) && usedBy(a.id) >= limitOf(a.id) ? 'bad' : '')}>{num(usedBy(a.id))}</td>
                <td>
                  <input
                    type="number"
                    min={0}
                    required
                    aria-label={`Hạn mức ${a.name}`}
                    value={form.apps[a.id] ?? 0}
                    onChange={(e) => setForm({ ...form, apps: { ...form.apps, [a.id]: e.target.value } })}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="muted" style={{ marginTop: 6 }}>
        Để 0 nếu không giới hạn.
      </p>

      <div className="gwx-section">
        <h4 style={{ marginBottom: 12 }}>Khi gọi mô hình</h4>
        <div className="gwx-fields">
          {number('rpm', 'Số yêu cầu tối đa mỗi phút', 1)}
          {number('timeout', 'Chờ tối đa (giây)', 5, 300)}
          {number('retry', 'Số lần thử lại', 0, 5)}
          <label className="gwx-field">
            Mô hình dự phòng cuối cùng
            <Select value={form.fallback} onChange={(e) => setForm({ ...form, fallback: e.target.value })}>
              <option value="">Không dùng</option>
              {form.fallback && !models.some((o) => o.modelCode === form.fallback) && (
                <option value={form.fallback}>{form.fallback} (không dùng được)</option>
              )}
              {models.map((o) => (
                <option key={o.modelCode} value={o.modelCode}>
                  {o.label}
                </option>
              ))}
            </Select>
          </label>
        </div>
      </div>
      {buttons}
    </form>
  )
}

function Words({ config, save, setDirty }) {
  const { form, setForm, submit, buttons } = useForm({ input: config.input || '', output: config.output || '' }, setDirty)
  const [sample, setSample] = useState('')
  const area = (key, label) => (
    <label className="gwx-field">
      {label}
      <textarea rows={6} placeholder="Mỗi dòng một từ hoặc cụm từ" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
    </label>
  )
  const verdict = (key, label) => {
    const hit = matchTerm(sample, form[key])
    return (
      <div className={hit ? 'bad' : 'muted'}>
        {label}: {hit ? `bị chặn vì có “${hit}”` : 'không bị chặn'}
      </div>
    )
  }
  return (
    <form className="gwx-card" onSubmit={submit((words) => save((cfg) => ({ ...cfg, ...words }), 'Đã lưu từ khóa'))}>
      <div className="gwx-fields">
        {area('input', 'Chặn câu hỏi có chứa')}
        {area('output', 'Ẩn câu trả lời có chứa')}
      </div>
      <label className="gwx-field" style={{ marginTop: 16 }}>
        Thử một câu
        <input value={sample} onChange={(e) => setSample(e.target.value)} />
      </label>
      {sample.trim() && (
        <div style={{ marginTop: 8 }}>
          {verdict('input', 'Câu hỏi')}
          {verdict('output', 'Câu trả lời')}
        </div>
      )}
      {buttons}
    </form>
  )
}

const ALWAYS = 'Họ tên khách hàng và RM, số di động, email, CCCD, số thẻ'
const OPTIONAL = [
  [0, 'CMND 9 số'],
  [1, 'Số điện thoại bàn'],
  [3, 'Số tài khoản'],
  [4, 'Họ tên người Việt trong câu chữ'],
]
const KINDS = {
  field: 'Trường trong hồ sơ khách hàng',
  format: 'Mã có định dạng cố định',
  words: 'Từ hoặc cụm từ',
}

function RuleForm({ rule, fields, onClose, onSave }) {
  const [form, setForm] = useState({
    type: rule?.type || 'field',
    name: rule?.name || '',
    fields: rule?.type === 'field' ? rule.values : [],
    text: rule && rule.type !== 'field' ? rule.values.join('\n') : '',
  })
  const [busy, setBusy] = useState(false)
  const byField = form.type === 'field'
  const values = byField ? form.fields : form.text.split('\n').map((v) => v.trim()).filter(Boolean)
  // A rule on one field is named after it, so there is nothing else to type
  const name = form.name.trim() || (byField && form.fields.length ? fields[form.fields[0]] : '')
  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    const ok = await onSave({ id: rule?.id || `rule-${Date.now()}`, enabled: rule?.enabled ?? true, name, type: form.type, values })
    if (!ok) setBusy(false)
  }
  return (
    <Modal open onClose={onClose} title={rule ? 'Sửa trường cần che' : 'Thêm trường cần che'} maxWidthClass="max-w-lg">
      <form className="gwx" style={{ padding: 18, overflowY: 'auto' }} onSubmit={submit}>
        <label className="gwx-field">
          Nhận biết bằng
          <Select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
            {Object.entries(KINDS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </Select>
        </label>
        {byField ? (
          <div className="gwx-pick" role="group" aria-label="Trường cần che" style={{ maxHeight: 240 }}>
            <div className="gwx-fields" style={{ gap: '0 14px' }}>
              {Object.entries(fields).map(([key, label]) => (
                <label key={key} className="gwx-check">
                  <input
                    type="checkbox"
                    checked={form.fields.includes(key)}
                    onChange={() =>
                      setForm({
                        ...form,
                        fields: form.fields.includes(key) ? form.fields.filter((k) => k !== key) : [...form.fields, key],
                      })
                    }
                  />
                  {label}
                </label>
              ))}
            </div>
          </div>
        ) : (
          <label className="gwx-field">
            {form.type === 'format' ? 'Mẫu mã' : 'Từ cần che'}
            <textarea
              rows={3}
              value={form.text}
              placeholder={form.type === 'format' ? 'HD-####-@@' : 'Dự án Sao Mai'}
              onChange={(e) => setForm({ ...form, text: e.target.value })}
            />
            <small>{form.type === 'format' ? '# là một chữ số, @ là một chữ cái. Mỗi dòng một mẫu.' : 'Mỗi dòng một từ hoặc cụm từ.'}</small>
          </label>
        )}
        <label className="gwx-field">
          Tên hiển thị
          <input
            value={form.name}
            maxLength={60}
            required={!byField}
            placeholder={(byField && fields[form.fields[0]]) || 'Mã hợp đồng'}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
        </label>
        <div className="gwx-actions" style={{ justifyContent: 'flex-end' }}>
          <button type="button" className="gwx-btn" onClick={onClose}>
            Hủy
          </button>
          <button type="submit" className="gwx-btn primary" disabled={busy || !values.length || !name}>
            Lưu
          </button>
        </div>
      </form>
    </Modal>
  )
}

function TryMask({ config }) {
  const [text, setText] = useState('Khách 200099, SĐT 0901234567, tài khoản 10020030040099 muốn tất toán.')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const rules = JSON.stringify([config.mask || [], config.mask_rules || []])
  useEffect(() => {
    let alive = true
    const timer = setTimeout(() => {
      const [mask, mask_rules] = JSON.parse(rules)
      req('/gateway/mask-preview', { method: 'POST', body: JSON.stringify({ text, mask, mask_rules }) })
        .then((res) => {
          if (!alive) return
          setResult(res)
          setError('')
        })
        .catch((err) => alive && setError(err.message))
    }, 350)
    return () => {
      alive = false
      clearTimeout(timer)
    }
  }, [text, rules])
  return (
    <section className="gwx-card">
      <h3>AI sẽ nhận được gì</h3>
      <label className="gwx-field" style={{ margin: '14px 0 8px' }}>
        Câu hỏi thử
        <textarea rows={3} value={text} maxLength={4000} onChange={(e) => setText(e.target.value)} />
      </label>
      {error && <p className="bad">{error}</p>}
      {result?.text !== undefined && <div className="gwx-out">{result.text}</div>}
      {result?.fields?.length > 0 && (
        <div className="gwx-table" style={{ marginTop: 16 }}>
          <table>
            <thead>
              <tr>
                <th>Hồ sơ mẫu</th>
                <th>Giá trị thật</th>
                <th>Gửi cho AI</th>
              </tr>
            </thead>
            <tbody>
              {result.fields.map((f) => (
                <tr key={f.key}>
                  <td>{f.label}</td>
                  <td>{f.before}</td>
                  <td>{f.after === null ? 'Không gửi' : f.after}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function Masking({ config, save }) {
  const [editing, setEditing] = useState(null)
  const catalog = useApi('/gateway/mask-fields')
  const fields = catalog.data || {}
  const rules = config.mask_rules || []
  const saveRules = (change, message) => save((cfg) => ({ ...cfg, mask_rules: change(cfg.mask_rules || []) }), message)
  const describe = (r) => (r.type === 'field' ? r.values.map((v) => fields[v] || v) : r.values).join(', ')

  return (
    <div className="gwx-two">
      <section className="gwx-card">
        <div className="gwx-row">
          <h3>Dữ liệu được che</h3>
          <button type="button" className="gwx-btn primary" disabled={!catalog.data} onClick={() => setEditing({})}>
            <Plus size={14} /> Thêm trường
          </button>
        </div>
        <div style={{ marginTop: 8 }}>
          <div className="gwx-line">
            <div>{ALWAYS}</div>
            <span className="muted" style={{ flexShrink: 0 }}>
              Luôn che
            </span>
          </div>
          {OPTIONAL.map(([index, label]) => (
            <div className="gwx-line" key={index}>
              <div>{label}</div>
              <Switch
                label={`Che ${label}`}
                checked={config.mask?.[index]}
                onClick={() => save((cfg) => ({ ...cfg, mask: [0, 1, 2, 3, 4].map((i) => (i === index ? !cfg.mask?.[i] : !!cfg.mask?.[i])) }))}
              />
            </div>
          ))}
          {rules.map((r) => (
            <div className="gwx-line" key={r.id}>
              <div>
                {r.name}
                {describe(r) !== r.name && <div className="muted">{describe(r)}</div>}
              </div>
              <div className="gwx-actions" style={{ gap: 4 }}>
                <button type="button" className="gwx-icon" aria-label={`Sửa ${r.name}`} title="Sửa" onClick={() => setEditing(r)}>
                  <Pencil size={14} />
                </button>
                <button
                  type="button"
                  className="gwx-icon"
                  aria-label={`Xóa ${r.name}`}
                  title="Xóa"
                  onClick={() => saveRules((all) => all.filter((x) => x.id !== r.id), `Đã xóa ${r.name}`)}
                >
                  <X size={15} />
                </button>
                <Switch
                  label={`Che ${r.name}`}
                  checked={r.enabled}
                  onClick={() => saveRules((all) => all.map((x) => (x.id === r.id ? { ...x, enabled: !x.enabled } : x)))}
                />
              </div>
            </div>
          ))}
        </div>
        {catalog.error && <p className="bad">{catalog.error}</p>}
        <p className="muted" style={{ marginTop: 12 }}>
          Người dùng vẫn thấy giá trị thật trong câu trả lời. Máy chủ nội bộ nhận dữ liệu gốc.
        </p>
      </section>
      <TryMask config={config} />
      {editing && (
        <RuleForm
          rule={editing.id ? editing : null}
          fields={fields}
          onClose={() => setEditing(null)}
          onSave={async (rule) => {
            const ok = await saveRules(
              (all) => (all.some((x) => x.id === rule.id) ? all.map((x) => (x.id === rule.id ? rule : x)) : [...all, rule]),
              `Đã lưu ${rule.name}`,
            )
            if (ok) setEditing(null)
            return ok
          }}
        />
      )}
    </div>
  )
}

const SECTIONS = { limits: 'Hạn mức', words: 'Chặn từ khóa', mask: 'Che dữ liệu' }

export default function Policy({ section, setSection, ...props }) {
  const Section = { limits: Limits, words: Words, mask: Masking }[section]
  return (
    <>
      <div className="gwx-sub">
        {Object.entries(SECTIONS).map(([key, label]) => (
          <button key={key} type="button" aria-pressed={key === section} onClick={() => setSection(key)}>
            {label}
          </button>
        ))}
      </div>
      <Section {...props} />
    </>
  )
}
