import React, { useMemo, useState } from 'react'
import { FileText, RefreshCw, Search, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import VabSelect from '../components/VabSelect'
import { LEAD_STATUS_LABELS, SectionCard, T } from '../lib/theme'

const LEAD_STATUS_OPTIONS = [
  { value: 'NEW', label: 'Mới tạo' },
  { value: 'CONTACTED', label: 'Đã liên hệ' },
  { value: 'CONFIRMED_BY_RM', label: 'RM đã xác nhận' },
  { value: 'CONVERTED', label: 'Đã chốt' },
  { value: 'CLOSED', label: 'Đã đóng' },
]

export default function GovernanceView({
  leads,
  dashboard,
  policies,
  auditLogs,
  username,
  canDeleteLead = true,
  canUpdateLead = true,
  canFilterBranch = false,
  onReload,
  onDeleteLead,
  onOpenCustomer,
  onOpenPdfPage,
  showToast,
}) {
  const [policySearch, setPolicySearch] = useState('')
  const [leadBranch, setLeadBranch] = useState('ALL')
  const [statusFilter, setStatusFilter] = useState('ALL')

  const filteredLeads = useMemo(() => {
    return leads.filter((l) => {
      if (canFilterBranch && leadBranch !== 'ALL' && l.branch_id !== leadBranch) return false
      if (statusFilter !== 'ALL' && l.status !== statusFilter) return false
      return true
    })
  }, [leads, leadBranch, statusFilter, canFilterBranch])

  const handleStatusChange = async (lead, nextStatus) => {
    try {
      await api.updateLeadStatus(lead.lead_id, nextStatus, username)
      showToast?.(`Đã cập nhật Lead ${lead.lead_id} → ${LEAD_STATUS_LABELS[nextStatus] || nextStatus}`)
      onReload?.()
    } catch (err) {
      showToast?.(err.message || 'Không thể cập nhật trạng thái Lead', 'error')
    }
  }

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
        title={`Leads (${filteredLeads.length})`}
        action={
          <div className="flex items-center gap-2 flex-wrap">
            <VabSelect
              value={statusFilter}
              onChange={setStatusFilter}
              size="sm"
              align="right"
              menuMinWidth={160}
              options={[{ value: 'ALL', label: 'Tất cả trạng thái' }, ...LEAD_STATUS_OPTIONS]}
            />
            {canFilterBranch && (
              <VabSelect
                value={leadBranch}
                onChange={setLeadBranch}
                size="sm"
                align="right"
                menuMinWidth={170}
                options={[
                  { value: 'ALL', label: 'Tất cả chi nhánh' },
                  { value: 'HN01', label: 'HN01' },
                  { value: 'HN02', label: 'HN02' },
                  { value: 'HCM01', label: 'HCM01' },
                  { value: 'HCM02', label: 'HCM02' },
                  { value: 'DN01', label: 'DN01' },
                  { value: 'CT01', label: 'CT01' },
                ]}
              />
            )}
            <button
              type="button"
              onClick={() => onOpenPdfPage?.(1)}
              className="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-lg border cursor-pointer hover:bg-[#e8effa]"
              style={{ backgroundColor: T.primaryLight, borderColor: '#c7daf7', color: T.primaryDark }}
            >
              <FileText className="w-3.5 h-3.5" /> Quy định PDF
            </button>
            <button
              type="button"
              onClick={onReload}
              className="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-lg border cursor-pointer"
              style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
            >
              <RefreshCw className="w-3.5 h-3.5" /> Tải lại
            </button>
          </div>
        }
        bodyClassName="px-4 pb-4 pt-1"
      >
        {filteredLeads.length === 0 ? (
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
                  <th className="py-2.5 px-3 lbl">Chi nhánh</th>
                  <th className="py-2.5 px-3 lbl">Sản phẩm tư vấn</th>
                  <th className="py-2.5 px-3 lbl">Trạng thái</th>
                  <th className="py-2.5 px-3 lbl">Người tạo</th>
                  <th className="py-2.5 px-3 text-right" />
                </tr>
              </thead>
              <tbody>
                {filteredLeads.map((l) => (
                  <tr key={l.lead_id} className="hover:bg-[#f5f8fd] transition" style={{ borderBottom: `1px solid ${T.divider}` }}>
                    <td className="py-2.5 px-3 font-mono font-bold whitespace-nowrap" style={{ color: T.primaryDark }}>{l.lead_id}</td>
                    <td className="py-2.5 px-3 font-semibold cursor-pointer whitespace-nowrap" style={{ color: T.textHeading }} onClick={() => onOpenCustomer(l.cif)}>
                      {l.full_name} <span className="font-mono font-normal text-[#6c7f9c]">({l.cif})</span>
                    </td>
                    <td className="py-2.5 px-3 font-mono whitespace-nowrap" style={{ color: T.textSecondary }}>{l.branch_id}</td>
                    <td className="py-2.5 px-3" style={{ color: T.textBody }}>{l.product_name}</td>
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      {canUpdateLead ? (
                        <VabSelect
                          value={l.status}
                          onChange={(val) => handleStatusChange(l, val)}
                          size="sm"
                          menuMinWidth={160}
                          options={LEAD_STATUS_OPTIONS}
                        />
                      ) : (
                        <span className="px-2.5 py-0.5 rounded-full text-[10.5px] font-bold whitespace-nowrap" style={{ backgroundColor: T.successBg, color: T.successDark }}>
                          {LEAD_STATUS_LABELS[l.status] || l.status}
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap" style={{ color: T.textMuted }}>{l.created_by}</td>
                    <td className="py-2.5 px-3 text-right">
                      {canDeleteLead && (
                        <button
                          type="button"
                          onClick={() => onDeleteLead(l.lead_id)}
                          className="p-1 rounded-md hover:bg-[#fdecec] transition cursor-pointer"
                          style={{ color: T.error }}
                          title="Xóa Lead"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
    </div>
  )
}
