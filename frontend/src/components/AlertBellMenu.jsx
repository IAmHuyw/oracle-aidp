import React, { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  Eye,
  Sparkles,
  Zap,
} from 'lucide-react'
import { api } from '../lib/api'
import { T } from '../lib/theme'

const SIM_EVENTS = ['LOGIN_FAIL', 'CARD_LOCKED', 'LARGE_INFLOW', 'COMPLAINT', 'CASA_DROP']

export default function AlertBellMenu({
  username,
  onPreviewCustomer,
  showToast,
}) {
  const [open, setOpen] = useState(false)
  const [alerts, setAlerts] = useState([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [simulating, setSimulating] = useState(false)
  const [simIdx, setSimIdx] = useState(0)
  const ref = useRef(null)

  const loadAlerts = async () => {
    if (!username) return
    try {
      const res = await api.listAlerts(username)
      setAlerts(res.alerts || [])
      setUnreadCount(res.unread_count || 0)
    } catch {
      // Ignore if backend is restarting
    }
  }

  useEffect(() => {
    loadAlerts()
  }, [username])

  useEffect(() => {
    if (!open) return
    const onDocClick = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false)
    }
    document.addEventListener('mousedown', onDocClick)
    return () => document.removeEventListener('mousedown', onDocClick)
  }, [open])

  const handleMarkStatus = async (alertId, status) => {
    try {
      await api.updateAlertStatus(alertId, status, username)
      await loadAlerts()
      if (status === 'HANDLED') {
        showToast?.('Đã đánh dấu xử lý cảnh báo')
      }
    } catch (err) {
      showToast?.(err.message, 'error')
    }
  }

  const handleSimulate = async () => {
    setSimulating(true)
    try {
      const evType = SIM_EVENTS[simIdx % SIM_EVENTS.length]
      setSimIdx((i) => i + 1)
      const res = await api.simulateAlert({ username, event_type: evType })
      await loadAlerts()
      showToast?.(`Sự kiện mới: ${res.alert?.title} (${res.alert?.full_name})`)
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setSimulating(false)
    }
  }

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => {
          setOpen((v) => !v)
          if (!open) loadAlerts()
        }}
        title="Cảnh báo RM thời gian thực"
        aria-label="Cảnh báo RM thời gian thực"
        className="relative w-8 h-8 rounded-full inline-flex items-center justify-center border bg-white hover:bg-[#f5f8fd] transition cursor-pointer"
        style={{
          borderColor: open ? T.primary : T.cardBorder,
          color: unreadCount > 0 ? T.primary : T.textSecondary,
        }}
      >
        <Bell className="w-4 h-4" />
        {unreadCount > 0 && (
          <span
            className="absolute -top-1 -right-1 min-w-[16px] h-4 px-1 rounded-full text-xs font-extrabold text-white flex items-center justify-center"
            style={{ backgroundColor: T.error }}
          >
            {unreadCount > 9 ? '9+' : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div
          className="absolute right-0 mt-2 w-[390px] max-w-[92vw] rounded-2xl border bg-white shadow-2xl z-50 overflow-hidden fade-up"
          style={{ borderColor: T.cardBorder }}
        >
          {/* Header */}
          <div
            className="px-4 py-3 flex items-center justify-between gap-2"
            style={{ borderBottom: `1px solid ${T.divider}`, backgroundColor: T.deepWarmBg }}
          >
            <div className="flex items-center gap-2 min-w-0">
              <Bell className="w-4 h-4 shrink-0" style={{ color: T.primary }} />
              <span className="text-xs font-extrabold whitespace-nowrap" style={{ color: T.textHeading }}>
                Cảnh báo RM
              </span>
              {unreadCount > 0 && (
                <span
                  className="px-2 py-0.5 rounded-full text-xs font-bold text-white whitespace-nowrap shrink-0"
                  style={{ backgroundColor: T.error }}
                >
                  {unreadCount} mới
                </span>
              )}
            </div>
            <button
              type="button"
              disabled={simulating}
              onClick={handleSimulate}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border bg-white hover:bg-[#e8effa] text-xs font-bold cursor-pointer transition disabled:opacity-50 whitespace-nowrap shrink-0"
              style={{ borderColor: T.cardBorder, color: T.primary }}
              title="Mô phỏng 1 sự kiện Real-time từ kênh số / thẻ / Contact Center"
              aria-label="Mô phỏng 1 sự kiện Real-time từ kênh số / thẻ / Contact Center"
            >
              <Zap className="w-3 h-3" />
              {simulating ? 'Đang phát...' : 'Mô phỏng sự kiện'}
            </button>
          </div>

          {/* Alert list */}
          <div className="max-h-[420px] overflow-y-auto">
            {alerts.length === 0 ? (
              <div className="py-10 text-center text-xs" style={{ color: T.textMuted }}>
                Chưa có cảnh báo nào trong phạm vi quản lý.
              </div>
            ) : (
              alerts.map((a, i) => {
                const isHandled = a.status === 'HANDLED'
                const isUnread = a.status === 'UNREAD'
                const isHigh = a.severity === 'HIGH'
                return (
                  <div
                    key={a.alert_id}
                    className="px-4 py-3 space-y-1.5 transition"
                    style={{
                      borderTop: i ? `1px solid ${T.divider}` : 'none',
                      backgroundColor: isUnread ? '#f7faff' : 'transparent',
                      opacity: isHandled ? 0.72 : 1,
                    }}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-2 min-w-0">
                        <span
                          className="w-2 h-2 rounded-full mt-1.5 shrink-0"
                          style={{
                            backgroundColor: isHandled
                              ? T.success
                              : isHigh
                              ? T.error
                              : T.warning,
                          }}
                        />
                        <div className="min-w-0">
                          <div className="text-[13px] font-semibold leading-snug" style={{ color: T.textHeading }}>
                            {a.title}
                          </div>
                          <div className="text-[12px] mt-0.5 tabular-nums" style={{ color: T.textMuted }}>
                            <strong style={{ color: T.textBody }}>{a.full_name}</strong> · CIF {a.cif} · {a.branch_id}
                          </div>
                        </div>
                      </div>
                      <span className="text-[12px] tabular-nums shrink-0" style={{ color: T.textLight }}>
                        {String(a.created_at || '').slice(11, 16) || String(a.created_at || '').slice(5, 10)}
                      </span>
                    </div>

                    {a.description && (
                      <p className="text-[12.5px] leading-relaxed pl-4" style={{ color: T.textSecondary }}>
                        {a.description}
                      </p>
                    )}

                    {a.suggested_nba && (
                      <div
                        className="ml-4 px-2.5 py-1.5 rounded-lg text-[12.5px] font-medium flex items-start gap-1.5"
                        style={{
                          backgroundColor: isHigh ? T.errorBg : T.blueBg,
                          color: isHigh ? T.errorDark : T.primaryDark,
                        }}
                      >
                        {isHigh ? (
                          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                        ) : (
                          <Sparkles className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                        )}
                        <span>Đề xuất: {a.suggested_nba}</span>
                      </div>
                    )}

                    <div className="pl-4 pt-1 flex items-center justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          if (isUnread) handleMarkStatus(a.alert_id, 'READ')
                          setOpen(false)
                          onPreviewCustomer?.(a.cif)
                        }}
                        className="inline-flex items-center gap-1 text-xs font-bold cursor-pointer hover:underline"
                        style={{ color: T.primary }}
                      >
                        <Eye className="w-3 h-3" /> Xem nhanh KH
                      </button>

                      {isHandled ? (
                        <span className="inline-flex items-center gap-1 text-xs font-bold" style={{ color: T.successDark }}>
                          <CheckCircle2 className="w-3 h-3" /> Đã xử lý
                        </span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => handleMarkStatus(a.alert_id, 'HANDLED')}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md border bg-white hover:bg-[#e3f6ee] text-xs font-bold cursor-pointer transition"
                          style={{ borderColor: T.cardBorder, color: T.successDark }}
                        >
                          <CheckCircle2 className="w-3 h-3" /> Đánh dấu đã xử lý
                        </button>
                      )}
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </div>
      )}
    </div>
  )
}
