import React, { useMemo, useState } from 'react'
import { FileText, RefreshCw, Search, Shield, Trash2 } from 'lucide-react'
import { fmtVnd, LEAD_STATUS_LABELS, RECON_LABELS, SectionCard, T } from '../theme'

export default function GovernanceView({
  leads,
  dashboard,
  policies,
  auditLogs,
  onReload,
  onDeleteLead,
  onOpenCustomer,
  onOpenPdfPage,
}) {
  const [policySearch, setPolicySearch] = useState('')

  const filteredPolicies = useMemo(() => {
    const q = policySearch.trim().toLowerCase()
    if (!q) return policies
    return policies.filter(
      (p) => p.title.toLowerCase().includes(q) || p.content.toLowerCase().includes(q)
    )
  }, [policies, policySearch])

  return (
    <div className="space-y-4 fade-up">
      {/* Leads Table */}
      <SectionCard
        title={`Leads (${leads.length})`}
        action={
          <button
            type="button"
            onClick={onReload}
            className="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-lg border cursor-pointer"
            style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
          >
            <RefreshCw className="w-3.5 h-3.5" /> Tải lại
          </button>
        }
        bodyClassName="px-4 pb-4 pt-1"
      >
        {leads.length === 0 ? (
          <div className="text-xs py-6 text-center rounded-xl border border-dashed" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textMuted }}>
            Chưa có Lead.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                  <th className="py-2.5 px-3 lbl">Mã Lead</th>
                  <th className="py-2.5 px-3 lbl">Khách hàng</th>
                  <th className="py-2.5 px-3 lbl">Sản phẩm tư vấn</th>
                  <th className="py-2.5 px-3 lbl">Trạng thái</th>
                  <th className="py-2.5 px-3 lbl">Người duyệt</th>
                  <th className="py-2.5 px-3 text-right" />
                </tr>
              </thead>
              <tbody>
                {leads.map((l) => (
                  <tr key={l.lead_id} className="hover:bg-[#faf7f1] transition" style={{ borderBottom: `1px solid ${T.divider}` }}>
                    <td className="py-2.5 px-3 font-mono font-bold" style={{ color: T.primaryDark }}>{l.lead_id}</td>
                    <td className="py-2.5 px-3 font-semibold cursor-pointer" style={{ color: T.textHeading }} onClick={() => onOpenCustomer(l.cif)}>
                      {l.full_name} <span className="font-mono font-normal text-[#8a8175]">({l.cif})</span>
                    </td>
                    <td className="py-2.5 px-3" style={{ color: T.textBody }}>{l.product_name}</td>
                    <td className="py-2.5 px-3">
                      <span className="px-2.5 py-0.5 rounded-full text-[10.5px] font-bold" style={{ backgroundColor: T.successBg, color: T.successDark }}>
                        {LEAD_STATUS_LABELS[l.status] || l.status}
                      </span>
                    </td>
                    <td className="py-2.5 px-3" style={{ color: T.textMuted }}>{l.created_by}</td>
                    <td className="py-2.5 px-3 text-right">
                      <button
                        type="button"
                        onClick={() => onDeleteLead(l.lead_id)}
                        className="p-1 rounded-md hover:bg-[#fbe7e1] transition cursor-pointer"
                        style={{ color: T.error }}
                        title="Xóa Lead"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      {/* Audit Log (Phase 2 Governance) */}
      <SectionCard
        title={`Nhật ký Kiểm toán — Audit Log (${auditLogs.length})`}
        subtitle="Ghi nhận thao tác tạo/xóa Lead, lưu Smart Note AI, Phân công RM, Export báo cáo"
        bodyClassName="px-4 pb-4 pt-1"
      >
        {auditLogs.length === 0 ? (
          <div className="text-xs py-5 text-center rounded-xl border border-dashed" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textMuted }}>
            Chưa có bản ghi kiểm toán nào trong phiên làm việc.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                  <th className="py-2 px-3 lbl">Thời gian</th>
                  <th className="py-2 px-3 lbl">Tài khoản</th>
                  <th className="py-2 px-3 lbl">Hành động</th>
                  <th className="py-2 px-3 lbl">CIF</th>
                  <th className="py-2 px-3 lbl">Chi tiết</th>
                </tr>
              </thead>
              <tbody>
                {auditLogs.slice(0, 15).map((log) => (
                  <tr key={log.id} style={{ borderBottom: `1px solid ${T.divider}` }}>
                    <td className="py-2 px-3 font-mono text-[11px]" style={{ color: T.textMuted }}>{log.created_at}</td>
                    <td className="py-2 px-3 font-bold" style={{ color: T.textHeading }}>
                      <span className="inline-flex items-center gap-1">
                        <Shield className="w-3 h-3" style={{ color: T.primary }} />
                        {log.username}
                      </span>
                    </td>
                    <td className="py-2 px-3">
                      <span className="px-2 py-0.5 rounded-md text-[10.5px] font-bold" style={{ backgroundColor: T.blueBg, color: T.blue }}>
                        {log.action}
                      </span>
                    </td>
                    <td className="py-2 px-3 font-mono">{log.target_cif || '—'}</td>
                    <td className="py-2 px-3" style={{ color: T.textBody }}>{log.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      {/* Core vs CRM Reconciliation */}
      {dashboard && (
        <SectionCard title={`Đối soát Core – CRM (${dashboard.reconciliation_list.length})`} bodyClassName="px-4 pb-4 pt-1">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                  <th className="py-2.5 px-3 lbl">CIF</th>
                  <th className="py-2.5 px-3 lbl">Họ tên</th>
                  <th className="py-2.5 px-3 lbl">Loại sai lệch</th>
                  <th className="py-2.5 px-3 lbl text-right">Số dư Core</th>
                  <th className="py-2.5 px-3 lbl text-right">Số dư CRM</th>
                  <th className="py-2.5 px-3 lbl text-right">Chênh lệch</th>
                </tr>
              </thead>
              <tbody>
                {dashboard.reconciliation_list.map((r) => (
                  <tr
                    key={r.cif}
                    onClick={() => onOpenCustomer(r.cif)}
                    className="cursor-pointer hover:bg-[#faf7f1] transition"
                    style={{ borderBottom: `1px solid ${T.divider}` }}
                  >
                    <td className="py-2.5 px-3 font-mono font-bold" style={{ color: T.textHeading }}>{r.cif}</td>
                    <td className="py-2.5 px-3 font-semibold" style={{ color: T.textBody }}>{r.full_name}</td>
                    <td className="py-2.5 px-3">
                      <span className="px-2.5 py-0.5 rounded-full text-[10.5px] font-bold" style={{ backgroundColor: T.warningBg, color: T.warning }}>
                        {RECON_LABELS[r.recon_status] || r.recon_status}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-right tabular-nums" style={{ color: T.textBody }}>
                      {r.core_balance != null ? fmtVnd(r.core_balance) : '—'}
                    </td>
                    <td className="py-2.5 px-3 text-right tabular-nums" style={{ color: T.textBody }}>
                      {fmtVnd(r.crm_balance)}
                    </td>
                    <td className="py-2.5 px-3 text-right tabular-nums font-bold" style={{ color: T.error }}>
                      {fmtVnd(r.balance_diff)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      )}

      {/* Policy PDF Knowledge Base */}
      <SectionCard
        title={`Quy định VietABank PDF (${policies.length} Điều)`}
        action={
          <div className="flex items-center gap-2">
            <div className="relative w-48">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-2" style={{ color: T.textLight }} />
              <input
                value={policySearch}
                onChange={(e) => setPolicySearch(e.target.value)}
                placeholder="Tìm điều khoản..."
                className="w-full pl-8 pr-2.5 py-1.5 text-xs rounded-lg border bg-[#faf7f1] focus:bg-white focus:outline-none"
                style={{ borderColor: T.cardBorder }}
              />
            </div>
            <button
              type="button"
              onClick={() => onOpenPdfPage(1)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold text-white transition hover:opacity-95 cursor-pointer shrink-0"
              style={{ backgroundColor: T.primary }}
            >
              <FileText className="w-3.5 h-3.5" />
              Xem file PDF
            </button>
          </div>
        }
        bodyClassName="px-4 pb-4 pt-1 space-y-2"
      >
        {filteredPolicies.map((art, i) => (
          <details key={i} className="rounded-xl border px-3.5 py-2.5 text-xs" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
            <summary className="cursor-pointer font-bold flex items-center justify-between gap-2" style={{ color: T.textHeading }}>
              <span className="flex items-center gap-2">
                <FileText className="w-3.5 h-3.5 shrink-0" style={{ color: T.primaryDark }} />
                {art.title}
              </span>
              <button
                type="button"
                onClick={(e) => {
                  e.preventDefault()
                  e.stopPropagation()
                  onOpenPdfPage(art.page || 1)
                }}
                className="text-[11px] font-semibold px-2 py-0.5 rounded-md border shrink-0 transition hover:bg-[#fbeccd] cursor-pointer"
                style={{ backgroundColor: '#ffffff', borderColor: T.cardBorder, color: T.primaryDark }}
              >
                Trang {art.page}
              </button>
            </summary>
            <p className="mt-2.5 pt-2.5 whitespace-pre-line leading-relaxed" style={{ borderTop: `1px solid ${T.cardBorder}`, color: T.textSecondary }}>
              {art.content}
            </p>
          </details>
        ))}
      </SectionCard>
    </div>
  )
}
