import React from 'react'
import { T } from '../lib/theme'
import { Modal } from './OverlayPrimitives'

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
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Kết nối Oracle AIDP (Delta Sharing)"
      accent
      maxWidthClass="max-w-lg"
      contentClassName="px-5 pb-5 space-y-3.5"
    >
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

      <div className="space-y-3">
        <div>
          <label htmlFor="aidp-share-name" className="lbl block mb-1">
            Tên Share trên AIDP
          </label>
          <input
            id="aidp-share-name"
            value={shareName}
            onChange={(e) => setShareName(e.target.value)}
            placeholder="VD: user01_vietabank_nbo_share"
            className="w-full text-xs border rounded-xl px-3.5 py-2 font-mono focus:border-[#1e4485]"
            style={{ borderColor: T.cardBorder }}
          />
        </div>
        <div>
          <label htmlFor="aidp-share-json" className="lbl block mb-1">
            Cấu hình JSON (.share)
          </label>
          <textarea
            id="aidp-share-json"
            rows={5}
            value={shareText}
            onChange={(e) => setShareText(e.target.value)}
            placeholder="Dán JSON từ file .share (endpoint & bearerToken)..."
            className="w-full text-xs border rounded-xl p-3 font-mono focus:border-[#1e4485]"
            style={{ borderColor: T.cardBorder }}
          />
        </div>
      </div>

      {shareMsg && (
        <div
          role={shareMsg.ok ? 'status' : 'alert'}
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
          Kết nối
        </button>
      </div>
    </Modal>
  )
}

export function LeadConfirmationModal({ leadModal, setLeadModal, leadSaving, onConfirm }) {
  return (
    <Modal
      open={Boolean(leadModal)}
      onClose={() => setLeadModal(null)}
      title="Tạo Lead"
      accent
      maxWidthClass="max-w-md"
      contentClassName="px-5 pb-5 space-y-3.5"
    >
      {leadModal && (
        <>
          <div className="space-y-3 text-[13px]">
            <div>
              <label htmlFor="lead-customer" className="lbl block mb-1">
                Khách hàng
              </label>
              <input
                id="lead-customer"
                disabled
                value={`${leadModal.full_name} (CIF ${leadModal.cif})`}
                className="w-full px-3.5 py-2 rounded-xl border font-semibold"
                style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textHeading }}
              />
            </div>
            <div>
              <label htmlFor="lead-product" className="lbl block mb-1">
                Sản phẩm đề xuất
              </label>
              <input
                id="lead-product"
                data-autofocus
                value={leadModal.product_name}
                onChange={(e) => setLeadModal({ ...leadModal, product_name: e.target.value })}
                className="w-full px-3.5 py-2 rounded-xl border focus:border-[#1e4485]"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              />
            </div>
            <div>
              <label htmlFor="lead-notes" className="lbl block mb-1">
                Ghi chú
              </label>
              <textarea
                id="lead-notes"
                rows={3}
                value={leadModal.notes}
                onChange={(e) => setLeadModal({ ...leadModal, notes: e.target.value })}
                className="w-full px-3.5 py-2 rounded-xl border focus:border-[#1e4485]"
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
              {leadSaving ? 'Đang lưu...' : 'Tạo Lead'}
            </button>
          </div>
        </>
      )}
    </Modal>
  )
}
