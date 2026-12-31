import React, { useMemo, useState } from 'react'
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  FileEdit,
  Phone,
  Search,
  Sparkles,
  Star,
  UserCheck,
  Users,
  Wallet,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
import { fmtDate, branchLabel } from '../lib/format'
import VabSelect from '../components/VabSelect'
import { Modal } from '../components/OverlayPrimitives'
import { EmptyState, ErrorState, PaginationBar, TableSkeleton } from '../components/StatePrimitives'
import {
  avatarColor,
  fmtBn,
  getInitials,
  KpiCard,
  SectionCard,
  SegmentPill,
  T,
} from '../lib/theme'

const KPI_STYLE = {
  amber: { icon: Users },
  green: { icon: Wallet },
  blue: { icon: Star },
  red: { icon: AlertTriangle },
}

export default function CustomerListView({
  username,
  customerListData,
  error = null,
  onRetry,
  page: controlledPage,
  setPage: setControlledPage,
  pageSize: controlledPageSize,
  setPageSize: setControlledPageSize,
  canCreateLead = true,
  canCreateSmartNote = true,
  canAssignRm = true,
  canFilterBranch = true,
  canExport = true,
  search,
  setSearch,
  segmentFilter,
  setSegmentFilter,
  branchFilter,
  setBranchFilter,
  rmFilter,
  setRmFilter,
  careFilter,
  setCareFilter,
  suppressedOnly,
  setSuppressedOnly,
  onOpenCustomer,
  onOpenSmartNoteFor,
  onAskAiForCustomer,
  onReload,
  showToast,
}) {
  const customers = customerListData?.customers || []
  const totalCustomers = customerListData?.total ?? customers.length
  const summaryKpis = customerListData?.summary_kpis || []
  const filterOptions = customerListData?.filter_options || { branches: [], rms: [] }
  const filteredAumBn = customerListData?.filtered_aum_bn || 0

  const [selectedCifs, setSelectedCifs] = useState(new Set())
  const [internalPage, setInternalPage] = useState(1)
  const [internalPageSize, setInternalPageSize] = useState(10)
  const page = controlledPage ?? internalPage
  const setPage = setControlledPage ?? setInternalPage
  const pageSize = controlledPageSize ?? internalPageSize
  const setPageSize = setControlledPageSize ?? setInternalPageSize
  const isServerPaginated = controlledPage !== undefined && customerListData?.total !== undefined

  // Modals: Bulk Note / Bulk Assign RM
  const [showBulkNoteModal, setShowBulkNoteModal] = useState(false)
  const [bulkNoteText, setBulkNoteText] = useState('')
  const [showBulkRmModal, setShowBulkRmModal] = useState(false)
  const [bulkRmName, setBulkRmName] = useState('')
  const [bulkRmManual, setBulkRmManual] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  const totalPages = Math.max(1, Math.ceil(totalCustomers / pageSize))
  const safePage = Math.min(page, totalPages)
  const pagedCustomers = useMemo(() => {
    if (isServerPaginated) return customers
    const start = (safePage - 1) * pageSize
    return customers.slice(start, start + pageSize)
  }, [customers, safePage, pageSize, isServerPaginated])

  const allOnPageSelected =
    pagedCustomers.length > 0 && pagedCustomers.every((c) => selectedCifs.has(String(c.cif)))

  const toggleAllOnPage = () => {
    const next = new Set(selectedCifs)
    if (allOnPageSelected) {
      pagedCustomers.forEach((c) => next.delete(String(c.cif)))
    } else {
      pagedCustomers.forEach((c) => next.add(String(c.cif)))
    }
    setSelectedCifs(next)
  }

  const toggleOne = (cif) => {
    const key = String(cif)
    const next = new Set(selectedCifs)
    if (next.has(key)) next.delete(key)
    else next.add(key)
    setSelectedCifs(next)
  }

  const exportUrl = api.exportCustomersUrl({
    username,
    search,
    segment: segmentFilter,
    branch_id: branchFilter,
    rm_name: rmFilter,
    care_status: careFilter,
    suppressed_only: suppressedOnly,
    ...(selectedCifs.size > 0 ? { cifs: Array.from(selectedCifs).join(',') } : {}),
  })

  const hasActiveFilters = Boolean(
    search.trim() ||
      segmentFilter !== 'ALL' ||
      branchFilter !== 'ALL' ||
      rmFilter !== 'ALL' ||
      careFilter !== 'ALL' ||
      suppressedOnly
  )

  const resetAllFilters = () => {
    setSearch('')
    setSegmentFilter('ALL')
    setBranchFilter('ALL')
    setRmFilter('ALL')
    setCareFilter('ALL')
    setSuppressedOnly(false)
    setPage(1)
  }

  if (!customerListData) {
    if (error) {
      return <ErrorState title="Không tải được Danh sách khách hàng" message={error} onRetry={onRetry} />
    }
    return <TableSkeleton rows={6} kpiCount={4} label="Đang tải Danh sách khách hàng" />
  }

  const handleBulkNote = async () => {
    if (!bulkNoteText.trim() || selectedCifs.size === 0) return
    setSubmitting(true)
    try {
      const res = await api.bulkNote({
        username,
        cifs: Array.from(selectedCifs),
        note: bulkNoteText.trim(),
      })
      showToast?.(`Đã lưu ghi chú hàng loạt cho ${res.updated} khách hàng`)
      setBulkNoteText('')
      setShowBulkNoteModal(false)
      setSelectedCifs(new Set())
      await onReload?.()
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setSubmitting(false)
    }
  }

  const handleBulkAssignRm = async () => {
    if (!bulkRmName.trim() || selectedCifs.size === 0) return
    setSubmitting(true)
    try {
      const res = await api.bulkAssignRm({
        username,
        cifs: Array.from(selectedCifs),
        rm_name: bulkRmName.trim(),
      })
      showToast?.(`Đã phân công RM ${res.rm_name} cho ${res.updated} khách hàng`)
      setShowBulkRmModal(false)
      setBulkRmName('')
      setBulkRmManual(false)
      setSelectedCifs(new Set())
      await onReload?.()
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-6 fade-up">
      {/* Row 1: 5 KPI Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-3">
        {summaryKpis.map((k) => {
          const st = KPI_STYLE[k.tone] || KPI_STYLE.amber
          const fmtVal = typeof k.value === 'string' ? k.value.replace('.', ',') : k.value
          const fmtDelta = !k.urgent && typeof k.delta === 'string' ? k.delta.replace('.', ',') : undefined
          const cleanSub = String(k.sub || '').replace(/\bMoM\b/g, 'so với tháng trước')
          return (
            <KpiCard
              key={k.key}
              label={k.label}
              value={fmtVal}
              delta={fmtDelta}
              compare={cleanSub}
              pill={k.urgent ? 'Cần xử lý gấp' : undefined}
              pillTone={k.urgent ? 'error' : 'success'}
              icon={st.icon}
              urgent={k.urgent}
              onClick={
                k.key === 'care'
                  ? () => {
                      setCareFilter(careFilter === 'NEED_CARE' ? 'ALL' : 'NEED_CARE')
                      setPage(1)
                    }
                  : k.key === 'priority'
                  ? () => {
                      setSegmentFilter(segmentFilter === 'Priority' ? 'ALL' : 'Priority')
                      setPage(1)
                    }
                  : undefined
              }
            />
          )
        })}
      </div>

      {/* Main Card: Clean Header + Single-Row Filter Toolbar + Table */}
      <SectionCard
        title={`Danh sách khách hàng (${totalCustomers.toLocaleString('vi-VN')})`}
        action={
          canExport ? (
            <a
              href={exportUrl}
              download
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-[12.5px] font-semibold bg-white hover:bg-[#f5f8fd] transition"
              style={{ borderColor: T.cardBorder, color: T.textSecondary }}
            >
              <Download className="w-3.5 h-3.5" />
              Xuất Excel
            </a>
          ) : null
        }
        bodyClassName="p-0"
      >
        {/* Filter Bar — stays on 1 clean row at 1280px & 1440px */}
        <div className="px-4 py-3 flex flex-wrap items-center gap-2" style={{ borderTop: `1px solid ${T.divider}`, borderBottom: `1px solid ${T.divider}` }}>
          <div className="relative w-full sm:w-auto flex-1 min-w-[200px] sm:max-w-[260px]">
            <Search className="w-3.5 h-3.5 absolute left-3 top-2.5" style={{ color: T.textLight }} />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
              placeholder="Tìm tên, CIF, SĐT..."
              className="w-full pl-8 pr-3 py-1.5 text-[13px] rounded-lg border bg-[#f5f8fd] focus:bg-white focus:border-[#1e4485]"
              style={{ borderColor: T.cardBorder, color: T.textHeading }}
            />
          </div>

          <VabSelect
            value={segmentFilter}
            onChange={(val) => {
              setSegmentFilter(val)
              setPage(1)
            }}
            size="sm"
            menuMinWidth={165}
            options={[
              { value: 'ALL', label: 'Phân khúc: Tất cả' },
              { value: 'Priority', label: 'Priority' },
              { value: 'Affluent', label: 'Affluent' },
              { value: 'SME', label: 'SME' },
              { value: 'Mass', label: 'Mass' },
            ]}
          />

          <VabSelect
            value={careFilter}
            onChange={(val) => {
              setCareFilter(val)
              setPage(1)
            }}
            size="sm"
            menuMinWidth={190}
            options={[
              { value: 'ALL', label: 'Trạng thái: Tất cả' },
              { value: 'NEED_CARE', label: 'Cần chăm sóc / Sự cố' },
              { value: 'FOLLOW_UP', label: 'Hỏi thăm sau hạ nhiệt' },
              { value: 'STABLE', label: 'Ổn định' },
            ]}
          />

          {canFilterBranch && (
            <VabSelect
              value={branchFilter}
              onChange={(val) => {
                setBranchFilter(val)
                setPage(1)
              }}
              size="sm"
              menuMinWidth={195}
              options={[
                { value: 'ALL', label: 'Chi nhánh: Tất cả' },
                ...(filterOptions.branches || []).map((b) => ({
                  value: b.id,
                  label: branchLabel(b),
                })),
              ]}
            />
          )}

          <VabSelect
            value={rmFilter}
            onChange={(val) => {
              setRmFilter(val)
              setPage(1)
            }}
            size="sm"
            searchable
            searchPlaceholder="Tìm RM phụ trách..."
            menuMinWidth={205}
            className="max-w-[175px]"
            options={[
              { value: 'ALL', label: 'RM: Tất cả' },
              ...(filterOptions.rms || []).map((rm) => ({
                value: rm,
                label: rm,
              })),
            ]}
          />

          <label
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-[12.5px] font-medium cursor-pointer select-none whitespace-nowrap"
            style={{
              backgroundColor: suppressedOnly ? T.errorBg : T.cardBg,
              borderColor: suppressedOnly ? '#eab7aa' : T.cardBorder,
              color: suppressedOnly ? T.errorDark : T.textSecondary,
            }}
          >
            <input
              type="checkbox"
              checked={suppressedOnly}
              onChange={(e) => {
                setSuppressedOnly(e.target.checked)
                setPage(1)
              }}
              className="accent-[#ec2227]"
            />
            Chặn bán
          </label>
        </div>

        {/* Active Filter Chips Bar — prevents hidden/sticky filters when jumping from Dashboard */}
        {hasActiveFilters && (
          <div
            className="px-4 py-2 flex items-center gap-1.5 flex-wrap text-xs"
            style={{ backgroundColor: T.warmBg, borderBottom: `1px solid ${T.divider}` }}
          >
            <span className="font-semibold mr-1" style={{ color: T.textMuted }}>
              Đang lọc:
            </span>
            {search.trim() && (
              <button
                type="button"
                onClick={() => {
                  setSearch('')
                  setPage(1)
                }}
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border font-semibold bg-white cursor-pointer hover:opacity-85"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              >
                Từ khóa: "{search.trim()}" <X className="w-3 h-3" />
              </button>
            )}
            {segmentFilter !== 'ALL' && (
              <button
                type="button"
                onClick={() => {
                  setSegmentFilter('ALL')
                  setPage(1)
                }}
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border font-semibold bg-white cursor-pointer hover:opacity-85"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              >
                Phân khúc: {segmentFilter} <X className="w-3 h-3" />
              </button>
            )}
            {careFilter !== 'ALL' && (
              <button
                type="button"
                onClick={() => {
                  setCareFilter('ALL')
                  setPage(1)
                }}
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border font-semibold bg-white cursor-pointer hover:opacity-85"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              >
                Chăm sóc: {careFilter === 'NEED_CARE' ? 'Cần chăm sóc' : careFilter === 'FOLLOW_UP' ? 'Hỏi thăm sau hạ nhiệt' : 'Ổn định'}{' '}
                <X className="w-3 h-3" />
              </button>
            )}
            {branchFilter !== 'ALL' && (
              <button
                type="button"
                onClick={() => {
                  setBranchFilter('ALL')
                  setPage(1)
                }}
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border font-semibold bg-white cursor-pointer hover:opacity-85"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              >
                Chi nhánh: {branchFilter} <X className="w-3 h-3" />
              </button>
            )}
            {rmFilter !== 'ALL' && (
              <button
                type="button"
                onClick={() => {
                  setRmFilter('ALL')
                  setPage(1)
                }}
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border font-semibold bg-white cursor-pointer hover:opacity-85"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              >
                RM: {rmFilter} <X className="w-3 h-3" />
              </button>
            )}
            {suppressedOnly && (
              <button
                type="button"
                onClick={() => {
                  setSuppressedOnly(false)
                  setPage(1)
                }}
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border font-bold cursor-pointer hover:opacity-85"
                style={{ backgroundColor: T.errorBg, borderColor: '#eab7aa', color: T.errorDark }}
              >
                Chỉ hiện Chặn bán <X className="w-3 h-3" />
              </button>
            )}
            <button
              type="button"
              onClick={resetAllFilters}
              className="ml-auto font-bold underline cursor-pointer"
              style={{ color: T.primary }}
            >
              Xóa tất cả
            </button>
          </div>
        )}

        {/* Bulk Action Bar (appears when rows selected) */}
        {selectedCifs.size > 0 && (
          <div
            className="px-4 py-2.5 flex items-center gap-3 flex-wrap fade-up"
            style={{ backgroundColor: T.warningBg, borderBottom: `1px solid ${T.divider}` }}
          >
            <span className="inline-flex items-center gap-2 text-xs font-bold" style={{ color: T.primaryDark }}>
              <span className="w-5.5 h-5.5 rounded-full flex items-center justify-center text-xs text-white" style={{ backgroundColor: T.primary }}>
                {selectedCifs.size}
              </span>
              khách hàng đã chọn
            </span>
            <div className="ml-auto flex items-center gap-2 flex-wrap">
              {canCreateSmartNote && (
                <button
                  type="button"
                  onClick={() => setShowBulkNoteModal(true)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border text-xs font-bold cursor-pointer"
                  style={{ borderColor: T.amberBorder, color: T.textHeading }}
                >
                  <FileEdit className="w-3.5 h-3.5" style={{ color: T.primaryDark }} />
                  Ghi chú hàng loạt
                </button>
              )}
              {canAssignRm && (
                <button
                  type="button"
                  onClick={() => {
                    setBulkRmName('')
                    setBulkRmManual(false)
                    setShowBulkRmModal(true)
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border text-xs font-bold cursor-pointer"
                  style={{ borderColor: T.amberBorder, color: T.textHeading }}
                >
                  <UserCheck className="w-3.5 h-3.5" style={{ color: T.blue }} />
                  Phân công RM
                </button>
              )}
              {canExport && (
                <a
                  href={exportUrl}
                  download
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border text-xs font-bold"
                  style={{ borderColor: T.amberBorder, color: T.textHeading }}
                >
                  <Download className="w-3.5 h-3.5" style={{ color: T.success }} />
                  Xuất danh sách
                </a>
              )}
              <button
                type="button"
                onClick={() => setSelectedCifs(new Set())}
                className="p-1 rounded-md hover:bg-white cursor-pointer"
                style={{ color: T.textMuted }}
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}

        {/* Clean Single-Tier Executive Table (7 spacious columns, detail in right Quick Drawer) */}
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}>
                <th className="py-2.5 pl-3.5 pr-1.5 w-9">
                  <input
                    type="checkbox"
                    aria-label="Chọn tất cả khách hàng trên trang này"
                    checked={allOnPageSelected}
                    onChange={toggleAllOnPage}
                    className="accent-[#1e4485] cursor-pointer"
                  />
                </th>
                <th className="py-2.5 px-2.5 lbl whitespace-nowrap">Khách hàng</th>
                <th className="py-2.5 px-2 lbl whitespace-nowrap">Phân khúc</th>
                <th className="py-2.5 px-2.5 lbl text-right whitespace-nowrap">
                  Tài sản · {filteredAumBn.toLocaleString('vi-VN')} tỷ
                </th>
                <th className="py-2.5 px-2.5 lbl whitespace-nowrap">Chăm sóc</th>
                <th className="py-2.5 px-2.5 lbl whitespace-nowrap">Sự kiện / NBO</th>
                <th className="py-2.5 pr-3.5 pl-2 lbl text-right whitespace-nowrap">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {pagedCustomers.length === 0 ? (
                <tr>
                  <td colSpan={7} className="p-4">
                    <EmptyState
                      icon={Users}
                      title={hasActiveFilters ? 'Không tìm thấy khách hàng phù hợp' : 'Chưa có dữ liệu khách hàng'}
                      description={
                        hasActiveFilters
                          ? 'Thử điều chỉnh từ khóa tìm kiếm hoặc bỏ bớt điều kiện lọc.'
                          : 'Danh sách khách hàng hiện đang trống.'
                      }
                      actionLabel={hasActiveFilters ? 'Xóa bộ lọc' : undefined}
                      onAction={hasActiveFilters ? resetAllFilters : undefined}
                      compact
                    />
                  </td>
                </tr>
              ) : (
                pagedCustomers.map((c, idx) => {
                const checked = selectedCifs.has(String(c.cif))
                const careColor =
                  c.care_tone === 'error'
                    ? T.error
                    : c.care_tone === 'warning'
                    ? T.warning
                    : T.textSecondary
                const evStyle =
                  c.event_tone === 'error'
                    ? { bg: T.errorBg, fg: T.errorDark }
                    : c.event_tone === 'warning'
                    ? { bg: T.warningBg, fg: T.warning }
                    : { bg: T.grayBg, fg: T.grayText }

                return (
                  <tr
                    key={c.cif}
                    style={{
                      backgroundColor: checked ? T.primaryLight : T.cardBg,
                      borderBottom: `1px solid ${T.divider}`,
                    }}
                    className="hover:bg-[#f5f8fd] transition"
                  >
                    <td className="py-3 pl-3.5 pr-1.5">
                      <input
                        type="checkbox"
                        aria-label={`Chọn khách hàng ${c.full_name}`}
                        checked={checked}
                        onChange={() => toggleOne(c.cif)}
                        className="accent-[#1e4485] cursor-pointer"
                      />
                    </td>
                    <td className="py-3 px-2.5 cursor-pointer max-w-[240px]" onClick={() => onOpenCustomer(c.cif)}>
                      <div className="flex items-center gap-2.5">
                        <div className="relative shrink-0">
                          <div
                            className="w-8 h-8 rounded-full flex items-center justify-center text-[12px] font-bold text-white"
                            style={{ backgroundColor: avatarColor(c.full_name) }}
                          >
                            {getInitials(c.full_name)}
                          </div>
                          {c.care_status === 'NEED_CARE' && (
                            <span
                              className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 rounded-full border-2 border-white"
                              style={{ backgroundColor: T.error }}
                            />
                          )}
                        </div>
                        <div className="min-w-0">
                          <div className="text-[13.5px] font-bold truncate" style={{ color: T.textHeading }}>
                            {c.full_name}
                          </div>
                          <div className="text-[12px] tabular-nums truncate" style={{ color: T.textMuted }}>
                            CIF {c.cif} · {c.branch_id} · {c.phone}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-2 whitespace-nowrap">
                      <SegmentPill segment={c.segment} />
                    </td>
                    <td className="py-3 px-2.5 text-right whitespace-nowrap">
                      <div className="text-[13.5px] font-bold tabular-nums" style={{ color: T.textHeading }}>
                        {fmtBn(c.total_assets)} tỷ
                      </div>
                      <div className="text-[12px] tabular-nums mt-0.5" style={{ color: T.textMuted }}>
                        CASA {fmtBn(c.casa_balance)} · Vay {fmtBn(c.loan_remaining_balance)}
                      </div>
                    </td>
                    <td className="py-3 px-2.5 text-[13px] whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5 font-semibold" style={{ color: careColor }}>
                        <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: careColor }} />
                        {c.care_label}
                      </div>
                      <div className="text-[12px] tabular-nums mt-0.5" style={{ color: T.textMuted }}>
                        {c.last_interaction_date ? fmtDate(c.last_interaction_date) : 'Chưa liên hệ'}
                      </div>
                    </td>
                    <td className="py-3 px-2.5 whitespace-nowrap">
                      {c.event_tone === 'error' || c.event_tone === 'warning' ? (
                        <span
                          className="inline-flex items-center px-2 py-0.5 rounded-md text-[12px] font-semibold whitespace-nowrap"
                          style={{ backgroundColor: evStyle.bg, color: evStyle.fg }}
                        >
                          {c.event_label}
                        </span>
                      ) : (
                        <span className="text-[13px] font-medium whitespace-nowrap" style={{ color: T.textBody }}>
                          {c.event_label}
                        </span>
                      )}
                    </td>
                    <td className="py-3 pr-3.5 pl-2 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          title="Xem nhanh hồ sơ khách hàng"
                          aria-label="Xem nhanh hồ sơ khách hàng"
                          onClick={() => onOpenCustomer(c.cif)}
                          className="w-7 h-7 rounded-lg border bg-white hover:bg-[#e8effa] flex items-center justify-center cursor-pointer transition shrink-0"
                          style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          title="Hỏi Trợ lý AI về khách hàng này"
                          aria-label="Hỏi Trợ lý AI về khách hàng này"
                          onClick={() => onAskAiForCustomer?.(c)}
                          className="w-7 h-7 rounded-lg border bg-white hover:bg-[#e8effa] flex items-center justify-center cursor-pointer transition shrink-0"
                          style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                        >
                          <Sparkles className="w-3.5 h-3.5" />
                        </button>
                        {canCreateSmartNote && (
                          <button
                            type="button"
                            title="Ghi chú nhanh (Smart Note)"
                            aria-label="Ghi chú nhanh (Smart Note)"
                            onClick={() => onOpenSmartNoteFor?.(c)}
                            className="w-7 h-7 rounded-lg border bg-white hover:bg-[#e6eefb] flex items-center justify-center cursor-pointer transition shrink-0"
                            style={{ borderColor: T.cardBorder, color: T.blue }}
                          >
                            <FileEdit className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })
              )}
            </tbody>
          </table>
        </div>

        {/* Server-side Pagination Footer */}
        <PaginationBar
          page={safePage}
          pageSize={pageSize}
          total={totalCustomers}
          onPageChange={setPage}
          onPageSizeChange={setPageSize}
          itemLabel="khách hàng"
        />
      </SectionCard>

      {/* MODAL: GHI CHÚ HÀNG LOẠT */}
      <Modal
        open={showBulkNoteModal}
        onClose={() => setShowBulkNoteModal(false)}
        title={`Ghi chú hàng loạt (${selectedCifs.size} KH)`}
        maxWidthClass="max-w-md"
        contentClassName="px-5 pb-5 space-y-3.5"
      >
        <div>
          <label htmlFor="bulk-note-text" className="lbl block mb-1.5">
            Nội dung ghi chú
          </label>
          <textarea
            id="bulk-note-text"
            data-autofocus
            rows={4}
            value={bulkNoteText}
            onChange={(e) => setBulkNoteText(e.target.value)}
            placeholder="Nhập nội dung ghi chú áp dụng cho tất cả khách hàng đã chọn..."
            className="w-full text-xs border rounded-xl p-3 focus:border-[#1e4485]"
            style={{ borderColor: T.cardBorder }}
          />
        </div>
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={() => setShowBulkNoteModal(false)}
            className="px-3.5 py-2 text-xs font-semibold rounded-xl border cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
          >
            Hủy
          </button>
          <button
            type="button"
            disabled={submitting || !bulkNoteText.trim()}
            onClick={handleBulkNote}
            className="px-4 py-2 text-xs font-bold rounded-xl text-white cursor-pointer disabled:opacity-40"
            style={{ backgroundColor: T.primary }}
          >
            Lưu ghi chú
          </button>
        </div>
      </Modal>

      {/* MODAL: PHÂN CÔNG RM */}
      <Modal
        open={showBulkRmModal}
        onClose={() => setShowBulkRmModal(false)}
        title={`Phân công RM phụ trách (${selectedCifs.size} KH)`}
        maxWidthClass="max-w-md"
        contentClassName="px-5 pb-5 space-y-3.5"
      >
        <div>
          <label
            htmlFor={bulkRmManual ? 'bulk-rm-name' : undefined}
            className="block mb-1.5 text-[12.5px] font-semibold"
            style={{ color: T.textHeading }}
          >
            RM phụ trách mới
          </label>
          {bulkRmManual ? (
            <input
              id="bulk-rm-name"
              autoFocus
              value={bulkRmName}
              onChange={(e) => setBulkRmName(e.target.value)}
              placeholder="Nhập đúng họ tên RM"
              className="w-full text-[13px] border rounded-xl px-3.5 py-2.5 focus:border-[#1e4485]"
              style={{ borderColor: T.cardBorder }}
            />
          ) : (
            <VabSelect
              value={bulkRmName}
              onChange={setBulkRmName}
              searchable
              searchPlaceholder="Tìm RM..."
              className="w-full"
              options={[
                { value: '', label: 'Chọn RM' },
                ...(filterOptions.rms || []).map((rm) => ({ value: rm, label: rm })),
              ]}
            />
          )}
          <button
            type="button"
            onClick={() => {
              setBulkRmManual((v) => !v)
              setBulkRmName('')
            }}
            className="mt-2 text-xs font-semibold hover:underline cursor-pointer"
            style={{ color: T.primary }}
          >
            {bulkRmManual ? 'Chọn từ danh sách' : 'RM chưa có trong danh sách?'}
          </button>
        </div>
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={() => setShowBulkRmModal(false)}
            className="px-3.5 py-2 text-xs font-semibold rounded-xl border cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
          >
            Hủy
          </button>
          <button
            type="button"
            disabled={submitting || !bulkRmName.trim()}
            onClick={handleBulkAssignRm}
            className="px-4 py-2 text-xs font-bold rounded-xl text-white cursor-pointer disabled:opacity-40"
            style={{ backgroundColor: T.primary }}
          >
            Xác nhận phân công
          </button>
        </div>
      </Modal>
    </div>
  )
}
