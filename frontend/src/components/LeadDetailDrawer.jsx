import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  Clock,
  Eye,
  History,
  Lock,
  RotateCcw,
  X,
  XCircle,
} from 'lucide-react'
import { api } from '../lib/api'
import { fmtDateTime } from '../lib/format'
import { fmtVnd, LEAD_STATUS_LABELS, T } from '../lib/theme'
import { Drawer } from './OverlayPrimitives'

const NEXT_STEP_LABEL = {
  CONFIRMED_BY_RM: 'Xác nhận tiếp nhận',
  CONTACTED: 'Đánh dấu Đã liên hệ',
  INTERESTED: 'Đánh dấu KH quan tâm',
  SUBMITTED: 'Đánh dấu Đã nộp hồ sơ',
  CONVERTED: 'Chốt thành công',
  CLOSED: 'Đóng Lead',
  REVERSED: 'Đảo kết quả',
}

// Drop internal record numbers such as "đề xuất AI #100911"
const plainReason = (text) => String(text || '').replace(/\s*#\d{4,}/g, '')

export function slaBadgeStyle(slaStatus) {
  if (slaStatus === 'PAUSED') return { bg: T.errorBg, fg: T.errorDark }
  if (slaStatus === 'OVERDUE') return { bg: T.errorBg, fg: T.errorDark }
  if (slaStatus === 'DUE_SOON') return { bg: T.warningBg, fg: T.warning }
  if (slaStatus === 'DONE') return { bg: T.grayBg, fg: T.grayText }
  if (slaStatus === 'ON_TRACK' || slaStatus === 'OK') return { bg: T.successBg, fg: T.successDark }
  return { bg: 'transparent', fg: T.textMuted }
}

export default function LeadDetailDrawer({
  leadId,
  username,
  onClose,
  onUpdated,
  onOpenCustomer,
  showToast,
}) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [busy, setBusy] = useState(false)
  const [actionMode, setActionMode] = useState('') // '' | 'CONVERTED' | 'CLOSED' | 'REVERSED' | 'CALLBACK'
  const [txRef, setTxRef] = useState('')
  const [reason, setReason] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [callbackAt, setCallbackAt] = useState('')
  const [callbackNote, setCallbackNote] = useState('')

  const load = async () => {
    if (!leadId) return
    setLoading(true)
    try {
      const res = await api.getLeadEvents(leadId)
      setData(res)
      if (res?.lead?.callback_at) {
        setCallbackAt(String(res.lead.callback_at).replace(' ', 'T').slice(0, 16))
      }
    } catch (err) {
      showToast?.(err.message || 'Không tải được chi tiết Lead', 'error')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    setActionMode('')
    setTxRef('')
    setReason('')
    setConfirmed(false)
    setCallbackNote('')
    if (leadId) load()
    else setData(null)
  }, [leadId])

  const lead = data?.lead
  const events = data?.events || []
  const allowedNext = lead?.allowed_next_statuses || []
  const isOpen = lead && !['CONVERTED', 'CLOSED', 'REVERSED', 'CANCELLED', 'REJECTED'].includes(String(lead.status || '').toUpperCase())

  const submitStatus = async (nextStatus) => {
    if (!lead) return
    if (nextStatus === 'CONVERTED') {
      if (!txRef.trim() || !confirmed) {
        showToast?.('Vui lòng nhập Mã giao dịch và tick xác nhận.', 'error')
        return
      }
    }
    if ((nextStatus === 'CLOSED' || nextStatus === 'REVERSED') && !reason.trim()) {
      showToast?.('Vui lòng nhập lý do bắt buộc.', 'error')
      return
    }
    if (nextStatus === 'REVERSED' && !confirmed) {
      showToast?.('Vui lòng tick xác nhận đảo kết quả.', 'error')
      return
    }
    setBusy(true)
    try {
      await api.updateLeadStatus(lead.lead_id, {
        status: nextStatus,
        username,
        reason: reason.trim(),
        transaction_ref: txRef.trim(),
        expected_version: lead.version,
      })
      showToast?.(`Lead ${lead.lead_id} → ${LEAD_STATUS_LABELS[nextStatus] || nextStatus}`)
      setActionMode('')
      setTxRef('')
      setReason('')
      setConfirmed(false)
      await load()
      onUpdated?.()
    } catch (err) {
      showToast?.(err.message || 'Không thể cập nhật trạng thái', 'error')
    } finally {
      setBusy(false)
    }
  }

  const submitCallback = async () => {
    if (!lead || !callbackAt) {
      showToast?.('Vui lòng chọn thời gian hẹn gọi lại.', 'error')
      return
    }
    setBusy(true)
    try {
      await api.setLeadCallback(lead.lead_id, {
        callback_at: callbackAt,
        note: callbackNote.trim(),
        username,
      })
      showToast?.(`Đã đặt lịch gọi lại cho Lead ${lead.lead_id}`)
      setActionMode('')
      setCallbackNote('')
      await load()
      onUpdated?.()
    } catch (err) {
      showToast?.(err.message || 'Không thể lưu lịch gọi lại', 'error')
    } finally {
      setBusy(false)
    }
  }

  const forwardSteps = allowedNext.filter((s) => s !== 'CLOSED' && s !== 'REVERSED')
  const canClose = allowedNext.includes('CLOSED')
  const canReverse = allowedNext.includes('REVERSED')
  const slaStyle = slaBadgeStyle(lead?.sla_status)

  return (
    <Drawer
      open={Boolean(leadId)}
      onClose={onClose}
      ariaLabel={leadId ? `Chi tiết Lead ${leadId}` : 'Chi tiết Lead'}
      widthClass="w-full sm:w-[540px] lg:w-[600px]"
    >
      <div
        className="px-4 py-3 flex items-center justify-between gap-2 shrink-0"
        style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
      >
        <div className="min-w-0">
          <div className="text-[15px] font-extrabold truncate" style={{ color: T.primaryDark }}>
            {lead?.full_name || 'Chi tiết Lead'}
          </div>
          {lead && (
            <div className="text-xs truncate" style={{ color: T.textSecondary }}>
              {lead.lead_id} · CIF {lead.cif} · {lead.branch_id}
            </div>
          )}
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          {lead && onOpenCustomer && (
            <button
              type="button"
              onClick={() => {
                onClose?.()
                onOpenCustomer(lead.cif)
              }}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border bg-white text-xs font-bold cursor-pointer hover:bg-[#f5f8fd]"
              style={{ borderColor: T.cardBorder, color: T.primaryDark }}
            >
              <Eye className="w-3.5 h-3.5" /> Hồ sơ KH
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng"
            className="w-8 h-8 rounded-lg border bg-white flex items-center justify-center cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {loading && !lead ? (
          <div className="py-12 text-center text-xs" style={{ color: T.textMuted }}>
            Đang tải chi tiết Lead...
          </div>
        ) : lead ? (
          <>
            {/* Summary Grid */}
            <div className="rounded-xl border p-3.5 bg-white space-y-2.5 text-[13px]" style={{ borderColor: T.cardBorder }}>
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <span className="font-extrabold text-[13.5px]" style={{ color: T.textHeading }}>
                  {lead.product_name}
                </span>
                <span
                  className="px-2.5 py-0.5 rounded-full font-bold"
                  style={{
                    backgroundColor:
                      lead.status === 'CONVERTED'
                        ? T.successBg
                        : lead.status === 'REVERSED'
                        ? T.errorBg
                        : T.blueBg,
                    color:
                      lead.status === 'CONVERTED'
                        ? T.successDark
                        : lead.status === 'REVERSED'
                        ? T.errorDark
                        : T.blue,
                  }}
                >
                  {LEAD_STATUS_LABELS[lead.status] || lead.status}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 pt-1">
                <div>
                  <span style={{ color: T.textMuted }}>RM phụ trách: </span>
                  <strong style={{ color: T.textHeading }}>{lead.rm_name || 'Chưa phân công'}</strong>
                </div>
                <div>
                  <span style={{ color: T.textMuted }}>SLA: </span>
                  <span
                    className="px-2 py-0.5 rounded-full font-bold"
                    style={{ backgroundColor: slaStyle.bg, color: slaStyle.fg }}
                  >
                    {lead.sla_label || '—'}
                  </span>
                </div>
                {lead.transaction_ref && (
                  <div>
                    <span style={{ color: T.textMuted }}>Mã GD: </span>
                    <strong className="tabular-nums" style={{ color: T.primaryDark }}>{lead.transaction_ref}</strong>
                  </div>
                )}
                {Number(lead.revenue_vnd || 0) > 0 && (
                  <div>
                    <span style={{ color: T.textMuted }}>Doanh thu: </span>
                    <strong style={{ color: T.successDark }}>{fmtVnd(lead.revenue_vnd)}</strong>
                  </div>
                )}
                {lead.callback_at && (
                  <div className="col-span-2">
                    <span style={{ color: T.textMuted }}>Lịch gọi lại: </span>
                    <strong style={{ color: T.primaryDark }}>{fmtDateTime(lead.callback_at, false)}</strong>
                  </div>
                )}
              </div>

              {lead.is_suppressed && isOpen && (
                <div
                  className="p-2.5 rounded-lg border flex items-center gap-2 font-semibold"
                  style={{ backgroundColor: T.errorBg, borderColor: '#eab7aa', color: T.errorDark }}
                >
                  <Lock className="w-3.5 h-3.5 shrink-0" />
                  Khách hàng có sự cố chưa xử lý xong hoặc đang trong thời gian hạ nhiệt. Tạm dừng bán hàng và SLA.
                </div>
              )}
            </div>

            {/* Action Controls */}
            {(allowedNext.length > 0 || (isOpen && forwardSteps.length > 0)) && (
              <div className="rounded-xl border p-3.5 bg-white space-y-3" style={{ borderColor: T.cardBorder }}>
                <div className="text-[12.5px] font-semibold" style={{ color: T.textSecondary }}>
                  Cập nhật tiến độ
                </div>

                <div className="flex flex-wrap gap-2">
                  {forwardSteps.map((nxt) =>
                    nxt === 'CONVERTED' ? (
                      <button
                        key={nxt}
                        type="button"
                        disabled={busy || lead.is_suppressed}
                        onClick={() => setActionMode(actionMode === 'CONVERTED' ? '' : 'CONVERTED')}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold text-white cursor-pointer disabled:opacity-40"
                        style={{ backgroundColor: T.success }}
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" /> {NEXT_STEP_LABEL[nxt]}
                      </button>
                    ) : (
                      <button
                        key={nxt}
                        type="button"
                        disabled={busy || lead.is_suppressed}
                        onClick={() => submitStatus(nxt)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold text-white cursor-pointer disabled:opacity-40"
                        style={{ backgroundColor: T.primary }}
                      >
                        <ArrowRight className="w-3.5 h-3.5" /> {NEXT_STEP_LABEL[nxt] || nxt}
                      </button>
                    ),
                  )}

                  {isOpen && forwardSteps.length > 0 && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => setActionMode(actionMode === 'CALLBACK' ? '' : 'CALLBACK')}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-bold bg-white cursor-pointer"
                      style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                    >
                      <CalendarClock className="w-3.5 h-3.5" /> Hẹn gọi lại
                    </button>
                  )}

                  {canClose && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => setActionMode(actionMode === 'CLOSED' ? '' : 'CLOSED')}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-bold bg-white cursor-pointer"
                      style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                    >
                      <XCircle className="w-3.5 h-3.5" /> Đóng Lead
                    </button>
                  )}

                  {canReverse && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => setActionMode(actionMode === 'REVERSED' ? '' : 'REVERSED')}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-bold cursor-pointer"
                      style={{ backgroundColor: T.errorBg, borderColor: '#eab7aa', color: T.errorDark }}
                    >
                      <RotateCcw className="w-3.5 h-3.5" /> Đảo kết quả (HO)
                    </button>
                  )}
                </div>

                {/* Inline Form: CONVERTED (Transaction Ref) */}
                {actionMode === 'CONVERTED' && (
                  <div className="p-3 rounded-xl border space-y-2.5 text-xs" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                    <div className="font-bold" style={{ color: T.textHeading }}>
                      Xác nhận giao dịch đã hoàn tất
                    </div>
                    <input
                      value={txRef}
                      onChange={(e) => setTxRef(e.target.value.toUpperCase())}
                      placeholder="Nhập Mã giao dịch duy nhất (VD: GD-20261224-01)"
                      className="w-full px-3 py-2 rounded-lg border bg-white font-mono"
                      style={{ borderColor: T.cardBorder }}
                    />
                    <input
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      placeholder="Ghi chú xác nhận (tùy chọn)"
                      className="w-full px-3 py-2 rounded-lg border bg-white"
                      style={{ borderColor: T.cardBorder }}
                    />
                    <label className="flex items-center gap-2 font-semibold cursor-pointer">
                      <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
                      Xác nhận khách đã hoàn tất giao dịch trên hệ thống
                    </label>
                    <div className="flex justify-end gap-2">
                      <button type="button" onClick={() => setActionMode('')} className="px-3 py-1.5 rounded-lg border bg-white cursor-pointer" style={{ borderColor: T.cardBorder }}>
                        Hủy
                      </button>
                      <button
                        type="button"
                        disabled={busy || !txRef.trim() || !confirmed}
                        onClick={() => submitStatus('CONVERTED')}
                        className="px-3.5 py-1.5 rounded-lg text-white font-bold cursor-pointer disabled:opacity-40"
                        style={{ backgroundColor: T.success }}
                      >
                        Xác nhận chốt
                      </button>
                    </div>
                  </div>
                )}

                {/* Inline Form: CLOSED or REVERSED */}
                {(actionMode === 'CLOSED' || actionMode === 'REVERSED') && (
                  <div
                    className="p-3 rounded-xl border space-y-2.5 text-xs"
                    style={{
                      backgroundColor: actionMode === 'REVERSED' ? T.errorBg : T.warmBg,
                      borderColor: actionMode === 'REVERSED' ? '#eab7aa' : T.cardBorder,
                    }}
                  >
                    <div className="font-bold flex items-center gap-1.5" style={{ color: actionMode === 'REVERSED' ? T.errorDark : T.textHeading }}>
                      <AlertTriangle className="w-3.5 h-3.5" />
                      {actionMode === 'REVERSED'
                        ? 'Đảo kết quả đã chốt'
                        : 'Đóng Lead (bắt buộc nhập lý do)'}
                    </div>
                    <textarea
                      rows={2}
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      placeholder={actionMode === 'REVERSED' ? 'Nhập lý do đảo giao dịch...' : 'Nhập lý do kết thúc Lead...'}
                      className="w-full px-3 py-2 rounded-lg border bg-white"
                      style={{ borderColor: T.cardBorder }}
                    />
                    {actionMode === 'REVERSED' && (
                      <label className="flex items-center gap-2 font-semibold cursor-pointer" style={{ color: T.errorDark }}>
                        <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
                        Xác nhận đảo kết quả (không thể hoàn tác)
                      </label>
                    )}
                    <div className="flex justify-end gap-2">
                      <button type="button" onClick={() => setActionMode('')} className="px-3 py-1.5 rounded-lg border bg-white cursor-pointer" style={{ borderColor: T.cardBorder }}>
                        Hủy
                      </button>
                      <button
                        type="button"
                        disabled={busy || !reason.trim() || (actionMode === 'REVERSED' && !confirmed)}
                        onClick={() => submitStatus(actionMode)}
                        className="px-3.5 py-1.5 rounded-lg text-white font-bold cursor-pointer disabled:opacity-40"
                        style={{ backgroundColor: actionMode === 'REVERSED' ? T.error : T.primary }}
                      >
                        {actionMode === 'REVERSED' ? 'Xác nhận đảo' : 'Xác nhận đóng'}
                      </button>
                    </div>
                  </div>
                )}

                {/* Inline Form: CALLBACK */}
                {actionMode === 'CALLBACK' && (
                  <div className="p-3 rounded-xl border space-y-2.5 text-xs" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                    <div className="font-bold" style={{ color: T.textHeading }}>
                      Đặt lịch gọi lại
                    </div>
                    <input
                      type="datetime-local"
                      value={callbackAt}
                      onChange={(e) => setCallbackAt(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border bg-white"
                      style={{ borderColor: T.cardBorder }}
                    />
                    <input
                      value={callbackNote}
                      onChange={(e) => setCallbackNote(e.target.value)}
                      placeholder="Ghi chú nội dung hẹn gọi..."
                      className="w-full px-3 py-2 rounded-lg border bg-white"
                      style={{ borderColor: T.cardBorder }}
                    />
                    <div className="flex justify-end gap-2">
                      <button type="button" onClick={() => setActionMode('')} className="px-3 py-1.5 rounded-lg border bg-white cursor-pointer" style={{ borderColor: T.cardBorder }}>
                        Hủy
                      </button>
                      <button
                        type="button"
                        disabled={busy || !callbackAt}
                        onClick={submitCallback}
                        className="px-3.5 py-1.5 rounded-lg text-white font-bold cursor-pointer disabled:opacity-40"
                        style={{ backgroundColor: T.primary }}
                      >
                        Lưu lịch hẹn
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Append-only Audit Trail */}
            <div className="rounded-xl border p-3.5 bg-white space-y-3" style={{ borderColor: T.cardBorder }}>
              <div className="flex items-center gap-1.5 text-[13px] font-semibold" style={{ color: T.textSecondary }}>
                <History className="w-3.5 h-3.5" /> Lịch sử xử lý ({events.length})
              </div>
              <div className="space-y-2.5">
                {events.map((ev, idx) => (
                  <div
                    key={ev.id || idx}
                    className="p-2.5 rounded-lg border text-[13px] space-y-1"
                    style={{ backgroundColor: T.warmBg, borderColor: T.divider }}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold" style={{ color: T.textHeading }}>
                        {ev.from_status ? `${LEAD_STATUS_LABELS[ev.from_status] || ev.from_status} → ` : ''}
                        {ev.to_status === 'CALLBACK_SCHEDULED'
                          ? 'Đặt lịch gọi lại'
                          : LEAD_STATUS_LABELS[ev.to_status] || ev.to_status}
                      </span>
                      <span className="text-xs tabular-nums whitespace-nowrap" style={{ color: T.textMuted }}>
                        {fmtDateTime(ev.occurred_at, false)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between gap-2 text-xs" style={{ color: T.textSecondary }}>
                      <span>Thực hiện: <strong>{ev.actor === 'system' ? 'Hệ thống' : ev.actor_name || ev.actor}</strong></span>
                      {ev.transaction_ref && <span className="tabular-nums">Mã GD: {ev.transaction_ref}</span>}
                      {Number(ev.revenue_delta || 0) !== 0 && (
                        <span className="font-bold" style={{ color: ev.revenue_delta > 0 ? T.successDark : T.errorDark }}>
                          {ev.revenue_delta > 0 ? '+' : ''}{fmtVnd(ev.revenue_delta)}
                        </span>
                      )}
                    </div>
                    {ev.reason && (
                      <div style={{ color: T.textBody }}>{plainReason(ev.reason)}</div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </>
        ) : null}
      </div>
    </Drawer>
  )
}
