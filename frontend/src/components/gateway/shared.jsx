import React, { useCallback, useEffect, useRef, useState } from 'react'
import { req } from '../../lib/api'
import './gateway.css'

export const num = (n) => Number(n || 0).toLocaleString('vi-VN')
export const time = (ms) =>
  ms >= 1000 ? `${(ms / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} giây` : `${num(ms)} ms`
export const percent = (part, total) =>
  total ? `${((100 * part) / total).toLocaleString('vi-VN', { maximumFractionDigits: 1 })}%` : '—'

export function Switch({ checked, label, ...rest }) {
  return <button type="button" role="switch" aria-checked={!!checked} aria-label={label} {...rest} />
}

/** Load a path; keeps the old data on screen while reloading. */
export function useApi(path) {
  const [state, setState] = useState({ data: null, error: '' })
  const latest = useRef(0)
  const reload = useCallback(async () => {
    const id = ++latest.current
    try {
      const data = await req(path)
      if (id === latest.current) setState({ data, error: '' })
    } catch (err) {
      if (id === latest.current) setState((old) => ({ data: old.data, error: err.message }))
    }
  }, [path])
  useEffect(() => {
    setState({ data: null, error: '' })
    reload()
    return () => {
      latest.current += 1
    }
  }, [reload])
  return { ...state, reload }
}

export const enabledModels = (p) => (p.models || []).filter((m) => m.enabled !== false)

export function providerState(p) {
  if (!p.key_configured) return { text: 'Chưa có API Key', tone: 'muted' }
  if (!p.enabled) return { text: 'Đang tắt', tone: 'muted' }
  if (p.down) return { text: 'Đang giả lập lỗi', tone: 'bad' }
  if (!enabledModels(p).length) return { text: 'Chưa chọn mô hình', tone: 'warn' }
  if (p.lastChecked && !p.lastOk) return { text: 'Kết nối lỗi', tone: 'bad', usable: true }
  return { text: 'Sẵn sàng', tone: 'muted', usable: true }
}

/** Every model that can be picked right now, as { key, providerId, modelCode, modelDisplay, label } */
export const modelOptions = (config) =>
  (config.providers || [])
    .filter((p) => providerState(p).usable)
    .flatMap((p) =>
      enabledModels(p).map((m) => ({
        key: `${p.id}::${m.code}`,
        providerId: p.id,
        modelCode: m.code,
        modelDisplay: m.display || m.code,
        label: `${m.display || m.code} (${p.name})`,
      })),
    )

export const routeKey = (r) => `${r.providerId}::${r.modelCode}`

/** What a feature sends out; same split as the server. */
export const dataKind = (app) => (app.id === 'knowledge' ? 'public_kb' : 'masked_c360')

/** Routes the server would really use for this feature, in order. */
export const usableRoutes = (app, config) =>
  (app.routeChain || []).filter((r) => {
    const p = (config.providers || []).find((x) => x.id === r.providerId)
    return (
      r.enabled !== false &&
      p?.key_configured &&
      p.enabled &&
      !p.down &&
      p.allowedData?.[dataKind(app)] !== false &&
      !(p.models || []).some((m) => m.code === r.modelCode && m.enabled === false)
    )
  })

export const featuresUsing = (config, providerId, modelCode) =>
  (config.apps || []).filter((a) =>
    (a.routeChain || []).some(
      (r) => r.enabled !== false && r.providerId === providerId && (!modelCode || r.modelCode === modelCode),
    ),
  )

export const isInternal = (p) => p.hosting === 'On-Premise'

/** Same matching as the server: terms split by comma or line, ignoring case. */
export const matchTerm = (text, raw) =>
  String(raw || '')
    .split(/[\n,]+/)
    .map((t) => t.trim())
    .filter(Boolean)
    .find((t) => text.toLowerCase().includes(t.toLowerCase()))
