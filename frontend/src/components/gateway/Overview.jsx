import React from 'react'
import { ChevronRight } from 'lucide-react'
import { num, percent, providerState, time, usableRoutes } from './shared'

function problems({ config, policy, metrics, month }) {
  const list = []
  const features = (config.apps || []).filter((a) => a.enabled)
  if (policy?.enabled === false) list.push({ bad: true, text: 'AI Gateway đang tắt, mọi tính năng AI ngừng hoạt động.' })
  for (const app of features)
    if (!usableRoutes(app, config).length)
      list.push({ bad: true, text: `${app.name} chưa có mô hình dùng được.`, tab: 2, target: app.id })
  for (const p of (config.providers || []).filter((p) => p.enabled && providerState(p).tone === 'bad'))
    list.push({ bad: true, text: `${p.name}: ${providerState(p).text.toLowerCase()}.`, tab: 3, target: p.id })
  const answered = metrics.successes + metrics.errors
  if (metrics.errors > 2 && metrics.errors / answered > 0.1)
    list.push({ bad: true, text: `${percent(metrics.errors, answered)} yêu cầu bị lỗi trong kỳ.`, tab: 1, target: 'error' })
  if (config.token_budget > 0 && month?.tokens >= 0.8 * config.token_budget)
    list.push({ text: `Đã dùng ${percent(month.tokens, config.token_budget)} hạn mức token tháng.`, tab: 4 })
  const single = features.filter((a) => usableRoutes(a, config).length === 1)
  if (single.length)
    list.push({
      text: `Chưa có mô hình dự phòng: ${single.map((a) => a.name).join(', ')}.`,
      tab: 2,
      target: single[0].id,
    })
  return list
}

export default function Overview({ config, policy, metrics: resource, month, openLogs, go }) {
  const metrics = resource.data
  if (!metrics)
    return <div className="gwx-card muted">{resource.error || 'Đang tải…'}</div>
  const nameOf = (id) => config.apps?.find((a) => a.id === id)?.name || id
  const todo = problems({ config, policy, metrics, month })
  const answered = (metrics.successes || 0) + (metrics.errors || 0)
  const kpis = [
    ['Yêu cầu', num(metrics.requests), metrics.blocked ? `${num(metrics.blocked)} bị chặn` : ''],
    ['Thành công', percent(metrics.successes, answered), metrics.errors ? `${num(metrics.errors)} lỗi` : ''],
    ['Phản hồi trung bình', metrics.latency_ms ? time(metrics.latency_ms) : '—', ''],
    ['Token', num(metrics.tokens), metrics.rerouted ? `${num(metrics.rerouted)} lần dùng dự phòng` : ''],
  ]
  return (
    <>
      <section className="gwx-card">
        {!todo.length ? (
          <h3>AI đang hoạt động bình thường</h3>
        ) : (
          <>
            <h3 style={{ marginBottom: 6 }}>Cần xem</h3>
            {todo.map((x) => (
              <div className="gwx-line" key={x.text}>
                <div className={x.bad ? 'bad' : ''}>{x.text}</div>
                {x.tab !== undefined && (
                  <button type="button" className="gwx-link" onClick={() => (x.tab === 1 ? openLogs({ result: x.target }) : go(x.tab, x.target))}>
                    Mở
                  </button>
                )}
              </div>
            ))}
          </>
        )}
      </section>

      <section className="gwx-card gwx-kpis">
        {kpis.map(([label, value, note]) => (
          <div key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
            <span>{note}</span>
          </div>
        ))}
      </section>

      <section className="gwx-card">
        <h3 style={{ marginBottom: 8 }}>Theo tính năng</h3>
        <div className="gwx-table">
          <table>
            <thead>
              <tr>
                <th>Tính năng</th>
                <th className="num">Yêu cầu</th>
                <th className="num">Thành công</th>
                <th className="num">Lỗi</th>
                <th className="num">Bị chặn</th>
                <th className="num">Phản hồi</th>
                <th className="num">Token</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {(metrics.by_feature || []).map((f) => (
                <tr key={f.feature} className="go" onClick={() => openLogs({ feature: f.feature })}>
                  <td>
                    <button type="button" className="gwx-link" style={{ color: 'inherit' }}>
                      {nameOf(f.feature)}
                    </button>
                  </td>
                  <td className="num">{num(f.requests)}</td>
                  <td className="num">{percent(f.successes, f.successes + f.errors)}</td>
                  <td className={'num ' + (f.errors ? 'bad' : '')}>{num(f.errors)}</td>
                  <td className="num">{num(f.blocked)}</td>
                  <td className="num">{f.latency_ms ? time(f.latency_ms) : '—'}</td>
                  <td className="num">{num(f.tokens)}</td>
                  <td className="num">
                    <ChevronRight size={14} className="inline" />
                  </td>
                </tr>
              ))}
              {!metrics.by_feature?.length && (
                <tr>
                  <td colSpan={8} className="muted">
                    Chưa có yêu cầu nào.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {metrics.by_model?.length > 0 && (
        <section className="gwx-card">
          <h3 style={{ marginBottom: 8 }}>Theo mô hình</h3>
          <div className="gwx-table">
            <table>
              <thead>
                <tr>
                  <th>Mô hình</th>
                  <th className="num">Lần gọi</th>
                  <th className="num">Thành công</th>
                  <th className="num">Token</th>
                </tr>
              </thead>
              <tbody>
                {metrics.by_model.map((m) => (
                  <tr key={m.model}>
                    <td style={{ overflowWrap: 'anywhere' }}>{m.model}</td>
                    <td className="num">{num(m.calls)}</td>
                    <td className="num">{percent(m.successes, m.calls)}</td>
                    <td className="num">{num(m.tokens)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  )
}
