import React, { useState } from 'react'
import { CalendarClock, ThumbsDown } from 'lucide-react'
import { api } from '../lib/api'
import { fmtDate } from '../lib/format'
import { T } from '../lib/theme'
import { Modal } from './OverlayPrimitives'

const REJECT_REASONS = [
  'Khách hàng chưa có nhu cầu',
  'Sai thời điểm tư vấn',
  'Đã dùng sản phẩm ở NH khác',
  'Hạn mức / lãi suất chưa phù hợp',
  'Đang có sự cố dịch vụ cần xử lý trước',
]

// YYYY-MM-DD in local time (toISOString would give yesterday early in the morning)
const localDay = (offset = 0) => {
  const d = new Date()
  d.setDate(d.getDate() + offset)
  return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-')
}

const labelClass = 'block text-[12.5px] font-semibold'
const fieldClass = 'w-full px-3 py-2 rounded-xl border text-[13px] focus:outline-none focus:border-[#1e4485]'

// Mounted per target, so every customer starts from the requested tab with empty fields
export default function RecommendationFeedbackModal(props) {
  return props.target ? <FeedbackForm {...props} /> : null
}

function FeedbackForm({
  target, // { cif, full_name, product_code, product_name, item_key, initialMode: 'REJECTED' | 'FOLLOW_UP' }
  username,
  onClose,
  onSaved,
  showToast,
}) {
  const [mode, setMode] = useState(target.initialMode || 'REJECTED')
  const [reason, setReason] = useState('')
  const [followupDate, setFollowupDate] = useState(() => localDay(3))
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const rejecting = mode === 'REJECTED'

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
        reject_reason: rejecting ? reason : '',
        followup_date: rejecting ? '' : followupDate,
        note: note.trim(),
        item_key: target.item_key || '',
      })
      showToast?.(
        rejecting
          ? `Đã ghi nhận từ chối đề xuất cho ${target.full_name}`
          : `Đã hẹn liên hệ lại ${target.full_name} ngày ${fmtDate(followupDate)}`
      )
      onSaved?.(res.feedback)
      onClose?.()
    } catch (err) {
      showToast?.(err.message, 'error')
      setSaving(false)
    }
  }

  const tabs = [
    { key: 'REJECTED', label: 'Từ chối đề xuất', icon: ThumbsDown, color: T.errorDark },
    { key: 'FOLLOW_UP', label: 'Hẹn liên hệ lại', icon: CalendarClock, color: T.primary },
  ]

  return (
    <Modal
      open
      onClose={onClose}
      title="Phản hồi đề xuất AI"
      subtitle={`${target.full_name} · CIF ${target.cif}`}
      maxWidthClass="max-w-md"
      contentClassName="px-5 pb-5"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {target.product_name && (
          <p className="text-[13px] font-semibold" style={{ color: T.textHeading }}>
            {target.product_name}
          </p>
        )}

        <div className="grid grid-cols-2 gap-1 p-1 rounded-xl" style={{ backgroundColor: T.deepWarmBg }}>
          {tabs.map(({ key, label, icon: Icon, color }) => {
            const active = mode === key
            return (
              <button
                key={key}
                type="button"
                aria-pressed={active}
                onClick={() => setMode(key)}
                className="py-2 px-3 rounded-lg text-[13px] font-semibold inline-flex items-center justify-center gap-1.5 cursor-pointer transition"
                style={{
                  backgroundColor: active ? T.cardBg : 'transparent',
                  color: active ? color : T.textSecondary,
                  boxShadow: active ? '0 1px 3px rgba(15,23,42,0.08)' : 'none',
                }}
              >
                <Icon className="w-3.5 h-3.5" /> {label}
              </button>
            )
          })}
        </div>

        {rejecting ? (
          <fieldset className="space-y-1.5">
            <legend className={`${labelClass} mb-1.5`} style={{ color: T.textHeading }}>
              Lý do từ chối *
            </legend>
            {REJECT_REASONS.map((r) => (
              <label
                key={r}
                className="w-full px-3 py-2 rounded-xl border text-[13px] cursor-pointer transition flex items-center gap-2.5"
                style={{
                  borderColor: reason === r ? T.primary : T.cardBorder,
                  backgroundColor: reason === r ? T.primaryLight : T.cardBg,
                  color: T.textBody,
                }}
              >
                <input
                  type="radio"
                  name="reject-reason"
                  required
                  checked={reason === r}
                  onChange={() => setReason(r)}
                  className="accent-[#1e4485]"
                />
                {r}
              </label>
            ))}
          </fieldset>
        ) : (
          <div className="space-y-1.5">
            <label htmlFor="feedback-date" className={labelClass} style={{ color: T.textHeading }}>
              Ngày liên hệ lại *
            </label>
            <input
              id="feedback-date"
              type="date"
              required
              min={localDay()}
              value={followupDate}
              onChange={(e) => setFollowupDate(e.target.value)}
              className={fieldClass}
              style={{ borderColor: T.cardBorder, color: T.textHeading }}
            />
          </div>
        )}

        <div className="space-y-1.5">
          <label htmlFor="feedback-note" className={labelClass} style={{ color: T.textHeading }}>
            Ghi chú (không bắt buộc)
          </label>
          <textarea
            id="feedback-note"
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={rejecting ? 'Thông tin thêm từ khách hàng' : 'Nội dung cần chuẩn bị cho lần gọi tới'}
            className={fieldClass}
            style={{ borderColor: T.cardBorder, color: T.textHeading }}
          />
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-2 rounded-xl border text-[13px] font-semibold cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
          >
            Hủy
          </button>
          <button
            type="submit"
            disabled={saving || (rejecting && !reason)}
            className="px-4 py-2 rounded-xl text-[13px] font-bold text-white cursor-pointer disabled:opacity-50"
            style={{ backgroundColor: rejecting ? T.error : T.primary }}
          >
            {saving ? 'Đang lưu...' : rejecting ? 'Xác nhận từ chối' : 'Lưu lịch hẹn'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
