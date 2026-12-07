import React, { useMemo, useState } from 'react'
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  FileEdit,
  Phone,
  Plus,
  Search,
  Sparkles,
  Star,
  UserCheck,
  Users,
  Wallet,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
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
  amber: { top: T.primaryDark, bg: T.warningBg, fg: T.primaryDark, icon: Users },
  green: { top: T.success, bg: T.successBg, fg: T.success, icon: Wallet },
  blue: { top: T.blue, bg: T.blueBg, fg: T.blue, icon: Star },
  red: { top: T.error, bg: T.errorBg, fg: T.error, icon: AlertTriangle },
}

export default function CustomerListView({
  username,
  customerListData,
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
  const summaryKpis = customerListData?.summary_kpis || []
  const filterOptions = customerListData?.filter_options || { branches: [], rms: [] }
  const filteredAumBn = customerListData?.filtered_aum_bn || 0

  const [selectedCifs, setSelectedCifs] = useState(new Set())
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)

  // Modals: Add Customer / Bulk Note / Bulk Assign RM
  const [showAddModal, setShowAddModal] = useState(false)
  const [newCust, setNewCust] = useState({ full_name: '', phone: '', email: '', segment: 'Affluent', branch_id: 'HN01', rm_name: 'Nguyễn Văn Nam', total_assets: '1200000000' })
  const [showBulkNoteModal, setShowBulkNoteModal] = useState(false)
  const [bulkNoteText, setBulkNoteText] = useState('')
  const [showBulkRmModal, setShowBulkRmModal] = useState(false)
  const [bulkRmName, setBulkRmName] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const totalPages = Math.max(1, Math.ceil(customers.length / pageSize))
  const safePage = Math.min(page, totalPages)
  const pagedCustomers = useMemo(() => {
    const start = (safePage - 1) * pageSize
    return customers.slice(start, start + pageSize)
  }, [customers, safePage, pageSize])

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

  const handleAddCustomer = async () => {
    if (!newCust.full_name.trim()) return
    setSubmitting(true)
    try {
      const res = await api.createCustomer({
        ...newCust,
        username,
        total_assets: Number(newCust.total_assets || 500000000),
      })
      showToast?.(`Đã thêm khách hàng ${res.customer.full_name} (CIF ${res.customer.cif})`)
      setShowAddModal(false)
      setNewCust({ full_name: '', phone: '', email: '', segment: 'Affluent', branch_id: 'HN01', rm_name: 'Nguyễn Văn Nam', total_assets: '1200000000' })
      await onReload?.()
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setSubmitting(false)
    }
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
      setSelectedCifs(new Set())
      await onReload?.()
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-4 fade-up">
      {/* Row 1: 5 KPI Summary Cards (Template NB) */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {summaryKpis.map((k) => {
          const st = KPI_STYLE[k.tone] || KPI_STYLE.amber
          return (
            <KpiCard
              key={k.key}
              label={k.label}
              value={k.value}
              delta={k.urgent ? `${k.delta} cần xử lý` : `↗ ${k.delta}`}
              compare={k.sub}
              pillTone={k.urgent ? 'error' : 'success'}
              topColor={st.top}
              iconBg={st.bg}
              iconColor={st.fg}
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

      {/* Main Card: Advanced Filter Toolbar + Bulk Action Bar + 2-Tier Table + Pagination */}
      <SectionCard bodyClassName="p-0">
        {/* Filter Bar */}
        <div className="p-4 flex flex-wrap items-center gap-2.5" style={{ borderBottom: `1px solid ${T.divider}` }}>
          <div className="relative w-full sm:w-auto flex-1 min-w-0 sm:min-w-[220px] sm:max-w-xs">
            <Search className="w-4 h-4 absolute left-3 top-2.5" style={{ color: T.textLight }} />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
              placeholder="Tìm theo tên, CIF, SĐT, email…"
              className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border bg-[#f5f8fd] focus:bg-white focus:outline-none"
              style={{ borderColor: T.cardBorder, color: T.textHeading }}
            />
          </div>

          <select
            value={segmentFilter}
            onChange={(e) => {
              setSegmentFilter(e.target.value)
              setPage(1)
            }}
            className="text-xs px-3 py-2 rounded-xl border bg-white font-semibold"
            style={{ borderColor: T.cardBorder, color: T.textHeading }}
          >
            <option value="ALL">Phân khúc: Tất cả</option>
            <option value="Priority">Priority</option>
            <option value="Affluent">Affluent</option>
            <option value="SME">SME</option>
            <option value="Mass">Mass</option>
          </select>

          <select
            value={careFilter}
            onChange={(e) => {
              setCareFilter(e.target.value)
              setPage(1)
            }}
            className="text-xs px-3 py-2 rounded-xl border bg-white font-semibold"
            style={{ borderColor: T.cardBorder, color: T.textHeading }}
          >
            <option value="ALL">Trạng thái: Tất cả</option>
            <option value="NEED_CARE">Cần chăm sóc / Sự cố</option>
            <option value="FOLLOW_UP">Hỏi thăm sau 48h</option>
            <option value="STABLE">Ổn định</option>
          </select>

          <select
            value={branchFilter}
            onChange={(e) => {
              setBranchFilter(e.target.value)
              setPage(1)
            }}
            className="text-xs px-3 py-2 rounded-xl border bg-white font-semibold"
            style={{ borderColor: T.cardBorder, color: T.textHeading }}
          >
            <option value="ALL">Chi nhánh: Tất cả</option>
            {(filterOptions.branches || []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.id} · {b.name}
              </option>
            ))}
          </select>

          <select
            value={rmFilter}
            onChange={(e) => {
              setRmFilter(e.target.value)
              setPage(1)
            }}
            className="text-xs px-3 py-2 rounded-xl border bg-white font-semibold max-w-[170px]"
            style={{ borderColor: T.cardBorder, color: T.textHeading }}
          >
            <option value="ALL">RM phụ trách: Tất cả</option>
            {(filterOptions.rms || []).map((rm) => (
              <option key={rm} value={rm}>
                {rm}
              </option>
            ))}
          </select>

          <label
            className="inline-flex items-center gap-1.5 px-2.5 py-2 rounded-xl border text-xs font-semibold cursor-pointer select-none"
            style={{
              backgroundColor: suppressedOnly ? T.errorBg : '#ffffff',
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

          <div className="ml-auto flex items-center gap-2">
            <a
              href={exportUrl}
              download
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-semibold bg-white hover:bg-[#f5f8fd] transition"
              style={{ borderColor: T.cardBorder, color: T.textSecondary }}
            >
              <Download className="w-3.5 h-3.5" />
              Xuất Excel
            </a>
            <button
              type="button"
              onClick={() => setShowAddModal(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold text-white cursor-pointer hover:opacity-95"
              style={{ backgroundColor: T.primary }}
            >
              <Plus className="w-3.5 h-3.5" />
              Thêm khách hàng
            </button>
          </div>
        </div>

        {/* Bulk Action Bar (appears when rows selected) */}
        {selectedCifs.size > 0 && (
          <div
            className="px-4 py-2.5 flex items-center gap-3 flex-wrap fade-up"
            style={{ backgroundColor: '#fdf3e3', borderBottom: `1px solid ${T.divider}` }}
          >
            <span className="inline-flex items-center gap-2 text-xs font-bold" style={{ color: T.primaryDark }}>
              <span className="w-5.5 h-5.5 rounded-full flex items-center justify-center text-[11px] text-white" style={{ backgroundColor: T.primary }}>
                {selectedCifs.size}
              </span>
              khách hàng đã chọn
            </span>
            <div className="ml-auto flex items-center gap-2 flex-wrap">
              <button
                type="button"
                onClick={() => setShowBulkNoteModal(true)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border text-xs font-bold cursor-pointer"
                style={{ borderColor: T.amberBorder, color: T.textHeading }}
              >
                <FileEdit className="w-3.5 h-3.5" style={{ color: T.primaryDark }} />
                Ghi chú hàng loạt
              </button>
              <button
                type="button"
                onClick={() => {
                  setBulkRmName(filterOptions.rms?.[0] || 'Nguyễn Văn Nam')
                  setShowBulkRmModal(true)
                }}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border text-xs font-bold cursor-pointer"
                style={{ borderColor: T.amberBorder, color: T.textHeading }}
              >
                <UserCheck className="w-3.5 h-3.5" style={{ color: T.blue }} />
                Phân công RM
              </button>
              <a
                href={exportUrl}
                download
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border text-xs font-bold"
                style={{ borderColor: T.amberBorder, color: T.textHeading }}
              >
                <Download className="w-3.5 h-3.5" style={{ color: T.success }} />
                Xuất danh sách
              </a>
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

        {/* 2-Tier Executive Table matching Template WB */}
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse min-w-[1160px]">
            <thead>
              <tr style={{ borderBottom: `1px solid ${T.divider}` }}>
                <th className="py-2.5 pl-4 pr-2 w-10">
                  <input
                    type="checkbox"
                    checked={allOnPageSelected}
                    onChange={toggleAllOnPage}
                    className="accent-[#1e4485] cursor-pointer"
                  />
                </th>
                <th className="py-2.5 px-3 lbl">Khách hàng</th>
                <th className="py-2.5 px-2 lbl">Phân khúc</th>
                <th colSpan={5} className="py-2 px-2 text-center">
                  <div className="inline-flex items-center gap-2">
                    <span className="text-[10px] font-extrabold uppercase tracking-wider" style={{ color: T.textSecondary }}>
                      Quan hệ với VietABank
                    </span>
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded" style={{ backgroundColor: T.warmBg, color: T.primaryDark }}>
                      Tổng AUM: {filteredAumBn.toLocaleString('vi-VN')} tỷ
                    </span>
                  </div>
                </th>
                <th className="py-2.5 px-3 lbl">Chăm sóc gần nhất</th>
                <th className="py-2.5 px-3 lbl">Sự kiện</th>
                <th className="py-2.5 pr-4 pl-2 lbl text-right">Thao tác</th>
              </tr>
              <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: '#fbf9f4' }}>
                <th />
                <th />
                <th />
                <th className="py-1.5 px-2 text-[10px] font-bold uppercase text-right" style={{ color: T.textSecondary }}>AUM (tỷ)</th>
                <th className="py-1.5 px-2 text-[10px] font-bold uppercase text-right" style={{ color: T.textSecondary }}>CASA (tỷ)</th>
                <th className="py-1.5 px-2 text-[10px] font-bold uppercase text-right" style={{ color: T.textSecondary }}>Dư nợ (tỷ)</th>
                <th className="py-1.5 px-2 text-[10px] font-bold uppercase text-center" style={{ color: T.textSecondary }}>Sản phẩm</th>
                <th className="py-1.5 px-2 text-[10px] font-bold uppercase text-right" style={{ color: T.textSecondary }}>BH (tr)</th>
                <th />
                <th />
                <th />
              </tr>
            </thead>
            <tbody>
              {pagedCustomers.map((c, idx) => {
                const checked = selectedCifs.has(String(c.cif))
                const careColor =
                  c.care_tone === 'error'
                    ? T.error
                    : c.care_tone === 'warning'
                    ? T.warning
                    : c.care_tone === 'blue'
                    ? T.blue
                    : T.successDark
                const evStyle =
                  c.event_tone === 'error'
                    ? { bg: T.errorBg, fg: T.errorDark }
                    : c.event_tone === 'warning'
                    ? { bg: T.warningBg, fg: T.warning }
                    : c.event_tone === 'success'
                    ? { bg: T.successBg, fg: T.successDark }
                    : c.event_tone === 'blue'
                    ? { bg: T.blueBg, fg: T.blue }
                    : c.event_tone === 'purple'
                    ? { bg: T.purpleBg, fg: T.purple }
                    : { bg: T.grayBg, fg: T.grayText }

                return (
                  <tr
                    key={c.cif}
                    style={{
                      backgroundColor: checked ? '#fff7e8' : idx % 2 === 0 ? '#ffffff' : '#fdfcf9',
                      borderBottom: `1px solid ${T.divider}`,
                    }}
                    className="hover:bg-[#f5f8fd] transition"
                  >
                    <td className="py-3 pl-4 pr-2">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleOne(c.cif)}
                        className="accent-[#1e4485] cursor-pointer"
                      />
                    </td>
                    <td className="py-3 px-3 cursor-pointer" onClick={() => onOpenCustomer(c.cif)}>
                      <div className="flex items-center gap-2.5">
                        <div className="relative shrink-0">
                          <div
                            className="w-9 h-9 rounded-full flex items-center justify-center text-xs font-bold text-white"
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
                          <div className="text-[13px] font-bold truncate" style={{ color: T.textHeading }}>
                            {c.full_name}
                          </div>
                          <div className="text-[11px] font-mono truncate" style={{ color: T.textMuted }}>
                            CIF {c.cif} · {c.branch_id} · {c.rm_name}
                          </div>
                          <div className="text-[10.5px] flex items-center gap-2 mt-0.5" style={{ color: T.textSecondary }}>
                            <span className="inline-flex items-center gap-0.5 font-mono">
                              <Phone className="w-2.5 h-2.5" /> {c.phone}
                            </span>
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-2">
                      <SegmentPill segment={c.segment} />
                    </td>
                    <td className="py-3 px-2 text-right text-[13px] font-extrabold tabular-nums" style={{ color: T.textHeading }}>
                      {fmtBn(c.total_assets)}
                    </td>
                    <td className="py-3 px-2 text-right text-xs font-semibold tabular-nums" style={{ color: T.textBody }}>
                      {fmtBn(c.casa_balance)}
                    </td>
                    <td className="py-3 px-2 text-right text-xs font-semibold tabular-nums" style={{ color: T.textBody }}>
                      {fmtBn(c.loan_remaining_balance)}
                    </td>
                    <td className="py-3 px-2 text-center text-xs">
                      <span className="font-bold" style={{ color: T.textHeading }}>
                        {c.deposit_count || 0} TG · {c.card_count || 0} Thẻ
                      </span>
                      {c.loan_count > 0 && (
                        <div className="text-[10px]" style={{ color: T.textMuted }}>
                          {c.loan_count} Vay
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-2 text-right text-xs font-semibold tabular-nums" style={{ color: T.textBody }}>
                      {c.insurance_million > 0 ? c.insurance_million : '—'}
                    </td>
                    <td className="py-3 px-3 text-xs">
                      <div className="inline-flex items-center gap-1.5 font-bold" style={{ color: careColor }}>
                        <span className="w-2 h-2 rounded-full" style={{ backgroundColor: careColor }} />
                        {c.care_label}
                      </div>
                      <div className="text-[10.5px] font-mono mt-0.5" style={{ color: T.textMuted }}>
                        {c.last_interaction_date || 'Chưa liên hệ'}
                      </div>
                    </td>
                    <td className="py-3 px-3">
                      <span
                        className="inline-flex items-center px-2.5 py-1 rounded-lg text-[11px] font-bold whitespace-nowrap"
                        style={{ backgroundColor: evStyle.bg, color: evStyle.fg }}
                      >
                        {c.event_label}
                      </span>
                    </td>
                    <td className="py-3 pr-4 pl-2 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          title="Hỏi AI Agent về khách hàng này"
                          onClick={() => onAskAiForCustomer?.(c)}
                          className="h-8 px-2.5 rounded-lg text-[11px] font-bold text-white inline-flex items-center gap-1 cursor-pointer hover:opacity-95 transition"
                          style={{ backgroundColor: T.primary }}
                        >
                          <Sparkles className="w-3 h-3" /> Hỏi AI
                        </button>
                        <button
                          type="button"
                          title="Mở Customer 360"
                          onClick={() => onOpenCustomer(c.cif)}
                          className="w-8 h-8 rounded-lg border bg-white hover:bg-[#e8effa] flex items-center justify-center cursor-pointer transition"
                          style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          title="Ghi chú nhanh (Smart Note AI)"
                          onClick={() => onOpenSmartNoteFor?.(c)}
                          className="w-8 h-8 rounded-lg border bg-white hover:bg-[#e6eefb] flex items-center justify-center cursor-pointer transition"
                          style={{ borderColor: T.cardBorder, color: T.blue }}
                        >
                          <FileEdit className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>

        {/* Pagination Footer */}
        <div className="px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs" style={{ borderTop: `1px solid ${T.divider}`, color: T.textMuted }}>
          <div>
            Hiển thị{' '}
            <strong style={{ color: T.textHeading }}>
              {customers.length === 0 ? 0 : (safePage - 1) * pageSize + 1} – {Math.min(safePage * pageSize, customers.length)}
            </strong>{' '}
            trên <strong style={{ color: T.textHeading }}>{customers.length}</strong> khách hàng
          </div>
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5">
              <span>Số dòng:</span>
              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value))
                  setPage(1)
                }}
                className="px-2 py-1 rounded-lg border bg-white font-bold"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              >
                <option value={10}>10</option>
                <option value={20}>20</option>
                <option value={50}>50</option>
              </select>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                disabled={safePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="w-7.5 h-7.5 rounded-lg border bg-white flex items-center justify-center disabled:opacity-40 cursor-pointer"
                style={{ borderColor: T.cardBorder }}
              >
                <ChevronLeft className="w-3.5 h-3.5" />
              </button>
              <span className="px-2.5 font-bold" style={{ color: T.textHeading }}>
                {safePage} / {totalPages}
              </span>
              <button
                type="button"
                disabled={safePage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="w-7.5 h-7.5 rounded-lg border bg-white flex items-center justify-center disabled:opacity-40 cursor-pointer"
                style={{ borderColor: T.cardBorder }}
              >
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      </SectionCard>

      {/* MODAL: THÊM KHÁCH HÀNG */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-5 shadow-2xl border space-y-3.5 fade-up" style={{ borderColor: T.cardBorder }}>
            <div className="flex items-center justify-between">
              <h3 className="font-extrabold text-[15px]" style={{ color: T.textHeading }}>Thêm khách hàng mới</h3>
              <button type="button" onClick={() => setShowAddModal(false)} className="p-1 cursor-pointer"><X className="w-4 h-4" /></button>
            </div>
            <div className="space-y-2.5 text-xs">
              <input value={newCust.full_name} onChange={(e) => setNewCust({ ...newCust, full_name: e.target.value })} placeholder="Họ và tên khách hàng *" className="w-full px-3 py-2 rounded-xl border" style={{ borderColor: T.cardBorder }} />
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <input value={newCust.phone} onChange={(e) => setNewCust({ ...newCust, phone: e.target.value })} placeholder="Số điện thoại" className="w-full px-3 py-2 rounded-xl border" style={{ borderColor: T.cardBorder }} />
                <input value={newCust.email} onChange={(e) => setNewCust({ ...newCust, email: e.target.value })} placeholder="Email" className="w-full px-3 py-2 rounded-xl border" style={{ borderColor: T.cardBorder }} />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <select value={newCust.segment} onChange={(e) => setNewCust({ ...newCust, segment: e.target.value })} className="w-full px-3 py-2 rounded-xl border bg-white" style={{ borderColor: T.cardBorder }}>
                  <option value="Priority">Priority</option>
                  <option value="Affluent">Affluent</option>
                  <option value="SME">SME</option>
                  <option value="Mass">Mass</option>
                </select>
                <select value={newCust.branch_id} onChange={(e) => setNewCust({ ...newCust, branch_id: e.target.value })} className="w-full px-3 py-2 rounded-xl border bg-white" style={{ borderColor: T.cardBorder }}>
                  <option value="HN01">HN01 · Hoàn Kiếm</option>
                  <option value="HCM01">HCM01 · Sài Gòn</option>
                  <option value="DN01">DN01 · Đà Nẵng</option>
                  <option value="HP01">HP01 · Hải Phòng</option>
                  <option value="CT01">CT01 · Cần Thơ</option>
                </select>
              </div>
              <input value={newCust.total_assets} onChange={(e) => setNewCust({ ...newCust, total_assets: e.target.value })} placeholder="Tổng tài sản AUM (VND)" className="w-full px-3 py-2 rounded-xl border font-mono" style={{ borderColor: T.cardBorder }} />
            </div>
            <div className="flex justify-end gap-2 pt-1">
              <button type="button" onClick={() => setShowAddModal(false)} className="px-3.5 py-2 text-xs font-semibold rounded-xl border cursor-pointer" style={{ borderColor: T.cardBorder }}>Hủy</button>
              <button type="button" disabled={submitting || !newCust.full_name.trim()} onClick={handleAddCustomer} className="px-4 py-2 text-xs font-bold rounded-xl text-white cursor-pointer disabled:opacity-40" style={{ backgroundColor: T.primary }}>
                {submitting ? 'Đang lưu...' : 'Lưu khách hàng'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: GHI CHÚ HÀNG LOẠT */}
      {showBulkNoteModal && (
        <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-5 shadow-2xl border space-y-3.5 fade-up" style={{ borderColor: T.cardBorder }}>
            <div className="flex items-center justify-between">
              <h3 className="font-extrabold text-[15px]" style={{ color: T.textHeading }}>
                Ghi chú hàng loạt ({selectedCifs.size} KH)
              </h3>
              <button type="button" onClick={() => setShowBulkNoteModal(false)} className="p-1 cursor-pointer"><X className="w-4 h-4" /></button>
            </div>
            <textarea
              rows={4}
              value={bulkNoteText}
              onChange={(e) => setBulkNoteText(e.target.value)}
              placeholder="Nhập nội dung ghi chú áp dụng cho tất cả khách hàng đã chọn..."
              className="w-full text-xs border rounded-xl p-3 focus:outline-none focus:border-[#1e4485]"
              style={{ borderColor: T.cardBorder }}
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowBulkNoteModal(false)} className="px-3.5 py-2 text-xs font-semibold rounded-xl border cursor-pointer" style={{ borderColor: T.cardBorder }}>Hủy</button>
              <button type="button" disabled={submitting || !bulkNoteText.trim()} onClick={handleBulkNote} className="px-4 py-2 text-xs font-bold rounded-xl text-white cursor-pointer disabled:opacity-40" style={{ backgroundColor: T.primary }}>
                Lưu ghi chú
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: PHÂN CÔNG RM */}
      {showBulkRmModal && (
        <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-5 shadow-2xl border space-y-3.5 fade-up" style={{ borderColor: T.cardBorder }}>
            <div className="flex items-center justify-between">
              <h3 className="font-extrabold text-[15px]" style={{ color: T.textHeading }}>
                Phân công RM phụ trách ({selectedCifs.size} KH)
              </h3>
              <button type="button" onClick={() => setShowBulkRmModal(false)} className="p-1 cursor-pointer"><X className="w-4 h-4" /></button>
            </div>
            <input
              value={bulkRmName}
              onChange={(e) => setBulkRmName(e.target.value)}
              placeholder="Tên RM phụ trách mới..."
              className="w-full text-xs border rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#1e4485]"
              style={{ borderColor: T.cardBorder }}
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowBulkRmModal(false)} className="px-3.5 py-2 text-xs font-semibold rounded-xl border cursor-pointer" style={{ borderColor: T.cardBorder }}>Hủy</button>
              <button type="button" disabled={submitting || !bulkRmName.trim()} onClick={handleBulkAssignRm} className="px-4 py-2 text-xs font-bold rounded-xl text-white cursor-pointer disabled:opacity-40" style={{ backgroundColor: T.primary }}>
                Xác nhận phân công
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
