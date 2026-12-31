import React, { useState } from 'react'
import { req } from '../../lib/api'
import { isInternal, matchTerm, usableRoutes } from './shared'
import { Select } from '../VabSelect'

const SCENARIOS = {
  normal: 'Bình thường',
  first: 'Lỗi lần gọi đầu',
  route: 'Mô hình chính bị lỗi',
  timeout: 'Mô hình chính quá thời gian chờ',
  all: 'Mọi mô hình đều lỗi',
}

export default function Playground({ config, policy }) {
  const apps = config.apps || []
  const [appId, setAppId] = useState(apps[0]?.id || '')
  const [scenario, setScenario] = useState('normal')
  const [question, setQuestion] = useState('Tóm tắt hồ sơ CIF 200001, SĐT 0901234567')
  const [secret, setSecret] = useState(false)
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const app = apps.find((a) => a.id === appId) || apps[0]
  const edit = (set) => (value) => {
    set(value)
    setResult(null)
  }

  const run = async (e) => {
    e.preventDefault()
    setBusy(true)
    const stop = (text) => setResult({ ok: false, text })
    try {
      if (policy?.enabled === false) return stop('Dừng: AI Gateway đang tắt.')
      if (!app?.enabled) return stop('Dừng: tính năng đang tắt.')
      const word = matchTerm(question, config.input)
      if (word) return stop(`Dừng: câu hỏi có từ khóa bị chặn “${word}”.`)
      let routes = usableRoutes(app, config)
      if (!routes.length) return stop('Dừng: tính năng chưa có mô hình dùng được.')
      const providerOf = (r) => config.providers.find((p) => p.id === r.providerId)
      const internal = routes.filter((r) => isInternal(providerOf(r)) && providerOf(r).allowedData?.confidential_pii)
      if (secret && internal.length) routes = internal
      const raw = isInternal(providerOf(routes[0]))
      const [preview, steps] = await Promise.all([
        raw
          ? { text: question }
          : req('/gateway/mask-preview', {
              method: 'POST',
              body: JSON.stringify({ text: question, mask: config.mask || [], mask_rules: config.mask_rules || [] }),
            }),
        req('/gateway/playground', {
          method: 'POST',
          body: JSON.stringify({
            enabled: true,
            scenario,
            primary: routes[0].modelCode,
            fallback: routes[1]?.modelCode || policy?.fallback || '',
          }),
        }),
      ])
      const ok = !!steps.at(-1)?.endsWith('200')
      setResult({
        ok,
        text: ok ? `Có câu trả lời sau ${steps.length} lần gọi.` : 'Không mô hình nào trả lời được.',
        sent: preview.text,
        hidden: secret && !internal.length,
        steps,
      })
    } catch (err) {
      stop(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="gwx-two">
      <form className="gwx-card" onSubmit={run}>
        <div className="gwx-fields">
          <label className="gwx-field">
            Tính năng
            <Select value={app?.id || ''} onChange={(e) => edit(setAppId)(e.target.value)}>
              {apps.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </Select>
          </label>
          <label className="gwx-field">
            Tình huống
            <Select value={scenario} onChange={(e) => edit(setScenario)(e.target.value)}>
              {Object.entries(SCENARIOS).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </Select>
          </label>
        </div>
        <label className="gwx-field" style={{ marginTop: 14 }}>
          Câu hỏi
          <textarea rows={3} required maxLength={4000} value={question} onChange={(e) => edit(setQuestion)(e.target.value)} />
        </label>
        <label className="gwx-check" style={{ marginTop: 8 }}>
          <input type="checkbox" checked={secret} onChange={(e) => edit(setSecret)(e.target.checked)} />
          Kèm tài liệu Mật
        </label>
        <button type="submit" className="gwx-btn primary" style={{ marginTop: 12 }} disabled={busy}>
          {busy ? 'Đang chạy…' : 'Chạy thử'}
        </button>
      </form>

      <section className="gwx-card" aria-live="polite">
        {!result ? (
          <p className="muted">Mô phỏng, không gọi mô hình thật và không tốn token.</p>
        ) : (
          <>
            <h3 className={result.ok ? '' : 'bad'}>{result.text}</h3>
            {result.steps && (
              <>
                <h4 style={{ margin: '16px 0 8px' }}>Nội dung gửi đi</h4>
                <div className="gwx-out">{result.sent}</div>
                {result.hidden && (
                  <p className="muted" style={{ marginTop: 8 }}>
                    Tài liệu Mật bị giữ lại vì chưa có máy chủ nội bộ được nhận.
                  </p>
                )}
                <h4 style={{ margin: '16px 0 4px' }}>Các lần gọi</h4>
                {result.steps.map((line) => (
                  <div className={'gwx-line ' + (line.endsWith('200') ? '' : 'bad')} key={line}>
                    <div>{line}</div>
                  </div>
                ))}
              </>
            )}
          </>
        )}
      </section>
    </div>
  )
}
