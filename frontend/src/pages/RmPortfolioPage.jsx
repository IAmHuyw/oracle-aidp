import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Bell,
  Calendar,
  CalendarClock,
  CheckCircle2,
  Clock,
  CreditCard,
  Eye,
  FileEdit,
  Phone,
  RefreshCw,
  Search,
  Shield,
  Sparkles,
  Target,
  ThumbsDown,
  TrendingUp,
  Users,
  Wallet,
  X,
  Zap,
} from 'lucide-react'
import { api } from '../lib/api'
import { friendlyError, humanizeBankingText } from '../lib/format'
import VabSelect from '../components/VabSelect'
import { EmptyState, ErrorState, PaginationBar, TableSkeleton } from '../components/StatePrimitives'
import RecommendationFeedbackModal from '../components/RecommendationFeedbackModal'
import LeadDetailDrawer, { slaBadgeStyle } from '../components/LeadDetailDrawer'
import { avatarColor, fmtVnd, getInitials, PageTabs, SectionCard, SegmentPill, T } from '../lib/theme'
import { useRefresh } from '../lib/refresh'

export default function RmPortfolioView({
  username,
  status,
  customers = [],
  onOpenCustomer,
  onAskAiForCustomer,
  onOpenSmartNoteFor,
  onOpenLeadModal,
  onOpenPdfPage,
  onDataChanged,
  showToast,
}) {
  const [subTab, setSubTab] = useState('portfolio') // portfolio | today
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [productFilter, setProductFilter] = useState('ALL')
  const [priorityFilter, setPriorityFilter] = useState('ALL')
  const [search, setSearch] = useState('')
  const [oppPage, setOppPage] = useState(1)
  const [oppPageSize, setOppPageSize] = useState(10)
  const [workFilter, setWorkFilter] = useState('all')
  const [workPage, setWorkPage] = useState(1)
  const [workPageSize, setWorkPageSize] = useState(8)
  const [activeTodayCust, setActiveTodayCust] = useState(null)
  const [feedbackTarget, setFeedbackTarget] = useState(null)
  const [activeLeadId, setActiveLeadId] = useState(null)

  useRefresh(() => loadPortfolio())
  const loadPortfolio = async () => {
    setError(null)
    try {
      const res = await api.getRmPortfolio({
        username,
        product: productFilter,
        priority: priorityFilter,
        search,
      })
      setData(res)
      if (!activeTodayCust && res.today?.work_queue?.length > 0) {
        const firstCif = res.today.work_queue[0].cif
        const match = customers.find((c) => String(c.cif) === String(firstCif)) || {
          cif: firstCif,
          full_name: res.today.work_queue[0].full_name,
          segment: res.today.work_queue[0].segment,
          branch_name: res.today.work_queue[0].branch_id,
        }
        setActiveTodayCust(match)
      }
    } catch (err) {
      const msg = friendlyError(err)
      setError(msg)
      showToast?.(msg, 'error')
    }
  }

  useEffect(() => {
    setOppPage(1)
    loadPortfolio()
  }, [username, productFilter, priorityFilter, search])

  const handleToggleWorkStatus = async (item) => {
    const nextStatus = item.status === 'Hoàn thành' ? 'Chưa liên hệ' : 'Hoàn thành'
    try {
      await api.updateWorkQueue({
        item_key: item.item_key,
        cif: String(item.cif),
        status: nextStatus,
        username,
      })
      showToast?.(`Đã cập nhật "${item.full_name}" → ${nextStatus}`)
      await loadPortfolio()
    } catch (err) {
      showToast?.(err.message, 'error')
    }
  }

  const selectTodayCustomer = (cif, openDrawer = false) => {
    const found =
      customers.find((c) => String(c.cif) === String(cif)) ||
      (data?.today?.work_queue || []).find((w) => String(w.cif) === String(cif))
    if (found) setActiveTodayCust(found)
    if (openDrawer && found) onOpenSmartNoteFor?.(found)
  }

  if (!data) {
    if (error) {
      return <ErrorState title="Không tải được Danh mục RM" message={error} onRetry={loadPortfolio} />
    }
    return <TableSkeleton rows={5} kpiCount={4} label="Đang tải Danh mục RM" />
  }

  const opportunityQueue = data.opportunity_queue || []
  const oppTotalPages = Math.max(1, Math.ceil(opportunityQueue.length / oppPageSize))
  const safeOppPage = Math.min(oppPage, oppTotalPages)
  const pagedOpportunities = opportunityQueue.slice((safeOppPage - 1) * oppPageSize, safeOppPage * oppPageSize)

  const workQueue = data.today?.work_queue || []
  const filteredWork =
    workFilter === 'all'
      ? workQueue
      : workFilter === 'high'
      ? workQueue.filter((w) => w.priority === 'High')
      : workQueue.filter((w) => w.type === workFilter)
  const totalPages = Math.max(1, Math.ceil(filteredWork.length / workPageSize))
  const safeWorkPage = Math.min(workPage, totalPages)
  const pagedWork = filteredWork.slice((safeWorkPage - 1) * workPageSize, safeWorkPage * workPageSize)

  return (
    <div className="space-y-5 fade-up">
      {/* Unified Underline Page Tabs (removed duplicate Refresh button already in global header) */}
      <PageTabs
        tabs={[
          { key: 'portfolio', label: 'Danh mục cơ hội', count: opportunityQueue.length },
          { key: 'today', label: 'Việc cần làm hôm nay', count: workQueue.length },
        ]}
        activeKey={subTab}
        onChange={setSubTab}
        right={
          <span
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[12.5px] font-medium bg-white border"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
          >
            <Calendar className="w-3.5 h-3.5" style={{ color: T.primary }} />
            Tháng 12/2026
          </span>
        }
      />

      {/* ================= SUB-TAB 1: PORTFOLIO (ALL CUSTOMERS) ================= */}
      {subTab === 'portfolio' && data && (
        <div className="space-y-6">
          {/* 1. Sản phẩm chỉ tiêu (KPI) — 6 Spacious Progress Cards (3x2 up to 2xl) */}
          <SectionCard
            title="Sản phẩm chỉ tiêu (KPI)"
            action={
              <span
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold"
                style={{ backgroundColor: T.primaryLight, color: T.primary }}
              >
                <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: T.primary }} />
                Đang theo dõi
              </span>
            }
            bodyClassName="px-5 pb-5 pt-2"
          >
            <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,148px),1fr))] gap-3">
              {data.kpi_targets.map((k) => (
                <div
                  key={k.key}
                  className="p-3 rounded-xl border bg-white space-y-2 hover:shadow-xs transition min-w-0"
                  style={{ borderColor: T.cardBorder }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold truncate" style={{ color: T.textMuted }}>
                      {k.label}
                    </span>
                    <span className="text-[16px] font-extrabold tabular-nums" style={{ color: T.textHeading }}>
                      {k.progress}%
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full overflow-hidden" style={{ backgroundColor: T.divider }}>
                    <div
                      className="h-full rounded-full transition-all"
                      style={{ width: `${k.progress}%`, backgroundColor: T.primary }}
                    />
                  </div>
                  <div className="text-xs pt-0.5 font-bold tabular-nums whitespace-nowrap truncate" style={{ color: T.textHeading }}>
                    {k.current}
                  </div>
                </div>
              ))}
            </div>
          </SectionCard>

          {/* 2. Cơ hội kinh doanh — 7 Roomy Cards (4+3 on desktop, 7 on 2xl) */}
          <SectionCard
            title="Cơ hội kinh doanh"
            action={
              <span
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold"
                style={{ backgroundColor: T.blueBg, color: T.blue }}
              >
                {data.business_opportunities.length} nhóm
              </span>
            }
            bodyClassName="px-5 pb-5 pt-2"
          >
            <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,130px),1fr))] gap-2.5">
              {data.business_opportunities.map((opp) => {
                const active = productFilter === opp.key
                const cleanLabel = opp.label === 'DEPOSIT' || opp.label === 'Deposit' ? 'Tiền gửi' : opp.label
                return (
                  <button
                    key={opp.key}
                    type="button"
                    onClick={() => setProductFilter(active ? 'ALL' : opp.key)}
                    className="text-left px-3.5 py-3 rounded-xl border transition cursor-pointer flex flex-col justify-start min-w-0"
                    style={{
                      backgroundColor: active ? T.primaryLight : T.cardBg,
                      borderColor: active ? T.primary : T.cardBorder,
                    }}
                  >
                    <div className="text-[12.5px] font-semibold leading-snug truncate" style={{ color: T.textSecondary }}>
                      {cleanLabel}
                    </div>
                    <div className="text-[24px] font-bold tabular-nums tracking-tight leading-none mt-1.5" style={{ color: T.textHeading }}>
                      {opp.value}
                    </div>
                    <div className="text-[12px] mt-1.5 leading-snug truncate" title={opp.sub} style={{ color: T.textMuted }}>
                      {opp.sub}
                    </div>
                  </button>
                )
              })}
            </div>
          </SectionCard>

          {/* 3. AI Opportunity Queue */}
          <div className="rounded-2xl border overflow-hidden" style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}>
            <div className="p-4 flex items-center justify-between gap-3 flex-wrap" style={{ borderBottom: `1px solid ${T.divider}` }}>
              <div className="flex items-center gap-2.5">
                <span
                  className="w-8 h-8 rounded-lg flex items-center justify-center text-white shrink-0"
                  style={{ backgroundColor: T.primary }}
                >
                  <Zap className="w-4 h-4" />
                </span>
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-[15.5px] font-extrabold" style={{ color: T.textHeading }}>
                      Danh sách cơ hội AI
                    </h3>
                    <span className="text-xs font-semibold" style={{ color: T.textSecondary }}>
                      ({opportunityQueue.length})
                    </span>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 flex-wrap">
                <VabSelect
                  value={productFilter}
                  onChange={setProductFilter}
                  menuMinWidth={190}
                  options={[
                    { value: 'ALL', label: 'Tất cả sản phẩm' },
                    { value: 'Deposit', label: 'Deposit / Tiền gửi' },
                    { value: 'CASA', label: 'CASA' },
                    { value: 'Thẻ', label: 'Thẻ tín dụng' },
                    { value: 'Vay', label: 'Vay' },
                    { value: 'Bảo hiểm', label: 'Bảo hiểm' },
                    { value: 'Retention', label: 'Cần giữ chân' },
                  ]}
                />
                <VabSelect
                  value={priorityFilter}
                  onChange={setPriorityFilter}
                  menuMinWidth={160}
                  options={[
                    { value: 'ALL', label: 'Mọi mức ưu tiên' },
                    { value: 'High', label: 'Cao' },
                    { value: 'Medium', label: 'Trung bình' },
                    { value: 'Low', label: 'Thấp' },
                  ]}
                />
                <div className="relative">
                  <Search className="w-3.5 h-3.5 absolute left-2.5 top-2" style={{ color: T.textLight }} />
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Tìm khách hàng..."
                    className="pl-8 pr-3 py-1.5 text-xs rounded-xl border bg-white focus:outline-none focus:border-[#1e4485]"
                    style={{ borderColor: T.cardBorder }}
                  />
                </div>
              </div>
            </div>

            <div className="overflow-x-auto bg-white">
              <table className="w-full text-left border-collapse text-[13px]">
                <thead>
                  <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}>
                    <th className="py-2.5 px-4 lbl">Khách hàng</th>
                    <th className="py-2.5 px-3 lbl">Phân khúc</th>
                    <th className="py-2.5 px-3 lbl">Nhóm SP</th>
                    <th className="py-2.5 px-3 lbl">Gợi ý sản phẩm</th>
                    <th className="py-2.5 px-3 lbl text-right">Điểm ưu tiên</th>
                    <th className="py-2.5 px-3 lbl">Lý do chính</th>
                    <th className="py-2.5 px-3 lbl">Ưu tiên</th>
                    <th className="py-2.5 px-4 lbl text-right">Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {pagedOpportunities.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="p-4">
                        <EmptyState
                          icon={Target}
                          title="Không có cơ hội phù hợp bộ lọc"
                          description="Thử thay đổi nhóm sản phẩm, mức độ ưu tiên hoặc từ khóa tìm kiếm."
                          actionLabel={
                            productFilter !== 'ALL' || priorityFilter !== 'ALL' || search.trim()
                              ? 'Xóa bộ lọc'
                              : undefined
                          }
                          onAction={() => {
                            setProductFilter('ALL')
                            setPriorityFilter('ALL')
                            setSearch('')
                          }}
                          compact
                        />
                      </td>
                    </tr>
                  ) : (
                    pagedOpportunities.map((row) => (
                    <tr
                      key={row.opp_id || `${row.cif}-${row.product_kpi}`}
                      className="hover:bg-[#f5f8fd] transition"
                      style={{ borderBottom: `1px solid ${T.divider}` }}
                    >
                      <td className="py-3 px-4 whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => onOpenCustomer(row.cif)}
                          className="flex items-center gap-2.5 text-left cursor-pointer"
                        >
                          <div
                            className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold text-white shrink-0"
                            style={{ backgroundColor: avatarColor(row.full_name) }}
                          >
                            {getInitials(row.full_name)}
                          </div>
                          <div>
                            <div className="font-bold hover:underline whitespace-nowrap" style={{ color: T.textHeading }}>
                              {row.full_name}
                            </div>
                            <div className="text-xs font-mono whitespace-nowrap" style={{ color: T.textMuted }}>
                              CIF {row.cif} · {row.branch_id}
                            </div>
                          </div>
                        </button>
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        <SegmentPill segment={row.segment} />
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        <span
                          className="px-2 py-0.5 rounded-md font-bold text-xs whitespace-nowrap"
                          style={{
                            backgroundColor: T.grayBg,
                            color: T.grayText,
                          }}
                        >
                          {row.product_kpi}
                        </span>
                      </td>
                      <td className="py-3 px-3 font-semibold min-w-[130px]" style={{ color: T.textHeading }}>
                        {row.recommendation}
                      </td>
                      <td className="py-3 px-3 text-center whitespace-nowrap">
                        <span
                          className="inline-flex items-center justify-center px-2.5 py-0.5 rounded-full font-extrabold tabular-nums whitespace-nowrap"
                          style={{
                            backgroundColor: T.warmBg,
                            color: T.textHeading,
                          }}
                        >
                          {row.can_create_lead === false || row.score == null ? '—' : `${row.score}/100`}
                        </span>
                      </td>
                      <td className="py-3 px-3 min-w-[135px] max-w-[260px]" style={{ color: T.textSecondary }}>
                        {row.driver}
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        <span
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-bold whitespace-nowrap"
                          style={{
                            backgroundColor: row.priority === 'High' ? T.errorBg : row.priority === 'Medium' ? T.warningBg : T.divider,
                            color: row.priority === 'High' ? T.errorDark : row.priority === 'Medium' ? T.warning : T.textSecondary,
                          }}
                        >
                          <span
                            className="w-1.5 h-1.5 rounded-full shrink-0"
                            style={{ backgroundColor: row.priority === 'High' ? T.error : row.priority === 'Medium' ? T.warning : T.textMuted }}
                          />
                          {row.priority === 'High' ? 'Cao' : row.priority === 'Medium' ? 'Trung bình' : 'Thấp'}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1.5">
                          {row.can_create_lead === false ? (
                            <button
                              type="button"
                              onClick={() => onOpenCustomer(row.cif)}
                              className="px-2.5 py-1 rounded-lg border text-xs font-semibold cursor-pointer"
                              style={{ backgroundColor: T.errorBg, borderColor: '#eab7aa', color: T.errorDark }}
                            >
                              {row.product_code === 'SUPPRESSED_NO_OFFER' ? 'Xem việc chăm sóc' : 'Theo dõi Lead'}
                            </button>
                          ) : (
                            <button
                              type="button"
                              onClick={() =>
                                onOpenLeadModal?.({
                                  cif: row.cif,
                                  full_name: row.full_name,
                                  product_code: row.product_code,
                                  product_name: row.recommendation,
                                  notes: row.driver,
                                })
                              }
                              className="px-2.5 py-1 rounded-lg border text-xs font-semibold cursor-pointer"
                              style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                            >
                              Tạo Lead
                            </button>
                          )}
                          <button
                            hidden={row.can_create_lead === false}
                            type="button"
                            onClick={() =>
                              setFeedbackTarget({
                                cif: row.cif,
                                full_name: row.full_name,
                                product_code: row.product_code,
                                product_name: row.recommendation,
                                initialMode: 'FOLLOW_UP',
                              })
                            }
                            className="p-1.5 rounded-lg border bg-white hover:bg-[#f5f8fd] cursor-pointer"
                            style={{ borderColor: T.cardBorder, color: T.primary }}
                            title="Hẹn follow-up"
                            aria-label="Hẹn follow-up"
                          >
                            <CalendarClock className="w-3.5 h-3.5" />
                          </button>
                          <button
                            hidden={row.can_create_lead === false}
                            type="button"
                            onClick={() =>
                              setFeedbackTarget({
                                cif: row.cif,
                                full_name: row.full_name,
                                product_code: row.product_code,
                                product_name: row.recommendation,
                                initialMode: 'REJECTED',
                              })
                            }
                            className="p-1.5 rounded-lg border bg-white hover:bg-[#fdecec] cursor-pointer"
                            style={{ borderColor: T.cardBorder, color: T.errorDark }}
                            title="Từ chối khuyến nghị & ghi nhận lý do"
                            aria-label="Từ chối khuyến nghị & ghi nhận lý do"
                          >
                            <ThumbsDown className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => onOpenCustomer(row.cif)}
                            className="p-1.5 rounded-lg border bg-white hover:bg-[#f5f8fd] cursor-pointer"
                            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                            title="Xem nhanh Customer 360"
                            aria-label="Xem nhanh Customer 360"
                          >
                            <Eye className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                  )}
                </tbody>
              </table>
            </div>
            {opportunityQueue.length > 0 && (
              <PaginationBar
                page={safeOppPage}
                pageSize={oppPageSize}
                total={opportunityQueue.length}
                onPageChange={setOppPage}
                onPageSizeChange={setOppPageSize}
                itemLabel="cơ hội"
              />
            )}
          </div>
        </div>
      )}

      {/* ================= SUB-TAB 2: TODAY (MY DAY) ================= */}
      {subTab === 'today' && data && (
        <div className="space-y-4">
          {/* Full-Width Today Workspace */}
          <div className="space-y-4">
            {/* 6 Today KPIs — single unified strip without nested boxes */}
            <div className="bg-white rounded-xl border overflow-hidden" style={{ borderColor: T.cardBorder }}>
              <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 divide-y sm:divide-y-0 sm:divide-x" style={{ borderColor: T.divider }}>
                {data.today.kpis.map((k) => (
                  <div key={k.key} className="p-4" style={{ borderColor: T.divider }}>
                    <div className="text-[12.5px] font-medium truncate" style={{ color: T.textSecondary }}>
                      {k.label}
                    </div>
                    <div className="text-[22px] font-bold tabular-nums mt-1.5 leading-tight" style={{ color: T.textHeading }}>
                      {k.value}
                    </div>
                    {k.progress !== undefined && (
                      <div className="w-full h-1.5 rounded-full overflow-hidden mt-2" style={{ backgroundColor: T.divider }}>
                        <div className="h-full rounded-full" style={{ width: `${k.progress}%`, backgroundColor: T.primary }} />
                      </div>
                    )}
                    <div className="text-[12px] mt-1.5 truncate" style={{ color: T.textMuted }}>
                      {String(k.sub || '').replace(/(\d+)\.(\d+)/g, '$1,$2')}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* AI Suggested Focus — clean 2-column priority bar without boxed sparkles slop */}
            <SectionCard title="Gợi ý ưu tiên hôm nay" bodyClassName="px-5 pb-4 pt-1">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {data.today.suggested_focus.map((f, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => {
                      setWorkFilter(f.filter_type)
                      setWorkPage(1)
                    }}
                    className="flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-lg text-left hover:opacity-90 transition cursor-pointer"
                    style={{ backgroundColor: T.warmBg }}
                  >
                    <span className="text-[13px] font-semibold leading-snug" style={{ color: T.textHeading }}>
                      {f.title}
                    </span>
                    <span className="text-[12px] font-semibold shrink-0" style={{ color: T.primaryDark }}>
                      Lọc →
                    </span>
                  </button>
                ))}
              </div>
            </SectionCard>

            {/* Priority Work Queue */}
            <div className="bg-white rounded-2xl border overflow-hidden" style={{ borderColor: T.cardBorder }}>
              <div className="p-4 pb-2.5 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>
                    Công việc ưu tiên
                  </span>
                  <span className="px-2 py-0.5 rounded-full text-xs font-extrabold text-white" style={{ backgroundColor: T.grayBg, color: T.grayText }}>
                    {data.today.counts.all}
                  </span>
                </div>
              </div>

              {/* Filter Pills */}
              <div className="px-4 pb-3 flex flex-wrap gap-1.5">
                {[
                  { key: 'all', label: 'Tất cả', count: data.today.counts.all },
                  { key: 'high', label: 'Ưu tiên cao', count: data.today.counts.high ?? 0 },
                  { key: 'service', label: 'Vấn đề DV', count: data.today.counts.service },
                  { key: 'callback', label: 'Lịch hẹn Lead', count: data.today.counts.callback ?? 0 },
                  { key: 'maturity', label: 'Đáo hạn', count: data.today.counts.maturity },
                  { key: 'followup', label: 'Sau thời gian hạ nhiệt', count: data.today.counts.followup },
                  { key: 'opportunity', label: 'Cơ hội NBO', count: data.today.counts.opportunity },
                  { key: 'alert', label: 'Cảnh báo', count: data.today.counts.alert },
                ].map((f) => {
                  const active = workFilter === f.key
                  return (
                    <button
                      key={f.key}
                      type="button"
                      onClick={() => {
                        setWorkFilter(f.key)
                        setWorkPage(1)
                      }}
                      className="px-3 py-1 rounded-lg text-xs font-bold border transition cursor-pointer"
                      style={{
                        backgroundColor: active ? T.primary : T.cardBg,
                        borderColor: active ? T.primary : T.cardBorder,
                        color: active ? '#ffffff' : T.textBody,
                      }}
                    >
                      {f.label} <span className="opacity-75">({f.count})</span>
                    </button>
                  )
                })}
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-[13px]">
                  <thead>
                    <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}>
                      <th className="py-2.5 px-3.5 lbl">Khách hàng</th>
                      <th className="py-2.5 px-2.5 lbl">Lý do cần xử lý</th>
                      <th className="py-2.5 px-2.5 lbl">Loại</th>
                      <th className="py-2.5 px-2.5 lbl">Đề xuất hành động</th>
                      <th className="py-2.5 px-2.5 lbl">Hạn xử lý</th>
                      <th className="py-2.5 px-2.5 lbl">Trạng thái</th>
                      <th className="py-2.5 px-3.5 lbl text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pagedWork.length === 0 ? (
                      <tr>
                        <td colSpan={7} className="p-4">
                          <EmptyState
                            icon={CheckCircle2}
                            title="Không có việc cần xử lý trong mục này"
                            description={
                              workFilter !== 'all'
                                ? 'Không có công việc nào thuộc phân loại đang chọn.'
                                : 'Bạn đã xử lý xong toàn bộ danh sách việc hôm nay.'
                            }
                            actionLabel={workFilter !== 'all' ? 'Xem tất cả công việc' : undefined}
                            onAction={
                              workFilter !== 'all'
                                ? () => {
                                    setWorkFilter('all')
                                    setWorkPage(1)
                                  }
                                : undefined
                            }
                            compact
                          />
                        </td>
                      </tr>
                    ) : (
                      pagedWork.map((w) => {
                      const isDone = w.status === 'Hoàn thành'
                      const isSelected = activeTodayCust && String(activeTodayCust.cif) === String(w.cif)
                      return (
                        <tr
                          key={w.item_key}
                          onClick={() => selectTodayCustomer(w.cif)}
                          className="cursor-pointer transition hover:bg-[#f5f8fd]"
                          style={{
                            backgroundColor: isSelected ? T.primaryLight : undefined,
                            borderBottom: `1px solid ${T.divider}`,
                            opacity: isDone ? 0.65 : 1,
                          }}
                        >
                          <td className="py-3 px-3.5 whitespace-nowrap">
                            <div className="font-semibold" style={{ color: T.textHeading }}>{w.full_name}</div>
                            <div className="text-[12px] tabular-nums" style={{ color: T.textMuted }}>CIF {w.cif} · {w.segment}</div>
                          </td>
                          <td className="py-3 px-2.5 font-medium leading-snug max-w-[240px]" style={{ color: T.textBody }}>
                            {humanizeBankingText(w.reason).replace(/(\d+)\s+ngày/g, '$1\u00A0ngày')}
                          </td>
                          <td className="py-3 px-2.5 whitespace-nowrap">
                            <span
                              className="px-2 py-0.5 rounded-md text-[12px] font-semibold whitespace-nowrap"
                              style={{
                                backgroundColor: w.type === 'service' ? T.errorBg : w.type === 'maturity' ? T.warningBg : T.blueBg,
                                color: w.type === 'service' ? T.errorDark : w.type === 'maturity' ? T.warning : T.blue,
                              }}
                            >
                              {w.type_label}
                            </span>
                          </td>
                          <td className="py-3 px-2.5 min-w-[200px] leading-snug font-medium" style={{ color: T.textHeading }}>
                            {w.nba}
                          </td>
                          <td className="py-3 px-2.5 whitespace-nowrap">
                            {w.sla_label ? (
                              <span
                                className="inline-flex px-2 py-0.5 rounded-md text-[12px] font-semibold"
                                style={{
                                  backgroundColor: slaBadgeStyle(w.sla_status).bg,
                                  color: slaBadgeStyle(w.sla_status).fg,
                                }}
                              >
                                {w.sla_label}
                              </span>
                            ) : (
                              <span className="text-[12.5px] font-medium tabular-nums" style={{ color: T.textSecondary }}>
                                {w.deadline || '—'}
                              </span>
                            )}
                          </td>
                          <td className="py-3 px-2.5 whitespace-nowrap">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation()
                                handleToggleWorkStatus(w)
                              }}
                              className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md text-[12px] font-semibold cursor-pointer whitespace-nowrap"
                              style={{
                                backgroundColor: isDone ? T.successBg : T.warningBg,
                                color: isDone ? T.successDark : T.warning,
                              }}
                              title="Bấm để đánh dấu Hoàn thành / Mở lại"
                              aria-label="Bấm để đánh dấu Hoàn thành / Mở lại"
                            >
                              <CheckCircle2 className="w-3 h-3" />
                              {w.status}
                            </button>
                          </td>
                          <td className="py-3 px-3.5 text-right whitespace-nowrap">
                            <div className="inline-flex items-center gap-1">
                              {w.lead_id && (
                                <button
                                  type="button"
                                  onClick={(e) => {
                                    e.stopPropagation()
                                    setActiveLeadId(w.lead_id)
                                  }}
                                  className="px-2.5 py-1 rounded-lg border bg-white text-[12px] font-semibold cursor-pointer hover:bg-[#e8effa]"
                                  style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                                  title="Mở chi tiết Lead & đặt lịch"
                                >
                                  Lead
                                </button>
                              )}
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  selectTodayCustomer(w.cif, true)
                                }}
                                className="w-8 h-8 rounded-lg border bg-white hover:bg-[#e6eefb] flex items-center justify-center cursor-pointer"
                                style={{ borderColor: T.cardBorder, color: T.blue }}
                                title="Ghi Smart Note"
                                aria-label="Ghi Smart Note"
                              >
                                <FileEdit className="w-3.5 h-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  onOpenCustomer(w.cif)
                                }}
                                className="w-8 h-8 rounded-lg border bg-white hover:bg-[#f5f8fd] flex items-center justify-center cursor-pointer"
                                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                                title="Xem nhanh hồ sơ khách hàng"
                                aria-label="Xem nhanh hồ sơ khách hàng"
                              >
                                <Eye className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      )
                    })
                    )}
                  </tbody>
                </table>
              </div>

              {/* Pagination Footer */}
              <PaginationBar
                page={safeWorkPage}
                pageSize={workPageSize}
                total={filteredWork.length}
                onPageChange={setWorkPage}
                onPageSizeChange={setWorkPageSize}
                pageSizeOptions={[6, 10, 20]}
                itemLabel="công việc"
              />
            </div>
          </div>

        </div>
      )}

      <RecommendationFeedbackModal
        target={feedbackTarget}
        username={username}
        onClose={() => setFeedbackTarget(null)}
        onSaved={() => {
          loadPortfolio()
          onDataChanged?.()
        }}
        showToast={showToast}
      />

      <LeadDetailDrawer
        leadId={activeLeadId}
        username={username}
        onClose={() => setActiveLeadId(null)}
        onUpdated={() => {
          loadPortfolio()
          onDataChanged?.()
        }}
        onOpenCustomer={onOpenCustomer}
        showToast={showToast}
      />
    </div>
  )
}
