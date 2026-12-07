import React from 'react'
import { X } from 'lucide-react'
import { T } from '../lib/theme'

export function AidpShareModal({
  open,
  onClose,
  status,
  shareName,
  setShareName,
  shareText,
  setShareText,
  shareMsg,
  onConnect,
}) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4" onClick={onClose}>
      <div
        className="bg-white rounded-2xl max-w-lg w-full p-5 shadow-2xl space-y-3.5 border fade-up"
        style={{ borderColor: T.cardBorder }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="w-1 h-4.5 rounded-xs" style={{ backgroundColor: T.primary }} />
            <h3 className="font-extrabold text-[15px]" style={{ color: T.textHeading }}>
              Kết nối Oracle AIDP (Delta Sharing)
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-lg hover:bg-[#f5f8fd] cursor-pointer"
            style={{ color: T.textMuted }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div
          className="text-xs rounded-xl p-3 border leading-relaxed"
          style={{
            backgroundColor: status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? T.successBg : T.warmBg,
            borderColor: status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? '#b8e4cf' : T.cardBorder,
            color: status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? T.successDark : T.textBody,
          }}
        >
          {status?.message}
        </div>

        <div className="space-y-2.5">
          <input
            value={shareName}
            onChange={(e) => setShareName(e.target.value)}
            placeholder="Tên Share trên AIDP"
            className="w-full text-xs border rounded-xl px-3.5 py-2 font-mono focus:outline-none focus:border-[#1e4485]"
            style={{ borderColor: T.cardBorder }}
          />
          <textarea
            rows={5}
            value={shareText}
            onChange={(e) => setShareText(e.target.value)}
            placeholder="Dán JSON từ file .share (endpoint & bearerToken)..."
            className="w-full text-xs border rounded-xl p-3 font-mono focus:outline-none focus:border-[#1e4485]"
            style={{ borderColor: T.cardBorder }}
          />
        </div>

        {shareMsg && (
          <div
            className="text-xs p-2.5 rounded-xl font-medium"
            style={{
              backgroundColor: shareMsg.ok ? T.successBg : T.errorBg,
              color: shareMsg.ok ? T.successDark : T.errorDark,
            }}
          >
            {shareMsg.text}
          </div>
        )}

        <div className="flex justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-2 text-xs font-semibold rounded-xl border cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
          >
            Đóng
          </button>
          <button
            type="button"
            onClick={onConnect}
            disabled={!shareText.trim()}
            className="px-4 py-2 text-xs font-bold rounded-xl text-white disabled:opacity-40 cursor-pointer"
            style={{ backgroundColor: T.primary }}
          >
            Kết nối Live
          </button>
        </div>
      </div>
    </div>
  )
}

export function LeadConfirmationModal({ leadModal, setLeadModal, leadSaving, onConfirm }) {
  if (!leadModal) return null
  return (
    <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4" onClick={() => setLeadModal(null)}>
      <div
        className="bg-white rounded-2xl max-w-md w-full p-5 shadow-2xl space-y-3.5 border fade-up"
        style={{ borderColor: T.cardBorder }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="w-1 h-4.5 rounded-xs" style={{ backgroundColor: T.primary }} />
            <h3 className="font-extrabold text-[15px]" style={{ color: T.textHeading }}>
              Xác nhận Tạo Lead
            </h3>
          </div>
          <button
            type="button"
            onClick={() => setLeadModal(null)}
            className="p-1 rounded-lg hover:bg-[#f5f8fd] cursor-pointer"
            style={{ color: T.textMuted }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="space-y-2.5 text-xs">
          <div>
            <div className="lbl mb-1">Khách hàng</div>
            <input
              disabled
              value={`${leadModal.full_name} (CIF ${leadModal.cif})`}
              className="w-full px-3.5 py-2 rounded-xl border font-semibold"
              style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textHeading }}
            />
          </div>
          <div>
            <div className="lbl mb-1">Sản phẩm đề xuất (NBO)</div>
            <input
              value={leadModal.product_name}
              onChange={(e) => setLeadModal({ ...leadModal, product_name: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border focus:outline-none focus:border-[#1e4485]"
              style={{ borderColor: T.cardBorder, color: T.textHeading }}
            />
          </div>
          <div>
            <div className="lbl mb-1">Ghi chú</div>
            <textarea
              rows={3}
              value={leadModal.notes}
              onChange={(e) => setLeadModal({ ...leadModal, notes: e.target.value })}
              className="w-full px-3.5 py-2 rounded-xl border focus:outline-none focus:border-[#1e4485]"
              style={{ borderColor: T.cardBorder, color: T.textBody }}
            />
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={() => setLeadModal(null)}
            className="px-3.5 py-2 text-xs font-semibold rounded-xl border cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
          >
            Hủy
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={leadSaving}
            className="px-4 py-2 text-xs font-bold rounded-xl text-white disabled:opacity-40 cursor-pointer"
            style={{ backgroundColor: T.primary }}
          >
            {leadSaving ? 'Đang lưu...' : 'Xác nhận lưu Lead'}
          </button>
        </div>
      </div>
    </div>
  )
}
