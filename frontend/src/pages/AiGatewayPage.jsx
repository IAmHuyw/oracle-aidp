import GatewayOverview, { classifyCalls, filters } from '../components/GatewayOverview'
import {
  GwAppsPanel,
  GwPolicyPanel,
  GwProvidersPanel,
  gwMatchTerm,
  maskPiiText,
} from '../components/GatewayPanels'
import React, { useEffect, useMemo, useState } from 'react'
import { Download, FlaskConical, SlidersHorizontal } from 'lucide-react'
import { Panel, Table, Tabs, useResource, date } from '../components/Operations'
import { Modal } from '../components/OverlayPrimitives'
import { req } from '../lib/api'

const fmtNum = (n) => Number(n || 0).toLocaleString('vi-VN')
const fmtLatency = (ms) =>
  ms >= 1000 ? (ms / 1000).toFixed(2).replace('.', ',') + ' giây' : fmtNum(Math.round(ms)) + ' ms'

function PlaygroundWorkspace({ hub, policyData, models }) {
  const [demoApp, setDemoApp] = useState(hub.apps?.[0]?.id || 'agent')
  const [question, setQuestion] = useState('Tóm tắt hồ sơ CIF 200001, email khachhang@vietabank.com.vn, SĐT 0901234567')
  const [scenario, pick] = useState('normal')
  const [agentId, chooseAgent] = useState('')
  const catalog = useResource(demoApp === 'agent' ? '/agent/catalog' : null)
  const agent = catalog.data?.agents?.find((a) => (a.agent_id || a.id) === agentId)
  const [secret, setSecret] = useState(false)
  const [enabled, setEnabled] = useState(policyData?.enabled ?? true)
  const [fallback, setFallback] = useState(policyData?.fallback || '')
  const [result, setResult] = useState(null)
  const [running, setRunning] = useState(false)

  useEffect(() => {
    if (!policyData) return
    setEnabled(policyData.enabled ?? true)
    setFallback(policyData.fallback || '')
  }, [policyData?.enabled, policyData?.fallback])

  const assigned = demoApp === 'agent' && agentId && hub.apps?.find((a) => a.agentIds?.includes(agentId))
  const selectedApp = assigned || hub.apps?.find((a) => a.id === demoApp) || hub.apps?.[0]
  const allowedProviderIds = new Set(
    (selectedApp?.routeChain || []).filter((rc) => rc.enabled).map((rc) => rc.providerId),
  )

  const providerVerdicts = (hub.providers || []).map((p) => {
    const reason = !p.supported_driver
      ? 'Chưa hỗ trợ kết nối'
      : !p.key_configured
        ? 'Chưa có API Key'
        : !enabled
          ? 'Gateway đang tắt'
          : !selectedApp?.enabled
            ? 'Tính năng đang tắt'
            : !allowedProviderIds.has(p.id)
              ? 'Ngoài phạm vi tính năng'
              : p.allowedData?.[selectedApp?.id === 'knowledge' ? 'public_kb' : 'masked_c360'] === false
                ? 'Không được nhận loại dữ liệu này'
              : secret && !(p.hosting === 'On-Premise' && p.allowedData?.confidential_pii)
                ? 'Loại do dữ liệu mật'
                : !p.enabled
                  ? 'Đã tắt'
                  : p.down
                    ? 'Mô phỏng lỗi 503'
                    : 'Được phép'
    return { provider: p, reason, allowed: reason === 'Được phép' }
  })

  const runSimulation = async (e) => {
    e.preventDefault()
    setRunning(true)
    try {
      const blockedInput = gwMatchTerm(question, hub.input)
      const maskedText = maskPiiText(question, hub.mask || [])
      const routes = (selectedApp?.routeChain || []).filter(
        (rc) => rc.enabled && providerVerdicts.some((v) => v.allowed && v.provider.id === rc.providerId),
      )
      const activeRoute = providerVerdicts.find((v) => v.provider.id === routes[0]?.providerId)
      if (
        !selectedApp?.enabled ||
        (demoApp === 'agent' && !hub.apps.find((a) => a.id === 'agent')?.enabled)
      ) {
        setResult({ status: 'BLOCKED', verdict: 'Tính năng đang tắt', maskedText, steps: [] })
        return
      }
      if (blockedInput) {
        setResult({
          status: 'BLOCKED',
          verdict: `Bị chặn bởi Guardrails (từ khóa “${blockedInput}”)`,
          maskedText,
          chosenProvider: null,
          steps: [],
        })
        return
      }
      if (!activeRoute) {
        setResult({
          status: 'BLOCKED',
          verdict: secret
            ? 'Nội dung mật được giữ lại, không gửi đi: chưa có tuyến On-Premise khả dụng'
            : 'Bị chặn: Không có tuyến mô hình nào được phép',
          maskedText,
          chosenProvider: null,
          steps: [],
        })
        return
      }
      const steps = await req('/gateway/playground', {
        method: 'POST',
        body: JSON.stringify({
          enabled,
          scenario,
          primary: routes[0]?.modelCode || agent?.model_name || activeRoute.provider.name,
          fallback: routes.find((rc) => rc.modelCode === fallback)?.modelCode || routes[1]?.modelCode || '',
        }),
      })
      setResult({
        status: steps.at(-1)?.endsWith('200') ? 'OK' : 'ERROR',
        verdict:
          (agent ? agent.name + ' · ' : '') +
          (steps.at(-1)?.endsWith('200')
            ? 'Thành công sau ' + steps.length + ' lần gọi'
            : 'Không có tuyến thành công'),
        maskedText,
        chosenProvider: activeRoute.provider.name,
        steps: Array.isArray(steps) ? steps : [],
      })
    } catch (err) {
      setResult({
        status: 'ERROR',
        verdict: err.message,
        maskedText: question,
        chosenProvider: null,
        steps: [],
      })
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="gw-play-grid p-4">
      <form className="gw-card space-y-4" onSubmit={runSimulation}>
        <header>
          <h3>Gửi yêu cầu mẫu</h3>
        </header>
        <div className="grid sm:grid-cols-2 gap-3 text-xs">
          <label className="grid gap-1.5 font-semibold">
            Tính năng AI {assigned && <span>Áp dụng {assigned.name}</span>}
            <select
              value={demoApp}
              onChange={(e) => {
                setDemoApp(e.target.value)
                chooseAgent('')
                setResult(null)
              }}
            >
              {(hub.apps || []).map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
          </label>
          {demoApp === 'agent' && (
            <label className="grid gap-1.5 font-semibold">
              Agent
              <select
                value={agentId}
                onChange={(e) => {
                  chooseAgent(e.target.value)
                  setResult(null)
                }}
              >
                <option value="">Theo cấu hình tính năng</option>
                {catalog.data?.agents?.map((a) => (
                  <option key={a.agent_id || a.id} value={a.agent_id || a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label className="grid gap-1.5 font-semibold">
            Tình huống
            <select
              value={scenario}
              onChange={(e) => {
                pick(e.target.value)
                setResult(null)
              }}
            >
              {Object.entries({
                normal: 'Bình thường',
                first: 'Lỗi lần đầu',
                route: 'Lỗi tuyến đầu tiên',
                timeout: 'Quá thời gian chờ',
                all: 'Tất cả tuyến đều lỗi',
              }).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label className="grid gap-1.5 font-semibold">
            Model dự phòng
            <select
              value={fallback}
              onChange={(e) => {
                setFallback(e.target.value)
                setResult(null)
              }}
            >
              <option value="">Theo thứ tự tuyến</option>
              {(models || [])
                .filter((m) =>
                  selectedApp?.routeChain?.some(
                    (rc) =>
                      rc.enabled &&
                      rc.modelCode === m &&
                      providerVerdicts.some((v) => v.allowed && v.provider.id === rc.providerId),
                  ),
                )
                .map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
            </select>
          </label>
        </div>

        <label className="grid gap-1.5 font-semibold text-xs">
          Nội dung câu hỏi mẫu
          <textarea
            rows={3}
            value={question}
            onChange={(e) => {
              setQuestion(e.target.value)
              setResult(null)
            }}
          />
        </label>

        <div className="flex flex-col gap-2.5 text-xs">
          <div className="flex items-center justify-between gap-3">
            <span>
              <strong>Chứa dữ liệu Mật (Confidential)</strong>
              <small className="block ops-muted">Chỉ định tuyến qua hạ tầng On-Premise.</small>
            </span>
            <button
              type="button"
              role="switch"
              aria-checked={secret}
              onClick={() => {
                setSecret((v) => !v)
                setResult(null)
              }}
            />
          </div>
          <div className="flex items-center justify-between gap-3">
            <strong>Mô phỏng Gateway đang bật</strong>
            <button
              type="button"
              role="switch"
              aria-checked={enabled}
              onClick={() => {
                setEnabled((v) => !v)
                setResult(null)
              }}
            />
          </div>
        </div>

        <button type="submit" className="save" disabled={running}>
          <FlaskConical size={15} />
          {running ? 'Đang mô phỏng…' : 'Chạy thử'}
        </button>
      </form>

      <div className="gw-card space-y-3">
        <header>
          <h3>Chi tiết xử lý</h3>
          {result && (
            <span className={'gw-badge ' + (result.status === 'OK' ? 'ok' : 'err')}>
              {result.status === 'OK' ? 'Thành công' : 'Bị chặn / Lỗi'}
            </span>
          )}
        </header>
        <details open className="text-xs">
          <summary className="cursor-pointer font-semibold" style={{ color: 'var(--vab-primary)' }}>
            Tuyến theo cấu hình đã lưu
          </summary>
          <div className="mt-2 space-y-1.5">
            {providerVerdicts.map(({ provider, reason, allowed }) => (
              <div key={provider.id} className="ops-line" style={{ padding: '8px 0' }}>
                <div>
                  <strong>{provider.name}</strong>
                  <small className="block ops-muted">{provider.hosting}</small>
                </div>
                <span className={'gw-badge ' + (allowed ? 'ok' : 'muted')}>{reason}</span>
              </div>
            ))}
          </div>
        </details>

        {!result ? (
          <div className="ops-empty">
            <FlaskConical size={26} />
            <p>
              Nhập câu hỏi mẫu và bấm “Chạy thử” để kiểm tra lọc từ khóa, che PII, điều phối dữ liệu Mật và
              chuyển tuyến dự phòng.
            </p>
          </div>
        ) : (
          <div className="space-y-3 text-xs">
            <div
              className="p-3 rounded-xl border font-semibold"
              style={{
                borderColor: 'var(--vab-card-border)',
                background: result.status === 'OK' ? 'var(--vab-success-bg)' : 'var(--vab-error-bg)',
                color: result.status === 'OK' ? 'var(--vab-success-dark)' : 'var(--vab-error-dark)',
              }}
            >
              {result.verdict}
            </div>
            <div>
              <strong className="block mb-1">Nội dung gửi đi sau khi áp dụng PII Masking:</strong>
              <div
                className="p-3 rounded-xl border whitespace-pre-wrap break-words"
                style={{ borderColor: 'var(--vab-divider)', background: 'var(--vab-warm-bg)' }}
              >
                {result.maskedText}
              </div>
            </div>
            {result.steps.length > 0 && (
              <div className="space-y-1.5">
                <strong className="block">Chi tiết các lần gọi mô phỏng</strong>
                {result.steps.map((line, i) => {
                  const isOk = line.includes('200')
                  return (
                    <div
                      key={i}
                      className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg border"
                      style={{ borderColor: 'var(--vab-divider)', background: 'var(--vab-warm-bg)' }}
                    >
                      <span className="font-mono font-semibold">{line}</span>
                      <span className={'gw-badge ' + (isOk ? 'ok' : 'err')}>
                        {isOk ? 'Thành công' : i === result.steps.length - 1 ? 'Thất bại' : 'Thử lại'}
                      </span>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

export default function AiGatewayPage({ initialSection = null, onSectionHandled, showToast }) {
  const [tab, set] = useState(0)
  const [policySubTab, setPolicySubTab] = useState('budget')
  const [hours, time] = useState(24)
  const [feature, filter] = useState('')
  const [modelFilter, setModelFilter] = useState('')
  const [status, choose] = useState('')
  const [id, search] = useState('')
  const [condition, limit] = useState('')
  const [advOpen, setAdvOpen] = useState(false)
  const [detailLog, setDetailLog] = useState(null)
  const [confirmSave, setConfirmSave] = useState(false)

  const policy = useResource('/gateway/policies')
  const configRes = useResource('/gateway/config')
  const metricsRes = useResource(
    tab === 0 || tab === 4 ? '/gateway/metrics?hours=' + (tab === 4 ? 0 : hours) : null,
  )
  const logs = useResource('/gateway/logs?hours=' + (tab === 4 ? 0 : hours))
  const models = useResource('/gateway/providers')

  const [hubDraft, setHubDraft] = useState(null)
  const [policyDraft, setPolicyDraft] = useState(null)
  const [savingAll, setSavingAll] = useState(false)

  const savedHub = configRes.data || {
    token_budget: 5000000,
    rpm: 60,
    retry: 2,
    timeout: 35,
    cache: false,
    input: '',
    output: '',
    mask: [false, false, false, false, false],
    limits: {},
    providers: [],
    apps: [],
  }

  useEffect(() => {
    if (configRes.data && !hubDraft) {
      setHubDraft(structuredClone(configRes.data))
    }
  }, [configRes.data])

  useEffect(() => {
    if (policy.data && !policyDraft) {
      setPolicyDraft({ ...policy.data })
    }
  }, [policy.data])

  const effectiveHub = hubDraft || savedHub

  useEffect(() => {
    if (initialSection === 'guard') {
      set(4)
      setPolicySubTab('guard')
      onSectionHandled?.()
    } else if (initialSection === 'budget') {
      set(4)
      setPolicySubTab('budget')
      onSectionHandled?.()
    }
  }, [initialSection])

  const allLogsClassified = useMemo(
    () => classifyCalls(Array.isArray(logs.data) ? logs.data : []),
    [logs.data],
  )
  const filteredLogRows = useMemo(() => {
    const qLower = id.trim().toLowerCase()
    return allLogsClassified.filter((x) => {
      if (feature && x.feature !== feature) return false
      if (status && Number(status) !== x.status) return false
      if (condition === 'Thành công' && x.status !== 200) return false
      if (condition && condition !== 'Thành công' && filters[condition] && !filters[condition](x))
        return false
      if (modelFilter && x.model !== modelFilter) return false
      if (qLower) {
        const hay =
          `${x.request_id || ''} ${x.trace_id || ''} ${x.feature || ''} ${x.model || ''}`.toLowerCase()
        if (!hay.includes(qLower)) return false
      }
      return true
    })
  }, [allLogsClassified, feature, condition, modelFilter, id, status])

  const effectivePolicy = policyDraft || policy.data || { enabled: true, fallback: '', price_per_million: 0 }
  const providersDirty = Boolean(
    configRes.data &&
      hubDraft &&
      JSON.stringify(effectiveHub.providers) !== JSON.stringify(savedHub.providers),
  )
  const appsDirty = Boolean(
    configRes.data && hubDraft && JSON.stringify(effectiveHub.apps) !== JSON.stringify(savedHub.apps),
  )
  const policyHubDirty = Boolean(
    configRes.data &&
      hubDraft &&
      (Number(effectiveHub.token_budget ?? 0) !== Number(savedHub.token_budget ?? 0) ||
        effectiveHub.rpm !== savedHub.rpm ||
        effectiveHub.retry !== savedHub.retry ||
        effectiveHub.timeout !== savedHub.timeout ||
        effectiveHub.input !== savedHub.input ||
        effectiveHub.output !== savedHub.output ||
        JSON.stringify(effectiveHub.mask) !== JSON.stringify(savedHub.mask) ||
        JSON.stringify(effectiveHub.limits) !== JSON.stringify(savedHub.limits)),
  )
  const hubDirty = Boolean(
    configRes.data && hubDraft && JSON.stringify(hubDraft) !== JSON.stringify(configRes.data),
  )
  const policyDirty = policy.data && JSON.stringify(effectivePolicy) !== JSON.stringify(policy.data)
  const policyTabDirty = policyHubDirty || Boolean(policyDirty)
  const isDirty = hubDirty || Boolean(policyDirty)
  const dirtyTabs = [
    appsDirty && 'Tính năng',
    providersDirty && 'Nhà cung cấp',
    policyTabDirty && 'Chính sách',
  ].filter(Boolean)

  const changeSummary = useMemo(() => {
    const list = []
    if (policy.data) {
      if (effectivePolicy.enabled !== policy.data.enabled) {
        list.push(
          `Trạng thái Gateway: ${policy.data.enabled ? 'Bật' : 'Tắt'} → ${effectivePolicy.enabled ? 'Bật' : 'Tắt'}`,
        )
      }
      if ((effectivePolicy.fallback || '') !== (policy.data.fallback || '')) {
        list.push(
          `Model dự phòng: ${policy.data.fallback || 'Mặc định'} → ${effectivePolicy.fallback || 'Mặc định'}`,
        )
      }
    }
    if (hubDirty) {
      if (Number(effectiveHub.token_budget ?? 0) !== Number(savedHub.token_budget ?? 0)) {
        const fmtLim = (v) => (Number(v) > 0 ? `${fmtNum(v)} token` : 'Không giới hạn')
        list.push(
          `Hạn mức token tháng: ${fmtLim(savedHub.token_budget)} → ${fmtLim(effectiveHub.token_budget)}`,
        )
      }
      if (effectiveHub.rpm !== savedHub.rpm) list.push(`Hạn mức RPM: ${savedHub.rpm} → ${effectiveHub.rpm}`)
      if (JSON.stringify(effectiveHub.providers) !== JSON.stringify(savedHub.providers))
        list.push('Cập nhật cấu hình nhà cung cấp')
      if (JSON.stringify(effectiveHub.apps) !== JSON.stringify(savedHub.apps))
        list.push('Cập nhật cấu hình tính năng & thứ tự ưu tiên')
      if (
        JSON.stringify(effectiveHub.mask) !== JSON.stringify(savedHub.mask) ||
        effectiveHub.input !== savedHub.input ||
        effectiveHub.output !== savedHub.output
      ) {
        list.push('Cập nhật quy tắc chặn từ khóa & che dữ liệu PII')
      }
      if (JSON.stringify(effectiveHub.limits) !== JSON.stringify(savedHub.limits))
        list.push('Cập nhật hạn mức theo đối tượng')
      if (!list.length) list.push('Cập nhật tham số AI Gateway')
    }
    return list
  }, [effectivePolicy, policy.data, hubDirty, effectiveHub, savedHub])

  const requestSave = () => {
    if (!isDirty) {
      showToast?.('Chưa có thay đổi để lưu.')
      return
    }
    setConfirmSave(true)
  }

  const commitSave = async () => {
    setConfirmSave(false)
    setSavingAll(true)
    try {
      if (policyDirty) {
        const ok = await policy.act('/gateway/policies', 'PUT', effectivePolicy)
        if (!ok) return false
      }
      if (hubDirty) {
        const ok = await configRes.act('/gateway/config', 'PUT', effectiveHub)
        if (!ok) return false
        setHubDraft(null)
        models.reload()
      }
      showToast?.('Đã lưu cấu hình AI Gateway')
      return true
    } finally {
      setSavingAll(false)
    }
  }

  const undoChanges = () => {
    if (configRes.data) setHubDraft(structuredClone(configRes.data))
    if (policy.data) setPolicyDraft({ ...policy.data })
  }

  const inspect = (x, feat = '') => {
    search('')
    filter(feat)
    setModelFilter('')
    choose('')
    limit(x)
    set(1)
  }

  const resetLogFilters = () => {
    search('')
    filter('')
    setModelFilter('')
    choose('')
    limit('')
  }

  const hasLogFilter = Boolean(id || feature || modelFilter || status || condition)
  const modelOpts = useMemo(
    () => [...new Set([...(models.data || []), ...allLogsClassified.map((x) => x.model)].filter(Boolean))],
    [models.data, allLogsClassified],
  )
  const logStats = useMemo(() => {
    const total = filteredLogRows.length
    const ok = filteredLogRows.filter((x) => x.status === 200).length
    const blocked = filteredLogRows.filter((x) => x.status === 403).length
    const err = filteredLogRows.filter((x) => x.status >= 400 && x.status !== 403).length
    const fb = filteredLogRows.filter((x) => x.rerouted).length
    const tokens = filteredLogRows.reduce((s, x) => s + (x.tokens || 0), 0)
    const avgMs = total ? filteredLogRows.reduce((s, x) => s + (x.latency_ms || 0), 0) / total : 0
    return { total, ok, blocked, err, fb, tokens, avgMs }
  }, [filteredLogRows])

  const exportCsv = () => {
    if (!filteredLogRows.length) return
    const header = [
      'Thời gian',
      'Mã yêu cầu',
      'Trace ID',
      'Tính năng',
      'Model',
      'Lần thử',
      'HTTP',
      'Chuyển tuyến',
      'Độ trễ (ms)',
      'Token',
    ]
    const esc = (v) => `"${String(v ?? '').replaceAll('"', '""')}"`
    const body = filteredLogRows.map((x) => [
      date(x.created_at),
      x.request_id,
      x.trace_id,
      x.feature,
      x.model,
      x.attempt,
      x.status,
      x.rerouted ? 'Có' : 'Không',
      x.latency_ms,
      x.tokens,
    ])
    const csv = '\uFEFF' + [header, ...body].map((row) => row.map(esc).join(',')).join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `vietabank-ai-gateway-logs-${hours}h.csv`
    a.click()
    URL.revokeObjectURL(url)
    showToast?.(`Đã xuất ${filteredLogRows.length} bản ghi nhật ký ra CSV`)
  }

  const reloadAll = () => {
    configRes.reload()
    setHubDraft(null)
    metricsRes.reload()
    logs.reload()
    policy.reload()
    models.reload()
  }

  return (
    <>
      <div className="v4-bar">
        <Tabs
          labels={['Tổng quan', 'Nhật ký', 'Tính năng', 'Nhà cung cấp', 'Chính sách', 'Playground']}
          value={tab}
          onChange={set}
        />
        <div className="flex items-center gap-2">
          {tab <= 2 && (
            <select
              aria-label="Khoảng thời gian"
              onChange={(e) => time(Number(e.target.value))}
              value={hours}
            >
              <option value={1}>1 giờ qua</option>
              <option value={24}>24 giờ qua</option>
              <option value={168}>7 ngày qua</option>
            </select>
          )}
          {policy.data && (
            <span className={'ops-dot ' + (policy.data.enabled ? 'good' : 'bad')}>
              Gateway {policy.data.enabled ? 'bật' : 'tạm dừng'}
            </span>
          )}
        </div>
      </div>

      {tab === 0 && (
        <GatewayOverview
          logs={logs}
          metrics={metricsRes}
          models={models}
          policy={policy}
          hub={savedHub}
          go={set}
          goGuard={() => {
            setPolicySubTab('guard')
            set(4)
          }}
          inspect={inspect}
        />
      )}

      {tab === 1 && (
        <div className="gw-panel-stack">
          <div className="gw-bar">
            <div className="gw-bar-row" role="group" aria-label="Lọc nhanh nhật ký">
              {[
                ['', 'Tất cả', allLogsClassified.length],
                ['Thành công', 'Thành công', allLogsClassified.filter((x) => x.status === 200).length],
                ['Bị chặn', 'Bị chặn', allLogsClassified.filter(filters['Bị chặn']).length],
                ['Lỗi kỹ thuật', 'Lỗi kỹ thuật', allLogsClassified.filter(filters['Lỗi kỹ thuật']).length],
                ['Chuyển tuyến', 'Chuyển tuyến', allLogsClassified.filter(filters['Chuyển tuyến']).length],
                ['Chậm > 5 giây', '> 5 giây', allLogsClassified.filter(filters['Chậm > 5 giây']).length],
              ].map(([key, label, count]) => (
                <button
                  key={label}
                  type="button"
                  className="gw-pill-btn"
                  aria-pressed={condition === key}
                  onClick={() => limit(key)}
                >
                  {label} · {count}
                </button>
              ))}
            </div>
            <div className="gw-bar-row">
              <input
                type="search"
                aria-label="Tìm kiếm nhật ký"
                placeholder="Tìm mã yêu cầu, trace, tính năng, mô hình…"
                value={id}
                onChange={(e) => search(e.target.value)}
                className="flex-1 min-w-[220px] px-3 py-1.5 rounded-lg border text-xs"
                style={{
                  borderColor: 'var(--vab-card-border)',
                  background: 'var(--vab-card-bg)',
                  color: 'var(--vab-text-heading)',
                }}
              />
              <button
                type="button"
                className="gw-pill-btn"
                aria-expanded={advOpen}
                onClick={() => setAdvOpen((v) => !v)}
              >
                <SlidersHorizontal size={13} />
                {advOpen ? 'Thu gọn bộ lọc' : 'Bộ lọc nâng cao'}
              </button>
              <button
                type="button"
                className="gw-pill-btn"
                disabled={!filteredLogRows.length}
                onClick={exportCsv}
              >
                <Download size={13} /> Xuất CSV
              </button>
            </div>
            {advOpen && (
              <div className="gw-bar-row pt-1 border-t" style={{ borderColor: 'var(--vab-divider)' }}>
                <select
                  aria-label="Lọc theo tính năng"
                  value={feature}
                  onChange={(e) => filter(e.target.value)}
                  className="px-2.5 py-1.5 rounded-lg border text-xs"
                  style={{ borderColor: 'var(--vab-card-border)', background: 'var(--vab-card-bg)' }}
                >
                  <option value="">Mọi tính năng</option>
                  {(savedHub.apps || []).map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.name} ({f.id})
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Lọc theo mô hình"
                  value={modelFilter}
                  onChange={(e) => setModelFilter(e.target.value)}
                  className="px-2.5 py-1.5 rounded-lg border text-xs"
                  style={{ borderColor: 'var(--vab-card-border)', background: 'var(--vab-card-bg)' }}
                >
                  <option value="">Mọi mô hình</option>
                  {modelOpts.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  aria-label="Mã HTTP"
                  placeholder="Mã HTTP (200, 403, 503)"
                  value={status}
                  onChange={(e) => choose(e.target.value)}
                  className="w-44 px-2.5 py-1.5 rounded-lg border text-xs"
                  style={{ borderColor: 'var(--vab-card-border)', background: 'var(--vab-card-bg)' }}
                />
              </div>
            )}
            {hasLogFilter && (
              <div className="gw-bar-row">
                {condition && (
                  <span className="gw-chip">
                    Kết quả: {condition}
                    <button type="button" onClick={() => limit('')}>
                      ×
                    </button>
                  </span>
                )}
                {feature && (
                  <span className="gw-chip">
                    Tính năng: {feature}
                    <button type="button" onClick={() => filter('')}>
                      ×
                    </button>
                  </span>
                )}
                {modelFilter && (
                  <span className="gw-chip">
                    Model: {modelFilter}
                    <button type="button" onClick={() => setModelFilter('')}>
                      ×
                    </button>
                  </span>
                )}
                {status && (
                  <span className="gw-chip">
                    HTTP: {status}
                    <button type="button" onClick={() => choose('')}>
                      ×
                    </button>
                  </span>
                )}
                {id && (
                  <span className="gw-chip">
                    Từ khóa: {id}
                    <button type="button" onClick={() => search('')}>
                      ×
                    </button>
                  </span>
                )}
                <button type="button" className="gw-pill-btn" onClick={resetLogFilters}>
                  Xóa lọc
                </button>
              </div>
            )}
            <details>
              <summary className="cursor-pointer text-xs font-bold" style={{ color: 'var(--vab-primary)' }}>
                Thống kê ({fmtNum(logStats.total)} lượt đang lọc)
              </summary>
              <div className="gw-kpi-strip">
                <div className="gw-kpi-box">
                  <span>Tổng yêu cầu</span>
                  <strong>{fmtNum(logStats.total)}</strong>
                </div>
                <div className="gw-kpi-box">
                  <span>Thành công</span>
                  <strong style={{ color: 'var(--vab-success-dark)' }}>{fmtNum(logStats.ok)}</strong>
                </div>
                <div className="gw-kpi-box">
                  <span>Bị chặn / Lỗi</span>
                  <strong style={logStats.err ? { color: 'var(--vab-error)' } : undefined}>
                    {fmtNum(logStats.blocked)} / {fmtNum(logStats.err)}
                  </strong>
                </div>
                <div className="gw-kpi-box">
                  <span>Có chuyển tuyến</span>
                  <strong>{fmtNum(logStats.fb)}</strong>
                </div>
                <div className="gw-kpi-box">
                  <span>Tổng token</span>
                  <strong>{fmtNum(logStats.tokens)}</strong>
                </div>
                <div className="gw-kpi-box">
                  <span>Độ trễ TB</span>
                  <strong>{logStats.avgMs ? fmtLatency(logStats.avgMs) : '—'}</strong>
                </div>
              </div>
            </details>
          </div>

          <Panel
            resource={{ ...logs, reload: reloadAll }}
            tools={<h2 className="ops-title">Nhật ký yêu cầu ({fmtNum(filteredLogRows.length)})</h2>}
          >
            <Table
              rows={filteredLogRows}
              columns={{
                'Thời gian': (x) => date(x.created_at),
                'Tính năng': (x) => (
                  <strong>{savedHub.apps?.find((a) => a.id === x.feature)?.name || x.feature}</strong>
                ),
                'Nhà cung cấp / Mô hình': (x) => (
                  <>
                    {savedHub.providers?.find((p) => p.models?.some((m) => m.code === x.model))?.name}
                    <small className="block ops-muted">{x.model}</small>
                  </>
                ),
                Token: (x) => fmtNum(x.tokens),
                'Độ trễ': (x) => fmtLatency(x.latency_ms),
                'Kết quả': (x) =>
                  x.status === 200 ? 'Đã trả lời' : x.status === 403 ? 'Bị chặn' : 'Lỗi ' + x.status,
                'Chi tiết': (x) => <button onClick={() => setDetailLog(x)}>Xem ({x.attempts.length})</button>,
              }}
            />
          </Panel>
        </div>
      )}

      {!configRes.data && (
        <div className="gw-card">
          {configRes.error || 'Đang tải cấu hình…'}
          {configRes.error && <button onClick={configRes.reload}>Thử lại</button>}
        </div>
      )}
      {configRes.data && tab === 2 && (
        <GwAppsPanel
          hub={effectiveHub}
          setHub={setHubDraft}
          logs={allLogsClassified}
          onInspectFeature={(fid) => inspect('', fid)}
          onGoProviders={() => set(3)}
          onSave={requestSave}
          onUndo={undoChanges}
          dirty={isDirty}
          sectionDirty={appsDirty}
          dirtyTabs={dirtyTabs}
          busy={savingAll}
          showToast={showToast}
        />
      )}

      {configRes.data && tab === 3 && (
        <GwProvidersPanel
          hub={effectiveHub}
          setHub={setHubDraft}
          onGoApps={() => set(2)}
          onSave={requestSave}
          onSaveDirect={commitSave}
          onUndo={undoChanges}
          onReload={() => {
            setHubDraft(null)
            configRes.reload()
          }}
          dirty={isDirty}
          sectionDirty={providersDirty}
          dirtyTabs={dirtyTabs}
          busy={savingAll}
          showToast={showToast}
        />
      )}

      {configRes.data && tab === 4 && (
        <GwPolicyPanel
          subTab={policySubTab}
          setSubTab={setPolicySubTab}
          hub={effectiveHub}
          setHub={setHubDraft}
          policyDraft={effectivePolicy}
          setPolicyDraft={setPolicyDraft}
          models={models.data}
          metrics={metricsRes.data}
          logs={Array.isArray(logs.data) ? logs.data : []}
          onSave={requestSave}
          onUndo={undoChanges}
          dirty={isDirty}
          sectionDirty={policyTabDirty}
          dirtyTabs={dirtyTabs}
          busy={savingAll}
        />
      )}

      {configRes.data && tab === 5 && (
        <Panel
          resource={{ ...policy, reload: reloadAll }}
          tools={<h2 className="ops-title">Thử định tuyến và xử lý lỗi</h2>}
        >
          <p className="text-sm px-4 pt-3">
            Mô phỏng theo cấu hình đã lưu, không gọi model. Chỉ dùng câu hỏi mẫu.
          </p>
          <PlaygroundWorkspace hub={savedHub} policyData={policy.data} models={models.data} />
        </Panel>
      )}

      <Modal
        open={confirmSave}
        onClose={() => setConfirmSave(false)}
        title="Kiểm tra thay đổi trước khi lưu"
        subtitle="Cấu hình mới sẽ áp dụng cho các yêu cầu tiếp theo qua AI Gateway."
        maxWidthClass="max-w-lg"
      >
        <div className="ops" style={{ border: 0 }}>
          <ul className="px-5 py-3 space-y-2 list-disc list-inside text-xs">
            {changeSummary.map((c, idx) => (
              <li key={idx}>{c}</li>
            ))}
          </ul>
          <div className="ops-bar justify-end">
            <button type="button" onClick={() => setConfirmSave(false)}>
              Hủy
            </button>
            <button type="button" className="save" onClick={commitSave}>
              Xác nhận lưu
            </button>
          </div>
        </div>
      </Modal>

      {detailLog && (
        <Modal
          open
          onClose={() => setDetailLog(null)}
          title="Chi tiết yêu cầu AI Gateway"
          subtitle={date(detailLog.created_at)}
          maxWidthClass="max-w-lg"
        >
          <div className="ops p-4 space-y-2 text-xs" style={{ border: 0 }}>
            {[
              ['Tính năng', savedHub.apps?.find((a) => a.id === detailLog.feature)?.name || detailLog.feature],
              [
                'Nhà cung cấp',
                savedHub.providers?.find((p) => p.models?.some((m) => m.code === detailLog.model))?.name || '—',
              ],
              ['Mô hình xử lý', detailLog.model],
              ...detailLog.attempts.map((a) => [
                'Lần ' + a.attempt,
                `${a.model} · HTTP ${a.status} · ${fmtLatency(a.latency_ms)} · ${fmtNum(a.tokens)} token`,
              ]),
              ['Chuyển sang mô hình dự phòng', detailLog.rerouted ? 'Có' : 'Không'],
              ['Mã HTTP', detailLog.status],
              ['Độ trễ', fmtLatency(detailLog.latency_ms)],
              ['Tổng token', fmtNum(detailLog.tokens)],
              ['Mã yêu cầu', detailLog.request_id],
              ['Mã truy vết', detailLog.trace_id],
            ].map(([k, v]) => (
              <div key={k} className="flex items-start justify-between gap-4 text-[13px]" style={{ padding: '6px 0' }}>
                <span className="ops-muted whitespace-nowrap">{k}</span>
                <strong className="font-semibold text-right break-all">{v ?? '—'}</strong>
              </div>
            ))}
          </div>
        </Modal>
      )}
    </>
  )
}
