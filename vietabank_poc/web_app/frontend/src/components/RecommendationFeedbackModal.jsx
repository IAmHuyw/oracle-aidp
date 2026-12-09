import React, { useState } from 'react'
import { CalendarClock, ThumbsDown, X } from 'lucide-react'
import { api } from '../lib/api'
import { T } from '../lib/theme'

const REJECT_REASONS = [
  'Khách hàng chưa có nhu cầu',
  'Sai thời điểm tư vấn',
  'Đã dùng sản phẩm ở NH khác',
  'Hạn mức / lãi suất chưa phù hợp',
  'Đang có sự cố dịch vụ cần xử lý trước',
]

export default function RecommendationFeedbackModal({
  target, // { cif, full_name, product_code, product_name, item_key, initialMode: 'REJECTED' | 'FOLLOW_UP' }
  username,
  onClose,
  onSaved,
  showToast,
}) {
  const [mode, setMode] = useState(target?.initialMode || 'REJECTED')
  const [reason, setReason] = useState(REJECT_REASONS[0])
  const [followupDate, setFollowupDate] = useState(() => {
    const d = new Date()
    d.setDate(d.getDate() + 3)
    return d.toISOString().slice(0, 10)
  })
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)

  if (!target) return null

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      const res = await api.saveRecommendationFeedback({
        cif: String(target.cif),
        username,
        action_type: mode,
        product_code: target.product_code || '',
        product_name: target.product_name || 'Khuyến nghị NBO',
        reject_reason: mode === 'REJECTED' ? reason : '',
        followup_date: mode === 'FOLLOW_UP' ? followupDate : '',
        note: note.trim(),
        item_key: target.item_key || '',
      })
      showToast?.(
        mode === 'REJECTED'
          ? `Đã ghi nhận từ chối khuyến nghị cho ${target.full_name}`
          : `Đã hẹn follow-up ${target.full_name} ngày ${followupDate}`
      )
      onSaved?.(res.feedback)
      onClose?.()
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4"
      onClick={onClose}
    >
      <form
        onSubmit={handleSubmit}
        onClick={(e) => e.stopPropagation()}
        className="bg-white rounded-2xl max-w-md w-full p-5 shadow-2xl border space-y-4 fade-up"
        style={{ borderColor: T.cardBorder }}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>
              Phản hồi khuyến nghị AI
            </h3>
            <p className="text-xs mt-0.5 truncate" style={{ color: T.textMuted }}>
              {target.full_name} · CIF {target.cif} · {target.product_name || 'NBO'}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-lg hover:bg-slate-100 cursor-pointer shrink-0"
            style={{ color: T.textMuted }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Mode toggle */}
        <div className="grid grid-cols-2 gap-2 p-1 rounded-xl" style={{ backgroundColor: T.deepWarmBg }}>
          <button
            type="button"
            onClick={() => setMode('REJECTED')}
            className="py-2 px-3 rounded-lg text-xs font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer transition"
            style={{
              backgroundColor: mode === 'REJECTED' ? T.cardBg : 'transparent',
              color: mode === 'REJECTED' ? T.errorDark : T.textSecondary,
              boxShadow: mode === 'REJECTED' ? '0 1px 3px rgba(15,23,42,0.08)' : 'none',
            }}
          >
            <ThumbsDown className="w-3.5 h-3.5" /> Từ chối NBO
          </button>
          <button
            type="button"
            onClick={() => setMode('FOLLOW_UP')}
            className="py-2 px-3 rounded-lg text-xs font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer transition"
            style={{
              backgroundColor: mode === 'FOLLOW_UP' ? T.cardBg : 'transparent',
              color: mode === 'FOLLOW_UP' ? T.primary : T.textSecondary,
              boxShadow: mode === 'FOLLOW_UP' ? '0 1px 3px rgba(15,23,42,0.08)' : 'none',
            }}
          >
            <CalendarClock className="w-3.5 h-3.5" /> Hẹn Follow-up
          </button>
        </div>

        {mode === 'REJECTED' ? (
          <div className="space-y-1.5">
            <div className="text-[11px] font-bold uppercase tracking-wide" style={{ color: T.textMuted }}>
              Lý do từ chối *
            </div>
            <div className="space-y-1.5">
              {REJECT_REASONS.map((r) => {
                const active = reason === r
                return (
                  <button
                    key={r}
                    type="button"
                    onClick={() => setReason(r)}
                    className="w-full text-left px-3 py-2 rounded-xl border text-xs font-medium cursor-pointer transition flex items-center justify-between"
                    style={{
                      borderColor: active ? T.error : T.cardBorder,
                      backgroundColor: active ? T.errorBg : T.cardBg,
                      color: active ? T.errorDark : T.textBody,
                    }}
                  >
                    <span>{r}</span>
                    <span
                      className="w-3.5 h-3.5 rounded-full border flex items-center justify-center shrink-0"
                      style={{ borderColor: active ? T.error : T.cardBorder }}
                    >
                      {active && <span className="w-2 h-2 rounded-full" style={{ backgroundColor: T.error }} />}
                    </span>
                  </button>
                )
              })}
            </div>
          </div>
        ) : (
          <div className="space-y-1.5">
            <label className="block text-[11px] font-bold uppercase tracking-wide" style={{ color: T.textMuted }}>
              Ngày hẹn liên hệ lại *
            </label>
            <input
              type="date"
              required
              value={followupDate}
              onChange={(e) => setFollowupDate(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border text-xs font-semibold focus:outline-none focus:border-[#1e4485]"
              style={{ borderColor: T.cardBorder, color: T.textHeading }}
            />
          </div>
        )}

        <div className="space-y-1.5">
          <label className="block text-[11px] font-bold uppercase tracking-wide" style={{ color: T.textMuted }}>
            Ghi chú bổ sung (tùy chọn)
          </label>
          <textarea
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={
              mode === 'REJECTED'
                ? 'Ghi thêm bối cảnh để mô hình AI học lại...'
                : 'Nội dung cần chuẩn bị cho lần gọi tới...'
            }
            className="w-full px-3 py-2 rounded-xl border text-xs focus:outline-none focus:border-[#1e4485]"
            style={{ borderColor: T.cardBorder, color: T.textHeading }}
          />
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-2 rounded-xl border text-xs font-semibold cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
          >
            Hủy
          </button>
          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 rounded-xl text-xs font-bold text-white cursor-pointer disabled:opacity-50"
            style={{ backgroundColor: mode === 'REJECTED' ? T.error : T.primary }}
          >
            {saving ? 'Đang lưu...' : mode === 'REJECTED' ? 'Xác nhận từ chối' : 'Lưu lịch hẹn'}
          </button>
        </div>
      </form>
    </div>
  )
}
