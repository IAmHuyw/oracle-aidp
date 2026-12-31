import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Tabs } from '../components/Operations'
import { ConfirmModal } from '../lib/theme'
import { req } from '../lib/api'
import { Switch, useApi } from '../components/gateway/shared'
import Overview from '../components/gateway/Overview'
import Logs from '../components/gateway/Logs'
import Features from '../components/gateway/Features'
import Providers from '../components/gateway/Providers'
import Policy from '../components/gateway/Policy'
import Playground from '../components/gateway/Playground'
import { useRefresh } from '../lib/refresh'
import { Select } from '../components/VabSelect'

const TABS = ['Tổng quan', 'Nhật ký', 'Tính năng', 'Nhà cung cấp', 'Chính sách', 'Playground']
const [OVERVIEW, LOGS, FEATURES, PROVIDERS, POLICY, PLAYGROUND] = TABS.keys()

export default function AiGatewayPage({ initialSection = null, onSectionHandled, showToast }) {
  const [tab, setTab] = useState(OVERVIEW)
  const [section, setSection] = useState('limits')
  const [hours, setHours] = useState(24)
  const [selected, setSelected] = useState({}) // open item per tab
  const [filter, setFilter] = useState({})
  const [confirm, setConfirm] = useState(null)
  const dirty = useRef(false)

  const config = useApi('/gateway/config')
  const policy = useApi('/gateway/policies')
  const metrics = useApi(`/gateway/metrics?hours=${hours}`)
  const month = useApi('/gateway/metrics?hours=0')
  const logs = useApi(`/gateway/logs?hours=${hours}`)
  useRefresh(() => Promise.all([config, policy, metrics, month, logs].map((x) => x.reload())))

  useEffect(() => {
    if (!initialSection) return
    setTab(POLICY)
    setSection(initialSection === 'guard' ? 'mask' : 'limits')
    onSectionHandled?.()
  }, [initialSection])

  // Numbers are refreshed when their tab is opened; settings only change through this page
  useEffect(() => {
    if (tab === OVERVIEW) metrics.reload()
    if (tab === LOGS) logs.reload()
    if (tab === OVERVIEW || tab === POLICY) month.reload()
  }, [tab])

  const setDirty = useCallback((value) => {
    dirty.current = value
  }, [])
  const leave = (action) => {
    if (!dirty.current) return action()
    setConfirm({
      title: 'Bỏ thay đổi chưa lưu?',
      confirmLabel: 'Bỏ thay đổi',
      action: () => {
        dirty.current = false
        action()
      },
    })
  }

  const run = async (action, message) => {
    try {
      await action()
      if (message) showToast?.(message)
      return true
    } catch (err) {
      showToast?.(err.message, 'error')
      return false
    }
  }
  /** Apply `change` to the latest saved settings, so edits made elsewhere are kept. */
  const save = (change, message) =>
    run(async () => {
      const latest = await req('/gateway/config')
      await req('/gateway/config', { method: 'PUT', body: JSON.stringify(change(latest)) })
      await config.reload()
    }, message)
  const savePolicy = (patch, message) =>
    run(async () => {
      const latest = await req('/gateway/policies')
      await req('/gateway/policies', { method: 'PUT', body: JSON.stringify({ ...latest, ...patch }) })
      await policy.reload()
    }, message)

  const go = (next, target) =>
    leave(() => {
      setTab(next)
      if (next === POLICY) setSection(target || 'limits')
      else if (target) setSelected((old) => ({ ...old, [next]: target }))
    })
  const openLogs = (next) =>
    leave(() => {
      setFilter(next)
      setTab(LOGS)
    })
  const list = {
    config: config.data,
    save,
    setDirty,
    selected: selected[tab],
    select: (id) => leave(() => setSelected((old) => ({ ...old, [tab]: id }))),
  }

  const on = policy.data?.enabled !== false
  const error = config.error || policy.error

  return (
    <>
      <div className="v4-bar">
        <Tabs labels={TABS} value={tab} onChange={(next) => next !== tab && go(next)} />
        <div className="gwx gwx-head">
          {(tab === OVERVIEW || tab === LOGS) && (
            <Select aria-label="Khoảng thời gian" value={hours} onChange={(e) => setHours(Number(e.target.value))}>
              <option value={1}>1 giờ qua</option>
              <option value={24}>24 giờ qua</option>
              <option value={168}>7 ngày qua</option>
            </Select>
          )}
          {policy.data && (
            <span className={'gwx-head-switch ' + (on ? '' : 'bad')}>
              {on ? 'AI đang bật' : 'AI đang tắt'}
              <Switch
                label="Bật AI Gateway"
                checked={on}
                onClick={() =>
                  on
                    ? setConfirm({
                        title: 'Tắt AI Gateway?',
                        message: 'Mọi tính năng AI sẽ ngừng trả lời cho tới khi bật lại.',
                        confirmLabel: 'Tắt',
                        action: () => savePolicy({ enabled: false }, 'Đã tắt AI Gateway'),
                      })
                    : savePolicy({ enabled: true }, 'Đã bật AI Gateway')
                }
              />
            </span>
          )}
        </div>
      </div>

      <div className="gwx" style={{ marginTop: 16 }}>
        {error && (
          <div className="gwx-card gwx-row">
            <span className="bad">{error}</span>
            <button
              type="button"
              className="gwx-btn"
              onClick={() => {
                config.reload()
                policy.reload()
              }}
            >
              Thử lại
            </button>
          </div>
        )}
        {!config.data ? (
          !error && <div className="gwx-card muted">Đang tải…</div>
        ) : (
          <>
            {tab === OVERVIEW && (
              <Overview config={config.data} policy={policy.data} metrics={metrics} month={month.data} openLogs={openLogs} go={go} />
            )}
            {tab === LOGS && <Logs config={config.data} resource={logs} filter={filter} setFilter={setFilter} showToast={showToast} />}
            {tab === FEATURES && <Features {...list} openLogs={openLogs} />}
            {tab === PROVIDERS && <Providers {...list} reload={config.reload} showToast={showToast} />}
            {tab === POLICY && (
              <Policy
                section={section}
                setSection={(next) => next !== section && leave(() => setSection(next))}
                config={config.data}
                policy={policy.data}
                savePolicy={savePolicy}
                month={month.data}
                save={save}
                setDirty={setDirty}
              />
            )}
            {tab === PLAYGROUND && <Playground config={config.data} policy={policy.data} />}
          </>
        )}
      </div>
      <ConfirmModal
        open={!!confirm}
        title={confirm?.title}
        message={confirm?.message}
        confirmLabel={confirm?.confirmLabel}
        danger
        onCancel={() => setConfirm(null)}
        onConfirm={() => {
          setConfirm(null)
          confirm.action()
        }}
      />
    </>
  )
}
