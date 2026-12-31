import React, { useEffect, useState } from 'react'
import { FileText, Send, Ban } from 'lucide-react'
import SourceDocDrawer from '../SourceDocDrawer'
import { Select } from '../VabSelect'
import './decisionRules.css'
import { req } from '../../lib/api'

const path = '/decision-rules'
const thresholds = (params = {}) => {
  const parts = [
    `${params.maturity_days ?? 15} ngày đáo hạn`,
    `${Math.round((params.utilization_threshold ?? 0.75) * 10000) / 100}% hạn mức`,
  ]
  if (params.cooling_hours != null) parts.push(`hạ nhiệt ${params.cooling_hours}h`)
  if (params.min_age != null) parts.push(`tuổi >= ${params.min_age}`)
  if (params.classic_min_assets != null) parts.push(`Classic >= ${Math.round(params.classic_min_assets / 1e6)}tr`)
  if (params.casa_ratio_threshold != null) parts.push(`CASA < ${Math.round(params.casa_ratio_threshold * 100)}%`)
  if (params.rank_weights) parts.push('Trọng số ' + params.rank_weights.join(' / ') + ' %')
  return parts.join(' · ')
}

export default function DecisionRules({ username }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [version, setVersion] = useState('')
  const [review, setReview] = useState(null)
  const [showSource, setShowSource] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let active = true
    req(path).then((result) => { if (active) setData(result) })
      .catch((err) => { if (active) setError(err.message) })
    return () => { active = false }
  }, [])

  async function submit(url, body, form) {
    setBusy(true)
    setError('')
    try {
      await req(url, { method: 'POST', body: body ? JSON.stringify(body) : undefined })
      form?.reset()
      if (form) setVersion('')
      setData(await req(path))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function create(event) {
    event.preventDefault()
    const fields = Object.fromEntries(new FormData(event.currentTarget))
    const {
      days, percent, cooling_hours, min_age, platinum_min_assets, classic_min_assets,
      casa_ratio_percent, max_open_leads, max_contacts_per_30d, product_rejection_cooldown_days,
      card_min_ratings, platinum_ratings, ...draft
    } = fields
    const parameters = {
      maturity_days: Number(days),
      utilization_threshold: Number(percent) / 100,
    }
    if (cooling_hours !== '') parameters.cooling_hours = Number(cooling_hours)
    if (min_age !== '') parameters.min_age = Number(min_age)
    if (platinum_min_assets !== '') parameters.platinum_min_assets = Number(platinum_min_assets)
    if (classic_min_assets !== '') parameters.classic_min_assets = Number(classic_min_assets)
    if (casa_ratio_percent !== '') parameters.casa_ratio_threshold = Number(casa_ratio_percent) / 100
    if (max_open_leads !== '') parameters.max_open_leads = Number(max_open_leads)
    if (max_contacts_per_30d !== '') parameters.max_contacts_per_30d = Number(max_contacts_per_30d)
    if (product_rejection_cooldown_days !== '') {
      parameters.product_rejection_cooldown_days = Number(product_rejection_cooldown_days)
    }
    for (const [key, value] of Object.entries({ card_min_ratings, platinum_ratings })) {
      if (value.trim()) parameters[key] = value.toUpperCase().split(',').map(s => s.trim())
    }
    const weights = ['fit', 'urgency', 'response', 'value'].map(key => {
      const value = draft['weight_' + key]
      delete draft['weight_' + key]
      return value
    })
    if (weights.some(Boolean)) {
      if (!weights.every(Boolean) || weights.reduce((total, w) => total + Number(w), 0) !== 100) {
        setError('Nhập đủ bốn trọng số có tổng bằng 100%.')
        return
      }
      parameters.rank_weights = weights.map(Number)
    }
    const service_evidence = {}
    for (const key of Object.keys(data.service_clauses || {})) {
      const clause = draft['service_clause_' + key]?.trim()
      const excerpt = draft['service_excerpt_' + key]?.trim()
      delete draft['service_clause_' + key]
      delete draft['service_excerpt_' + key]
      if (clause || excerpt) service_evidence[key] = { clause, excerpt }
    }
    const parameter_evidence = {}
    for (const key of Object.keys(data.parameter_metadata)) {
      const clause = draft['clause_' + key]?.trim()
      const excerpt = draft['excerpt_' + key]?.trim()
      delete draft['clause_' + key]
      delete draft['excerpt_' + key]
      if (clause || excerpt) parameter_evidence[key] = { clause, excerpt }
    }
    if (data.requires_approval) {
      const missing = [
        ...Object.entries(data.parameter_metadata).filter(([key]) => parameters[key] == null).map(([, meta]) => meta.label_vi),
        ...Object.entries(data.service_clauses).filter(([key]) => !service_evidence[key]?.clause || !service_evidence[key]?.excerpt).map(([, label]) => label),
      ]
      if (missing.length) {
        setError('Cần bổ sung ' + missing.join(', '))
        return
      }
    }
    submit(path, { ...draft, service_evidence, parameter_evidence, effective_to: draft.effective_to || null, parameters }, event.currentTarget)
  }

  async function revokeRelease(releaseId) {
    const reason = window.prompt('Nhập lý do thu hồi bộ luật này:')
    if (!reason || !reason.trim()) return
    await submit(`${path}/${releaseId}/revoke`, { reason: reason.trim() })
  }

  if (!data) return <p role="status">{error || 'Đang tải luật NBA/NBO…'}</p>

  const { active, documents, can_create, releases, effective_parameters: effParams, parameter_provenance: prov } = data
  const draft = documents.find((doc) => doc.version_id === version) || documents[0]
  const source = review?.basis || (can_create && draft)
  const status = active.status === 'BLOCKED' ? 'Tạm dừng bán' : active.is_demo ? 'Luật mẫu' : 'Đang áp dụng'

  function openReview(rule) {
    setReview(rule)
    setShowSource(true)
    document.getElementById('rule-workspace').scrollIntoView({ block: 'start' })
  }

  return (
    <section className="kbm-card rule-editor">
      <header>
        <strong>{status}</strong>
        {active.status !== 'BLOCKED' && <span>{thresholds(effParams || active.parameters)}</span>}
        {active.notice && <small>{active.notice}</small>}
      </header>
      {error && <p role="alert">{error}</p>}
      <div id="rule-workspace" className={showSource ? 'rule-workspace viewing' : 'rule-workspace'}>
        {source && (
          <button type="button" className="kbm-btn rule-switch" onClick={() => setShowSource(!showSource)}>
            {showSource ? 'Quay lại luật' : 'Xem tài liệu gốc'}
          </button>
        )}
        <div className="rule-fields">
          {review ? (
            <>
              <button className="kbm-btn" onClick={() => { setReview(null); setShowSource(false) }}>Đóng đối chiếu</button>
              <h2>Đối chiếu luật</h2>
              <RuleDetails rule={review} />
            </>
          ) : !can_create ? <h2>Luật NBA/NBO</h2> : !draft ? (
            <p>Chưa có văn bản đủ điều kiện trong Kho dùng chung.</p>
          ) : null}
          {can_create && draft && (
            <form hidden={Boolean(review)} onSubmit={create}>
              <h2>Đề xuất luật NBA/NBO</h2>
              <p className="rule-guide">
                Chọn văn bản quy định ngưỡng đáo hạn và hạn mức thẻ. {data.requires_approval
                  ? 'Cần đủ tham số, trọng số và căn cứ xử lý sự cố để áp dụng.'
                  : 'Các trường bỏ trống dùng giá trị mặc định POC.'}
              </p>
              <label>
                Văn bản làm căn cứ
                <Select
                  name="version_id"
                  aria-label="Văn bản làm căn cứ"
                  style={{ width: '100%' }}
                  value={draft.version_id}
                  disabled={busy}
                  onChange={(event) => setVersion(event.target.value)}
                  required
                >
                  {documents.map((doc) => (
                    <option key={doc.version_id} value={doc.version_id}>
                      {doc.title} · v{doc.version_no} · {doc.effective_date}
                    </option>
                  ))}
                </Select>
              </label>
              <div className="rule-pair">
                <label>Ngày bắt đầu áp dụng luật<input type="date" name="effective_from" required /></label>
                <label>Ngày hết hiệu lực (tùy chọn)<input type="date" name="effective_to" /></label>
              </div>
              <div key={draft.version_id} className="rule-conditions">
                {['Đáo hạn', 'Sử dụng hạn mức'].map((title, index) => (
                  <fieldset key={title}>
                    <legend>{title}</legend>
                    <div className="rule-pair">
                      {index
                        ? <label>Tỷ lệ sử dụng hạn mức (%)<input type="number" name="percent" min="0.01" step="0.01" max="100" required /></label>
                        : <label>Số ngày trước đáo hạn<input type="number" name="days" min="1" max="365" required /></label>}
                      <label>Tên điều khoản<input name={index ? 'utilization_clause' : 'clause'} placeholder="Ví dụ: Điều 4" maxLength={200} required /></label>
                    </div>
                    <label>
                      Trích dẫn nguyên văn
                      <textarea
                        name={index ? 'utilization_excerpt' : 'excerpt'}
                        aria-label={title}
                        placeholder={index ? 'Dán đoạn có tên điều khoản và tỷ lệ %' : 'Dán đoạn có tên điều khoản và số ngày'}
                        rows={3}
                        maxLength={4000}
                        required
                      />
                    </label>
                  </fieldset>
                ))}
              </div>
              <details className="mt-2">
                <summary className="cursor-pointer font-semibold text-sm">Tham số và căn cứ {data.requires_approval ? '(bắt buộc trước khi duyệt)' : '(tùy chọn)'}</summary>
                <div className="rule-pair mt-2">
                  <label>Hạ nhiệt sau sự cố (giờ)<input type="number" name="cooling_hours" min="0" max="720" placeholder={String(effParams?.cooling_hours ?? 48)} /></label>
                  <label>Tuổi tối thiểu tín dụng<input type="number" name="min_age" min="15" max="80" placeholder={String(effParams?.min_age ?? 18)} /></label>
                </div>
                <div className="rule-pair">
                  <label>Tài sản Platinum (VND)<input type="number" name="platinum_min_assets" min="0" placeholder={String(effParams?.platinum_min_assets ?? 1000000000)} /></label>
                  <label>Ngưỡng gợi ý Classic (VND)<input type="number" name="classic_min_assets" min="0" placeholder={String(effParams?.classic_min_assets ?? 100000000)} /></label>
                </div>
                <div className="rule-pair">
                  <label>Ngưỡng CASA thấp (%)<input type="number" name="casa_ratio_percent" min="1" max="100" step="1" placeholder={String(Math.round((effParams?.casa_ratio_threshold ?? 0.25) * 100))} /></label>
                  <label>Trần Lead đang mở<input type="number" name="max_open_leads" min="1" max="20" placeholder={String(effParams?.max_open_leads ?? 3)} /></label>
                </div>
                <div className="rule-pair">
                  <label>Giới hạn liên hệ / 30 ngày<input type="number" name="max_contacts_per_30d" min="1" max="50" placeholder={String(effParams?.max_contacts_per_30d ?? 4)} /></label>
                  <label>Chờ chào lại sau từ chối SP (ngày)<input type="number" name="product_rejection_cooldown_days" min="1" max="365" placeholder={String(effParams?.product_rejection_cooldown_days ?? 30)} /></label>
                </div>
                <div className="rule-pair">
                  <label>Hạng thẻ<input name="card_min_ratings" placeholder="AAA, AA, A, BBB, BB" /></label>
                  <label>Hạng Platinum<input name="platinum_ratings" placeholder="AAA, AA, A" /></label>
                </div>
                <fieldset>
                  <legend>Trọng số xếp hạng (%)</legend>
                  <div className="rule-pair">
                    {Object.entries({ fit: 'Phù hợp', urgency: 'Cấp bách', response: 'Phản hồi', value: 'Giá trị' }).map(([key, label], i) => (
                      <label key={key}>{label}<input name={'weight_' + key} type="number" min="0" max="100" placeholder={String(effParams?.rank_weights?.[i] ?? '')} /></label>
                    ))}
                  </div>
                  <p>Ghi tên từng thành phần cùng tỷ lệ trong văn bản, ví dụ “Phù hợp 40%, cấp bách 25%, phản hồi 20%, giá trị 15%”.</p>
                </fieldset>
                {Object.entries(data.service_clauses || {}).map(([key, label]) => (
                  <details key={key}>
                    <summary>Căn cứ · {label}</summary>
                    <label>Điều khoản<input name={'service_clause_' + key} maxLength={200} /></label>
                    <label>Trích nguyên văn gồm tên điều khoản<textarea name={'service_excerpt_' + key} maxLength={4000} /></label>
                  </details>
                ))}
                <p>Mỗi giá trị phải có trong trích đoạn đáo hạn hoặc điều khoản riêng bên dưới. Ghi danh sách theo mẫu “Hạng thẻ: AAA, AA, A” hoặc “Hạng Platinum: AAA, AA”.</p>
                {Object.entries(data.parameter_metadata).filter(([key]) => !['maturity_days','utilization_threshold'].includes(key)).map(([key, meta]) => (
                  <details key={key}>
                    <summary>Căn cứ · {meta.label_vi}</summary>
                    <label>Điều khoản<input name={'clause_' + key} maxLength={200} /></label>
                    <label>Trích nguyên văn gồm tên điều khoản<textarea name={'excerpt_' + key} maxLength={4000} /></label>
                  </details>
                ))}
              </details>
              <button className="kbm-btn primary" disabled={busy}><Send size={16} />{busy ? 'Đang gửi…' : 'Gửi duyệt'}</button>
            </form>
          )}
          {prov && (
            <div className="mt-3 text-xs">
              <strong>Nguồn tham số đang chạy:</strong>{' '}
              {Object.entries(prov).map(([k, v]) => `${k} (${v === 'KBM_APPROVED' ? 'KBM duyệt' : 'Mặc định POC'})`).join(' · ')}
            </div>
          )}
        </div>
        {source && (
          <aside className="rule-source">
            <h2><FileText size={18} /> Tài liệu gốc · v{source.version_no}</h2>
            <SourceDocDrawer key={source.version_id} docState={source} embedded hub />
          </aside>
        )}
      </div>
      {releases.length > 0 && (
        <div className="rule-history">
          <h2>Luật đã gửi duyệt</h2>
          {releases.map((rule) => (
            <article key={rule.release_id}>
              <RuleDetails rule={rule} />
              <div className="flex gap-2 flex-wrap">
                {rule.basis.version_id && (
                  <button className="kbm-btn" onClick={() => openReview(rule)}>
                    <FileText size={16} /> Đối chiếu tài liệu gốc
                  </button>
                )}
                {data.can_approve && rule.status === 'DRAFT' && rule.maker !== username && rule.basis.version_id && (
                  <button className="kbm-btn primary" disabled={busy} onClick={() => submit(`${path}/${rule.release_id}/approve`)}>
                    Duyệt bộ luật
                  </button>
                )}
                {data.can_approve && rule.status === 'APPROVED' && (
                  <button className="kbm-btn" disabled={busy} onClick={() => revokeRelease(rule.release_id)}>
                    <Ban size={15} /> Thu hồi bộ luật
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}

function RuleDetails({ rule }) {
  const { basis } = rule
  const statusLabel = rule.status === 'DRAFT' ? 'Chờ duyệt' : rule.status === 'REVOKED' ? 'Đã thu hồi' : 'Đã duyệt'
  return (
    <div className="rule-details">
      <strong>{thresholds(rule.parameters)} · {statusLabel}</strong>
      <p>
        {rule.effective_from} → {rule.effective_to || 'Không giới hạn'} · {rule.maker}
        {rule.checker && ` · Duyệt bởi ${rule.checker}`}
        {rule.revoked_by && ` · Thu hồi bởi ${rule.revoked_by} (${rule.revoke_reason || ''})`}
      </p>
      {basis.version_id && <p>{basis.title} · v{basis.version_no}</p>}
      {rule.notice && <p>{rule.notice}</p>}
      {Object.entries(basis.service_evidence || {}).map(([key, item]) => (
        <blockquote key={key}><strong>{{ incident: 'Sự cố đang mở', card: 'Thẻ bị giữ', followup: 'Xác nhận sau sự cố' }[key]} · {item.clause}</strong>{item.excerpt}</blockquote>
      ))}
      {Object.entries(basis.parameter_evidence || {}).map(([key, item]) => (
        <blockquote key={key}><strong>{key} = {String(rule.parameters[key])} · {item.clause}</strong>{item.excerpt}</blockquote>
      ))}
      {basis.excerpt && <blockquote><strong>{basis.clause}</strong>{basis.excerpt}</blockquote>}
      {basis.utilization_excerpt && basis.utilization_excerpt !== basis.excerpt && (
        <blockquote><strong>{basis.utilization_clause}</strong>{basis.utilization_excerpt}</blockquote>
      )}
    </div>
  )
}
