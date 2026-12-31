import React, { useEffect, useMemo, useState } from 'react'
import { Download } from 'lucide-react'
import { Modal } from '../OverlayPrimitives'
import { num, time } from './shared'
import { Select } from '../VabSelect'

const PAGE = 20
const LIMIT = 500 // the server returns at most this many attempts
const SLOW_MS = 5000
const date = (x) => (x ? new Date(x).toLocaleString('vi-VN') : '—')

const ERRORS = {
  400: 'Yêu cầu không hợp lệ',
  401: 'API Key bị từ chối',
  402: 'Tài khoản hết tiền',
  403: 'API Key không có quyền',
  404: 'Không tìm thấy mô hình',
  429: 'Nhà cung cấp hết hạn mức',
  502: 'Phản hồi không đọc được',
  503: 'Nhà cung cấp quá tải',
  504: 'Quá thời gian chờ',
}
const errorText = (status) => ERRORS[status] || `Lỗi ${status}`

/** One row per request; the last attempt decides the result. */
export function groupRequests(rows) {
  const requests = new Map()
  for (const row of rows) {
    if (!requests.has(row.request_id)) requests.set(row.request_id, [])
    requests.get(row.request_id).push(row)
  }
  return [...requests.values()].map((attempts) => {
    attempts.sort((a, b) => a.attempt - b.attempt)
    const last = attempts[attempts.length - 1]
    const sum = (key) => attempts.reduce((total, x) => total + Number(x[key] || 0), 0)
    const refused = attempts.every((x) => [403, 429].includes(x.status) && !x.latency_ms)
    return {
      ...last,
      attempts,
      tokens: sum('tokens'),
      latency_ms: sum('latency_ms'),
      rerouted: new Set(attempts.map((x) => x.model)).size > 1,
      result: last.status === 200 ? 'ok' : refused ? 'blocked' : 'error',
    }
  })
}

const RESULTS = {
  ok: ['Thành công', (x) => x.result === 'ok'],
  error: ['Lỗi', (x) => x.result === 'error'],
  blocked: ['Bị chặn', (x) => x.result === 'blocked'],
  backup: ['Dùng mô hình dự phòng', (x) => x.rerouted],
  slow: ['Chậm hơn 5 giây', (x) => x.latency_ms > SLOW_MS],
}

const resultText = (x) =>
  x.result === 'ok'
    ? x.rerouted
      ? 'Thành công, dùng dự phòng'
      : 'Thành công'
    : x.result === 'blocked'
      ? `Bị chặn: ${(x.reason || 'theo chính sách').toLowerCase()}`
      : errorText(x.status)

const maskedText = (masked) =>
  Object.entries(masked || {})
    .map(([label, count]) => `${count} ${label.toLowerCase()}`)
    .join(', ')

export default function Logs({ config, resource, filter, setFilter, showToast }) {
  const [page, setPage] = useState(0)
  const [open, setOpen] = useState(null)
  const rows = useMemo(() => groupRequests(Array.isArray(resource.data) ? resource.data : []), [resource.data])
  const nameOf = (id) => config.apps?.find((a) => a.id === id)?.name || id
  const { search = '', result = '', feature = '', model = '' } = filter
  const set = (patch) => setFilter({ ...filter, ...patch })
  useEffect(() => setPage(0), [filter])

  const shown = rows.filter(
    (x) =>
      (!result || RESULTS[result][1](x)) &&
      (!feature || x.feature === feature) &&
      (!model || x.attempts.some((a) => a.model === model)) &&
      (!search || `${x.request_id} ${x.trace_id}`.toLowerCase().includes(search.trim().toLowerCase())),
  )
  const pages = Math.max(1, Math.ceil(shown.length / PAGE))
  const features = [...new Set(rows.map((x) => x.feature))]
  const models = [...new Set(rows.flatMap((x) => x.attempts.map((a) => a.model)))]

  const exportCsv = () => {
    const quote = (v) => `"${String(v ?? '').replaceAll('"', '""')}"`
    const lines = [
      ['Thời gian', 'Tính năng', 'Mô hình', 'Kết quả', 'Số lần gọi', 'Phản hồi (ms)', 'Token', 'Đã che', 'Mã yêu cầu', 'Mã truy vết'],
      ...shown.map((x) => [
        date(x.created_at), nameOf(x.feature), x.model, resultText(x), x.attempts.length, x.latency_ms, x.tokens,
        maskedText(x.masked), x.request_id, x.trace_id,
      ]),
    ]
    const url = URL.createObjectURL(
      new Blob(['\uFEFF' + lines.map((l) => l.map(quote).join(',')).join('\n')], { type: 'text/csv;charset=utf-8;' }),
    )
    const a = document.createElement('a')
    a.href = url
    a.download = 'nhat-ky-ai-gateway.csv'
    a.click()
    URL.revokeObjectURL(url)
    showToast?.(`Đã xuất ${shown.length} yêu cầu`)
  }

  const select = (label, value, key, options) => (
    <Select aria-label={label} value={value} onChange={(e) => set({ [key]: e.target.value })}>
      <option value="">{label}</option>
      {options.map(([v, text]) => (
        <option key={v} value={v}>
          {text}
        </option>
      ))}
    </Select>
  )

  return (
    <section className="gwx-card">
      <div className="gwx-tools">
        <input
          type="search"
          aria-label="Tìm mã yêu cầu"
          placeholder="Tìm mã yêu cầu"
          value={search}
          onChange={(e) => set({ search: e.target.value })}
        />
        {select('Mọi kết quả', result, 'result', Object.entries(RESULTS).map(([k, [text]]) => [k, text]))}
        {select('Mọi tính năng', feature, 'feature', features.map((id) => [id, nameOf(id)]))}
        {select('Mọi mô hình', model, 'model', models.map((m) => [m, m]))}
        <button type="button" className="gwx-btn" disabled={!shown.length} onClick={exportCsv}>
          <Download size={14} /> Xuất CSV
        </button>
      </div>

      <div className="gwx-table wide" style={{ marginTop: 14 }}>
        <table>
          <thead>
            <tr>
              <th>Thời gian</th>
              <th>Tính năng</th>
              <th>Mô hình</th>
              <th>Kết quả</th>
              <th className="num">Phản hồi</th>
              <th className="num">Token</th>
            </tr>
          </thead>
          <tbody>
            {shown.slice(page * PAGE, (page + 1) * PAGE).map((x) => (
              <tr key={x.request_id} className="go" onClick={() => setOpen(x)}>
                <td style={{ whiteSpace: 'nowrap' }}>
                  <button type="button" className="gwx-link" style={{ color: 'inherit', fontWeight: 400 }}>
                    {date(x.created_at)}
                  </button>
                </td>
                <td>{nameOf(x.feature)}</td>
                <td style={{ overflowWrap: 'anywhere' }}>{x.result === 'blocked' ? '—' : x.model}</td>
                <td className={x.result === 'error' ? 'bad' : x.result === 'blocked' ? 'warn' : ''}>{resultText(x)}</td>
                <td className="num">{x.result === 'blocked' ? '—' : time(x.latency_ms)}</td>
                <td className="num">{num(x.tokens)}</td>
              </tr>
            ))}
            {!shown.length && (
              <tr>
                <td colSpan={6} className="muted">
                  {resource.error || (resource.data ? 'Không có yêu cầu phù hợp.' : 'Đang tải…')}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="gwx-row" style={{ marginTop: 12 }}>
        <span className="muted">
          {num(shown.length)} yêu cầu
          {resource.data?.length >= LIMIT ? ` trong ${LIMIT} lần gọi gần nhất` : ''}
        </span>
        {pages > 1 && (
          <div className="gwx-actions">
            <button type="button" className="gwx-btn" disabled={!page} onClick={() => setPage(page - 1)}>
              Trước
            </button>
            <span>
              {page + 1} / {pages}
            </span>
            <button type="button" className="gwx-btn" disabled={page + 1 >= pages} onClick={() => setPage(page + 1)}>
              Sau
            </button>
          </div>
        )}
      </div>

      {open && (
        <Modal open onClose={() => setOpen(null)} title={nameOf(open.feature)} subtitle={date(open.created_at)} maxWidthClass="max-w-lg">
          <div className="gwx" style={{ padding: 18, gap: 0 }}>
            <h4>{resultText(open)}</h4>
            {open.result !== 'blocked' && (
              <div style={{ marginTop: 8 }}>
                {open.attempts.map((a) => (
                  <div className="gwx-line" key={a.attempt}>
                    <div>
                      {a.attempt}. {a.model}
                      <div className={a.status === 200 ? 'muted' : 'bad'}>{a.status === 200 ? 'Đã trả lời' : errorText(a.status)}</div>
                    </div>
                    <span className="muted">{time(a.latency_ms)}</span>
                  </div>
                ))}
              </div>
            )}
            {[
              ['Đã che trước khi gửi', open.result === 'blocked' ? 'Không gửi đi' : maskedText(open.masked) || 'Không có gì cần che'],
              ['Token', num(open.tokens)],
              ['Mã yêu cầu', open.request_id],
              ['Mã truy vết', open.trace_id || '—'],
            ].map(([label, value]) => (
              <div className="gwx-line" key={label} style={{ borderTop: '1px solid var(--vab-divider)' }}>
                <span className="muted" style={{ flexShrink: 0 }}>{label}</span>
                <div style={{ textAlign: 'right', overflowWrap: 'anywhere' }}>{value}</div>
              </div>
            ))}
          </div>
        </Modal>
      )}
    </section>
  )
}
