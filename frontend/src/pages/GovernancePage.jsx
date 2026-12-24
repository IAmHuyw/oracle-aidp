import React, { useMemo, useState } from 'react'
import {
  Briefcase,
  CheckCircle2,
  ChevronRight,
  Clock,
  Eye,
  FileText,
  RefreshCw,
  Search,
  TrendingUp,
} from 'lucide-react'
import VabSelect from '../components/VabSelect'
import LeadDetailDrawer, { slaBadgeStyle } from '../components/LeadDetailDrawer'
import { EmptyState, ErrorState, PaginationBar } from '../components/StatePrimitives'
import { KpiCard, LEAD_STATUS_LABELS, SectionCard, T } from '../lib/theme'

const LEAD_STATUS_OPTIONS = [
  { value: 'NEW', label: 'Mới tạo' },
  { value: 'CONFIRMED_BY_RM', label: 'RM đã xác nhận' },
  { value: 'CONTACTED', label: 'Đã liên hệ' },
  { value: 'INTERESTED', label: 'KH quan tâm' },
  { value: 'SUBMITTED', label: 'Đã nộp hồ sơ' },
  { value: 'CONVERTED', label: 'Đã chốt' },
  { value: 'CLOSED', label: 'Đã đóng' },
  { value: 'REVERSED', label: 'Đã đảo kết quả' },
]

const CLOSED_STATUSES = new Set(['CONVERTED', 'CLOSED', 'CANCELLED', 'REJECTED', 'REVERSED'])

function isLeadOpen(status) {
  return !CLOSED_STATUSES.has(String(status || '').toUpperCase())
}

function fmtLeadDate(raw) {
  if (!raw) return '—'
  const s = String(raw).replace('T', ' ').slice(0, 10)
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})/)
  return m ? `${m[3]}/${m[2]}/${m[1]}` : s
}

function statusPillTone(status) {
  const st = String(status || '').toUpperCase()
  if (st === 'CONVERTED') return { bg: T.successBg, fg: T.successDark }
  if (st === 'REVERSED') return { bg: T.errorBg, fg: T.errorDark }
  if (st === 'SUBMITTED' || st === 'INTERESTED') return { bg: T.blueBg, fg: T.blue }
  if (st === 'CONTACTED' || st === 'CONFIRMED_BY_RM') return { bg: T.warningBg, fg: T.warning }
  return { bg: T.grayBg, fg: T.grayText }
}

export default function GovernanceView({
  leads,
  loadError = null,
  username,
  canFilterBranch = false,
  onReload,
  onOpenCustomer,
  showToast,
}) {
  const [search, setSearch] = useState('')
  const [leadBranch, setLeadBranch] = useState('ALL')
  const [rmFilter, setRmFilter] = useState('ALL')
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [leadPage, setLeadPage] = useState(1)
  const [leadPageSize, setLeadPageSize] = useState(10)
  const [activeLeadId, setActiveLeadId] = useState(null)

  const allLeads = leads || []
  const loadFailed = Boolean(loadError) && allLeads.length === 0

  const availableLeadBranches = useMemo(() => {
    const ids = Array.from(new Set(allLeads.map((l) => l.branch_id).filter(Boolean))).sort()
    return ids.map((id) => ({ value: id, label: id }))
  }, [allLeads])

  const availableRms = useMemo(() => {
    const rms = Array.from(new Set(allLeads.map((l) => l.rm_name).filter(Boolean))).sort()
    return rms.map((rm) => ({ value: rm, label: rm }))
  }, [allLeads])

  const summary = useMemo(() => {
    const scoped = canFilterBranch && leadBranch !== 'ALL'
      ? allLeads.filter((l) => l.branch_id === leadBranch)
      : allLeads
    const total = scoped.length
    const open = scoped.filter((l) => isLeadOpen(l.status)).length
    const converted = scoped.filter((l) => String(l.status || '').toUpperCase() === 'CONVERTED').length
    const convRate = total > 0 ? ((converted / total) * 100).toFixed(1) : '0.0'
    return { total, open, converted, convRate }
  }, [allLeads, canFilterBranch, leadBranch])

  const filteredLeads = useMemo(() => {
    const q = search.trim().toLowerCase()
    return allLeads.filter((l) => {
      if (canFilterBranch && leadBranch !== 'ALL' && l.branch_id !== leadBranch) return false
      if (rmFilter !== 'ALL' && l.rm_name !== rmFilter) return false
      if (statusFilter === 'OPEN' && !isLeadOpen(l.status)) return false
      if (statusFilter !== 'ALL' && statusFilter !== 'OPEN' && l.status !== statusFilter) return false
      if (q) {
        const hay = `${l.lead_id || ''} ${l.full_name || ''} ${l.cif || ''} ${l.product_name || ''} ${l.rm_name || ''} ${l.transaction_ref || ''}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [allLeads, search, leadBranch, rmFilter, statusFilter, canFilterBranch])

  const hasFilters = Boolean(
    search.trim() || statusFilter !== 'ALL' || leadBranch !== 'ALL' || rmFilter !== 'ALL',
  )

  const totalLeadPages = Math.max(1, Math.ceil(filteredLeads.length / leadPageSize))
  const safeLeadPage = Math.min(leadPage, totalLeadPages)
  const pagedLeads = useMemo(() => {
    const start = (safeLeadPage - 1) * leadPageSize
    return filteredLeads.slice(start, start + leadPageSize)
  }, [filteredLeads, safeLeadPage, leadPageSize])

  return (
    <div className="space-y-5 fade-up">
      {/* Row 1: 4 Pipeline KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard
          compact
          label="Tổng Lead"
          value={loadFailed ? '—' : summary.total}
          icon={Briefcase}
          onClick={() => {
            setStatusFilter('ALL')
            setLeadPage(1)
          }}
        />
        <KpiCard
          compact
          label="Đang mở"
          value={loadFailed ? '—' : summary.open}
          icon={Clock}
          onClick={() => {
            setStatusFilter(statusFilter === 'OPEN' ? 'ALL' : 'OPEN')
            setLeadPage(1)
          }}
        />
        <KpiCard
          compact
          label="Đã chốt"
          value={loadFailed ? '—' : summary.converted}
          icon={CheckCircle2}
          onClick={() => {
            setStatusFilter(statusFilter === 'CONVERTED' ? 'ALL' : 'CONVERTED')
            setLeadPage(1)
          }}
        />
        <KpiCard
          compact
          label="Tỷ lệ chốt"
          value={loadFailed ? '—' : `${String(summary.convRate).replace('.', ',')}%`}
          icon={TrendingUp}
        />
      </div>

      {/* Row 2: Leads Table */}
      <SectionCard
        title={loadFailed ? 'Danh sách Lead' : `Danh sách Lead (${filteredLeads.length})`}
        action={
          <div className="flex items-center gap-2 flex-wrap">
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5" style={{ color: T.textLight }} />
              <input
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value)
                  setLeadPage(1)
                }}
                placeholder="Tìm mã Lead, KH, CIF..."
                className="pl-8 pr-3 py-1.5 text-[13px] rounded-lg border bg-white focus:border-[#1e4485] w-[230px]"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              />
            </div>
            <VabSelect
              value={statusFilter}
              onChange={(val) => {
                setStatusFilter(val)
                setLeadPage(1)
              }}
              size="sm"
              align="right"
              menuMinWidth={175}
              options={[
                { value: 'ALL', label: 'Tất cả trạng thái' },
                { value: 'OPEN', label: `Đang mở (${summary.open})` },
                ...LEAD_STATUS_OPTIONS,
              ]}
            />
            {availableRms.length > 1 && (
              <VabSelect
                value={rmFilter}
                onChange={(val) => {
                  setRmFilter(val)
                  setLeadPage(1)
                }}
                size="sm"
                align="right"
                menuMinWidth={185}
                options={[{ value: 'ALL', label: 'Tất cả RM' }, ...availableRms]}
              />
            )}
            {canFilterBranch && (
              <VabSelect
                value={leadBranch}
                onChange={(val) => {
                  setLeadBranch(val)
                  setLeadPage(1)
                }}
                size="sm"
                align="right"
                menuMinWidth={160}
                options={[{ value: 'ALL', label: 'Tất cả chi nhánh' }, ...availableLeadBranches]}
              />
            )}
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
        {loadFailed ? (
          <ErrorState title="Không tải được danh sách Lead" message={loadError} onRetry={onReload} compact />
        ) : filteredLeads.length === 0 ? (
          <EmptyState
            icon={FileText}
            title={hasFilters ? 'Không có Lead khớp bộ lọc' : 'Chưa có Lead nào'}
            description={hasFilters ? 'Thử xóa bộ lọc để xem lại.' : 'Các Lead do RM hoặc AI tạo sẽ hiển thị tại đây.'}
            actionLabel={hasFilters ? 'Xóa bộ lọc' : undefined}
            onAction={
              hasFilters
                ? () => {
                    setSearch('')
                    setStatusFilter('ALL')
                    setLeadBranch('ALL')
                    setRmFilter('ALL')
                    setLeadPage(1)
                  }
                : undefined
            }
            compact
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-[13px] text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                  <th className="py-2.5 px-2.5 lbl">Mã Lead</th>
                  <th className="py-2.5 px-2.5 lbl">Khách hàng</th>
                  <th className="py-2.5 px-2.5 lbl">Sản phẩm</th>
                  <th className="py-2.5 px-2.5 lbl">RM</th>
                  <th className="py-2.5 px-2 lbl">SLA</th>
                  <th className="py-2.5 px-2.5 lbl">Trạng thái</th>
                  <th className="py-2.5 px-2.5 lbl">Ngày tạo</th>
                  <th className="py-2.5 px-2.5 text-right lbl vab-sticky-action">Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {pagedLeads.map((l) => {
                  const tone = statusPillTone(l.status)
                  const sla = slaBadgeStyle(l.sla_status)
                  const hasSlaLabel = Boolean(l.sla_label && l.sla_label !== '-' && l.sla_label !== '—')
                  const hasNext = (l.allowed_next_statuses || []).length > 0
                  return (
                    <tr
                      key={l.lead_id}
                      onClick={() => setActiveLeadId(l.lead_id)}
                      className="hover:bg-[#f5f8fd] transition cursor-pointer"
                      style={{ borderBottom: `1px solid ${T.divider}` }}
                    >
                      <td className="py-3 px-2.5 tabular-nums font-semibold whitespace-nowrap" style={{ color: T.primaryDark }}>
                        {l.lead_id}
                      </td>
                      <td className="py-3 px-2.5 whitespace-nowrap">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation()
                            onOpenCustomer(l.cif)
                          }}
                          className="font-semibold cursor-pointer hover:underline"
                          style={{ color: T.textHeading }}
                        >
                          {l.full_name} <span className="tabular-nums font-normal text-[12px]" style={{ color: T.textMuted }}>({l.cif})</span>
                        </button>
                      </td>
                      <td className="py-3 px-2.5 truncate max-w-[180px]" style={{ color: T.textBody }} title={l.product_name}>
                        {l.product_name}
                      </td>
                      <td className="py-3 px-2.5 whitespace-nowrap" style={{ color: T.textSecondary }}>
                        {l.rm_name || l.created_by}
                      </td>
                      <td className="py-3 px-2 whitespace-nowrap">
                        {hasSlaLabel ? (
                          <span
                            className="inline-flex px-2 py-0.5 rounded-md text-[12px] font-semibold"
                            style={{ backgroundColor: sla.bg, color: sla.fg }}
                          >
                            {l.sla_label}
                          </span>
                        ) : (
                          <span style={{ color: T.textMuted }}>—</span>
                        )}
                      </td>
                      <td className="py-3 px-2.5 whitespace-nowrap">
                        <span
                          className="inline-flex items-center px-2 py-0.5 rounded-md text-[12px] font-semibold whitespace-nowrap"
                          style={{ backgroundColor: tone.bg, color: tone.fg }}
                        >
                          {LEAD_STATUS_LABELS[l.status] || l.status}
                        </span>
                      </td>
                      <td className="py-3 px-2.5 whitespace-nowrap tabular-nums" style={{ color: T.textMuted }}>
                        {fmtLeadDate(l.created_at)}
                      </td>
                      <td className="py-3 px-2.5 text-right whitespace-nowrap vab-sticky-action">
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation()
                              setActiveLeadId(l.lead_id)
                            }}
                            className="inline-flex items-center gap-0.5 px-2.5 py-1 rounded-lg border bg-white text-[12px] font-semibold cursor-pointer hover:bg-[#e8effa]"
                            style={{ borderColor: T.cardBorder, color: hasNext ? T.primaryDark : T.textSecondary }}
                          >
                            {hasNext ? 'Xử lý' : 'Chi tiết'} <ChevronRight className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation()
                              onOpenCustomer(l.cif)
                            }}
                            className="w-7 h-7 rounded-lg hover:bg-[#e8effa] flex items-center justify-center transition cursor-pointer"
                            style={{ color: T.textSecondary }}
                            title="Xem hồ sơ khách hàng"
                            aria-label="Xem hồ sơ khách hàng"
                          >
                            <Eye className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
        {filteredLeads.length > 0 && (
          <PaginationBar
            page={safeLeadPage}
            pageSize={leadPageSize}
            total={filteredLeads.length}
            onPageChange={setLeadPage}
            onPageSizeChange={setLeadPageSize}
            itemLabel="Lead"
            className="px-0 pt-3 pb-0 mt-2"
          />
        )}
      </SectionCard>

      <LeadDetailDrawer
        leadId={activeLeadId}
        username={username}
        onClose={() => setActiveLeadId(null)}
        onUpdated={() => onReload?.()}
        onOpenCustomer={onOpenCustomer}
        showToast={showToast}
      />
    </div>
  )
}
