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

const FEEDBACK_SCOPES = [
  {
    key: 'RM_SKIP',
    actor_type: 'RM',
    feedback_scope: 'RECOMMENDATION',
    label: 'RM bỏ qua đề xuất này',
    desc: 'Chỉ ghi nhận chất lượng đề xuất; không thay đổi quyền liên hệ của khách.',
  },
  {
    key: 'CUST_PRODUCT',
    actor_type: 'CUSTOMER',
    feedback_scope: 'PRODUCT',
    label: 'Khách từ chối sản phẩm này',
    desc: 'Tạm dừng chào lại sản phẩm này trong thời gian chờ; không chặn sản phẩm khác.',
  },
  {
    key: 'CUST_CHANNEL',
    actor_type: 'CUSTOMER',
    feedback_scope: 'MARKETING_CHANNEL',
    label: 'Khách ngừng tiếp thị qua 1 kênh',
    desc: 'Thu hồi đồng ý tiếp thị cho kênh đã chọn; vẫn giữ quyền xử lý sự cố/CSKH.',
  },
  {
    key: 'CUST_ALL',
    actor_type: 'CUSTOMER',
    feedback_scope: 'MARKETING_ALL',
    label: 'Khách yêu cầu ngừng mọi tiếp thị',
    desc: 'Thu hồi đồng ý tiếp thị trên toàn bộ kênh; chỉ giữ liên hệ dịch vụ khi cần.',
  },
]

const CHANNELS = ['CALL', 'SMS', 'EMAIL', 'APP']

// YYYY-MM-DD in local time (toISOString would give yesterday early in the morning)
const localDay = (offset = 0) => {
  const d = new Date()
  d.setDate(d.getDate() + offset)
  return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-')
}

const labelClass = 'block text-[12.5px] font-semibold'
const fieldClass = 'w-full px-3 py-2 rounded-xl border text-[13px] focus:outline-none focus:border-[#1e4485]'

export default function RecommendationFeedbackModal(props) {
  return props.target ? <FeedbackForm {...props} /> : null
}

function FeedbackForm({ target, username, onClose, onSaved, showToast }) {
  const [mode, setMode] = useState(target.initialMode || 'REJECTED')
  const [scopeKey, setScopeKey] = useState('CUST_PRODUCT')
  const [channel, setChannel] = useState('CALL')
  const [reason, setReason] = useState('')
  const [followupDate, setFollowupDate] = useState(() => localDay(3))
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const rejecting = mode === 'REJECTED'

  const chosenScope = FEEDBACK_SCOPES.find((s) => s.key === scopeKey) || FEEDBACK_SCOPES[1]
  const isOptOut = rejecting && (chosenScope.feedback_scope === 'MARKETING_ALL' || chosenScope.feedback_scope === 'MARKETING_CHANNEL')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      const res = await api.saveRecommendationFeedback({
        cif: String(target.cif),
        username,
        action_type: mode,
        actor_type: rejecting ? chosenScope.actor_type : 'CUSTOMER',
        feedback_scope: rejecting ? chosenScope.feedback_scope : 'SCHEDULED_CALLBACK',
        channel: chosenScope.feedback_scope === 'MARKETING_CHANNEL' ? channel : '',
        decision_id: target.decision_id,
        product_code: target.product_code || '',
        product_name: target.product_name || 'Khuyến nghị NBO',
        reject_reason: rejecting ? (reason || (isOptOut ? chosenScope.label : '')) : '',
        followup_date: rejecting ? '' : followupDate,
        note: note.trim(),
        item_key: target.item_key || '',
      })
      showToast?.(
        isOptOut
          ? `Đã cập nhật ngừng tiếp thị cho ${target.full_name}`
          : rejecting
            ? `Đã ghi nhận phản hồi (${chosenScope.label}) cho ${target.full_name}`
            : `Đã hẹn liên hệ lại ${target.full_name} ngày ${fmtDate(followupDate)}`,
      )
      onSaved?.(res.feedback)
      onClose?.()
    } catch (err) {
      showToast?.(err.message, 'error')
      setSaving(false)
    }
  }

  const tabs = [
    { key: 'REJECTED', label: 'Từ chối / Ngừng tiếp thị', icon: ThumbsDown, color: T.errorDark },
    { key: 'FOLLOW_UP', label: 'Hẹn liên hệ lại', icon: CalendarClock, color: T.primary },
  ]

  return (
    <Modal
      open
      onClose={onClose}
      title="Phản hồi đề xuất AI & Quyền liên hệ"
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
          <>
            <fieldset className="space-y-1.5">
              <legend className={`${labelClass} mb-1.5`} style={{ color: T.textHeading }}>
                Chủ thể & phạm vi phản hồi *
              </legend>
              {FEEDBACK_SCOPES.map((s) => (
                <label
                  key={s.key}
                  className="w-full px-3 py-2 rounded-xl border text-[12.5px] cursor-pointer transition flex items-start gap-2.5"
                  style={{
                    borderColor: scopeKey === s.key ? T.primary : T.cardBorder,
                    backgroundColor: scopeKey === s.key ? T.primaryLight : T.cardBg,
                    color: T.textBody,
                  }}
                >
                  <input
                    type="radio"
                    name="feedback-scope"
                    checked={scopeKey === s.key}
                    onChange={() => setScopeKey(s.key)}
                    className="accent-[#1e4485] mt-0.5"
                  />
                  <span>
                    <strong className="block" style={{ color: T.textHeading }}>{s.label}</strong>
                    <span className="text-[11.5px]" style={{ color: T.textSecondary }}>{s.desc}</span>
                  </span>
                </label>
              ))}
            </fieldset>

            {chosenScope.feedback_scope === 'MARKETING_CHANNEL' && (
              <div className="space-y-1.5">
                <label htmlFor="feedback-channel" className={labelClass} style={{ color: T.textHeading }}>
                  Kênh ngừng tiếp thị *
                </label>
                <select
                  id="feedback-channel"
                  value={channel}
                  onChange={(e) => setChannel(e.target.value)}
                  className={fieldClass}
                  style={{ borderColor: T.cardBorder, color: T.textHeading, backgroundColor: T.cardBg }}
                >
                  {CHANNELS.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>
            )}

            {!isOptOut && (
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
            )}
          </>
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
            disabled={saving || (rejecting && !isOptOut && !reason)}
            className="px-4 py-2 rounded-xl text-[13px] font-bold text-white cursor-pointer disabled:opacity-50"
            style={{ backgroundColor: rejecting ? T.error : T.primary }}
          >
            {saving ? 'Đang lưu...' : isOptOut ? 'Xác nhận ngừng tiếp thị' : rejecting ? 'Xác nhận từ chối' : 'Lưu lịch hẹn'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
