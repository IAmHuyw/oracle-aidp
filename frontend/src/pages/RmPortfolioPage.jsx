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
import VabSelect from '../components/VabSelect'
import RecommendationFeedbackModal from '../components/RecommendationFeedbackModal'
import { avatarColor, fmtVnd, getInitials, SectionCard, SegmentPill, T } from '../lib/theme'
import SmartNoteWorkspace from './SmartNotePage'

export default function RmPortfolioView({
  username,
  status,
  customers = [],
  onOpenCustomer,
  onAskAiForCustomer,
  onOpenLeadModal,
  onOpenPdfPage,
  onDataChanged,
  showToast,
}) {
  const [subTab, setSubTab] = useState('portfolio') // portfolio | today
  const [data, setData] = useState(null)
  const [productFilter, setProductFilter] = useState('ALL')
  const [priorityFilter, setPriorityFilter] = useState('ALL')
  const [search, setSearch] = useState('')
  const [workFilter, setWorkFilter] = useState('all')
  const [workPage, setWorkPage] = useState(1)
  const [activeTodayCust, setActiveTodayCust] = useState(null)
  const [noteDrawerOpen, setNoteDrawerOpen] = useState(false)
  const [feedbackTarget, setFeedbackTarget] = useState(null)

  const loadPortfolio = async () => {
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
      showToast?.(err.message, 'error')
    }
  }

  useEffect(() => {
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
    if (openDrawer) setNoteDrawerOpen(true)
  }

  if (!data) {
    return (
      <div className="py-16 text-center text-xs" style={{ color: T.textMuted }}>
        Đang tải Danh mục RM...
      </div>
    )
  }

  const workQueue = data.today?.work_queue || []
  const filteredWork = workFilter === 'all' ? workQueue : workQueue.filter((w) => w.type === workFilter)
  const pageSize = 6
  const totalPages = Math.max(1, Math.ceil(filteredWork.length / pageSize))
  const pagedWork = filteredWork.slice((workPage - 1) * pageSize, workPage * pageSize)

  return (
    <div className="space-y-4 fade-up">
      {/* Sub-tab Switcher (matches Template Zk: Portfolio / All Customers & Today / My Day) */}
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div className="flex items-center gap-2.5">
          {[
            { key: 'portfolio', label: 'Danh mục', sub: 'Tất cả KH' },
            { key: 'today', label: 'Hôm nay', sub: 'Việc cần làm' },
          ].map((t) => {
            const active = subTab === t.key
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setSubTab(t.key)}
                className="inline-flex items-baseline gap-2 px-4 py-2 rounded-xl border transition cursor-pointer"
                style={{
                  backgroundColor: active ? T.primary : T.cardBg,
                  borderColor: active ? T.primary : T.cardBorder,
                }}
              >
                <span className="text-[13.5px] font-extrabold" style={{ color: active ? '#ffffff' : T.textHeading }}>
                  {t.label}
                </span>
                <span className="text-[11px] font-semibold" style={{ color: active ? 'rgba(255,255,255,0.7)' : T.textLight }}>
                  / {t.sub}
                </span>
              </button>
            )
          })}
        </div>

        <div className="flex items-center gap-2">
          <span
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold bg-white border"
            style={{ borderColor: T.cardBorder, color: T.textBody }}
          >
            <Calendar className="w-3.5 h-3.5" style={{ color: T.primary }} />
            Tháng 12/2026
          </span>
          <button
            type="button"
            onClick={loadPortfolio}
            className="p-2 rounded-lg bg-white border hover:bg-[#f5f8fd] cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
            title="Làm mới"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* ================= SUB-TAB 1: PORTFOLIO (ALL CUSTOMERS) ================= */}
      {subTab === 'portfolio' && (
        <div className="space-y-6">
          {/* 1. Sản phẩm chỉ tiêu (KPI) — 6 Spacious Progress Cards (3x2 up to 2xl) */}
          <SectionCard
            title="Sản phẩm chỉ tiêu (KPI)"
            action={
              <span
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-bold"
                style={{ backgroundColor: T.primaryLight, color: T.primary }}
              >
                <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: T.primary }} />
                Đang theo dõi
              </span>
            }
            bodyClassName="px-5 pb-5 pt-2"
          >
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
              {data.kpi_targets.map((k) => (
                <div
                  key={k.key}
                  className="p-3 rounded-xl border bg-white space-y-2 hover:shadow-xs transition min-w-0"
                  style={{ borderColor: T.cardBorder, borderTopWidth: 3, borderTopColor: k.color }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold truncate" style={{ color: T.textMuted }}>
                      {k.label}
                    </span>
                    <span className="text-[16px] font-extrabold tabular-nums" style={{ color: k.color }}>
                      {k.progress}%
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full overflow-hidden" style={{ backgroundColor: T.divider }}>
                    <div
                      className="h-full rounded-full transition-all"
                      style={{ width: `${k.progress}%`, backgroundColor: k.color }}
                    />
                  </div>
                  <div className="text-[11px] pt-0.5 font-bold tabular-nums whitespace-nowrap truncate" style={{ color: T.textHeading }}>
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
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-bold"
                style={{ backgroundColor: T.blueBg, color: T.blue }}
              >
                7 nhóm
              </span>
            }
            bodyClassName="px-5 pb-5 pt-2"
          >
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5">
              {data.business_opportunities.map((opp) => {
                const active = productFilter === opp.key
                return (
                  <button
                    key={opp.key}
                    type="button"
                    onClick={() => setProductFilter(active ? 'ALL' : opp.key)}
                    className="text-left px-3 py-2.5 rounded-xl border transition cursor-pointer hover:shadow-xs flex flex-col justify-start min-w-0"
                    style={{
                      backgroundColor: active ? T.primaryLight : T.cardBg,
                      borderColor: active ? opp.color : T.cardBorder,
                      borderTopWidth: 3,
                      borderTopColor: opp.color,
                    }}
                  >
                    <div className="text-[11px] font-bold uppercase tracking-wide leading-snug truncate" style={{ color: T.textMuted }}>
                      {opp.label}
                    </div>
                    <div className="text-[26px] font-extrabold tabular-nums tracking-tight leading-none mt-1.5" style={{ color: T.textHeading }}>
                      {opp.value}
                    </div>
                    <div className="text-[11.5px] mt-1.5 leading-snug truncate" title={opp.sub} style={{ color: T.textSecondary }}>
                      {opp.sub}
                    </div>
                  </button>
                )
              })}
            </div>
          </SectionCard>

          {/* 3. AI Opportunity Queue */}
          <div className="rounded-2xl border overflow-hidden" style={{ backgroundColor: T.deepWarmBg, borderColor: T.cardBorder }}>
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
                    <span
                      className="text-[10px] font-extrabold px-2 py-0.5 rounded-full text-white"
                      style={{ backgroundColor: T.accent }}
                    >
                      ƯU TIÊN CAO
                    </span>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 flex-wrap">
                <VabSelect
                  value={productFilter}
                  onChange={setProductFilter}
                  menuMinWidth={170}
                  options={[
                    { value: 'ALL', label: 'Tất cả sản phẩm' },
                    { value: 'Thẻ', label: 'Thẻ' },
                    { value: 'Deposit', label: 'Tiền gửi' },
                    { value: 'CASA', label: 'CASA' },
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
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}>
                    <th className="py-2.5 px-4 lbl">Khách hàng</th>
                    <th className="py-2.5 px-3 lbl">Phân khúc</th>
                    <th className="py-2.5 px-3 lbl">Nhóm SP</th>
                    <th className="py-2.5 px-3 lbl">Gợi ý (NBO)</th>
                    <th className="py-2.5 px-3 lbl text-center">Điểm AI</th>
                    <th className="py-2.5 px-3 lbl">Lý do chính</th>
                    <th className="py-2.5 px-3 lbl">Ưu tiên</th>
                    <th className="py-2.5 px-4 lbl text-right">Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {data.opportunity_queue.map((row) => (
                    <tr
                      key={row.cif}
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
                            className="w-8 h-8 rounded-full flex items-center justify-center text-[11px] font-bold text-white shrink-0"
                            style={{ backgroundColor: avatarColor(row.full_name) }}
                          >
                            {getInitials(row.full_name)}
                          </div>
                          <div>
                            <div className="font-bold hover:underline whitespace-nowrap" style={{ color: T.textHeading }}>
                              {row.full_name}
                            </div>
                            <div className="text-[10.5px] font-mono whitespace-nowrap" style={{ color: T.textMuted }}>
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
                          className="px-2 py-0.5 rounded-md font-bold text-[11px] whitespace-nowrap"
                          style={{
                            backgroundColor: row.product_kpi === 'Thẻ' ? T.warningBg : row.product_kpi === 'Deposit' ? T.successBg : T.purpleBg,
                            color: row.product_kpi === 'Thẻ' ? T.warning : row.product_kpi === 'Deposit' ? T.successDark : T.purple,
                          }}
                        >
                          {row.product_kpi}
                        </span>
                      </td>
                      <td className="py-3 px-3 font-semibold min-w-[180px]" style={{ color: T.textHeading }}>
                        {row.recommendation}
                      </td>
                      <td className="py-3 px-3 text-center whitespace-nowrap">
                        <span
                          className="inline-flex items-center justify-center px-2.5 py-0.5 rounded-full font-extrabold tabular-nums whitespace-nowrap"
                          style={{
                            backgroundColor: row.score >= 85 ? T.successBg : T.warningBg,
                            color: row.score >= 85 ? T.successDark : T.warning,
                          }}
                        >
                          {row.score}%
                        </span>
                      </td>
                      <td className="py-3 px-3 min-w-[200px] max-w-[260px]" style={{ color: T.textSecondary }}>
                        {row.driver}
                      </td>
                      <td className="py-3 px-3 whitespace-nowrap">
                        <span
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-bold whitespace-nowrap"
                          style={{
                            backgroundColor: row.priority === 'High' ? T.errorBg : row.priority === 'Medium' ? T.warningBg : T.divider,
                            color: row.priority === 'High' ? T.errorDark : row.priority === 'Medium' ? T.warning : T.textSecondary,
                          }}
                        >
                          <span
                            className="w-1.5 h-1.5 rounded-full shrink-0"
                            style={{ backgroundColor: row.priority === 'High' ? T.error : row.priority === 'Medium' ? T.primary : T.textMuted }}
                          />
                          {row.priority === 'High' ? 'Cao' : row.priority === 'Medium' ? 'Trung bình' : 'Thấp'}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1.5">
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
                            className="px-2.5 py-1 rounded-lg text-[11px] font-bold text-white cursor-pointer"
                            style={{ backgroundColor: T.primary }}
                          >
                            Tạo Lead
                          </button>
                          <button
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
                          >
                            <CalendarClock className="w-3.5 h-3.5" />
                          </button>
                          <button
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
                          >
                            <ThumbsDown className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => onOpenCustomer(row.cif)}
                            className="p-1.5 rounded-lg border bg-white hover:bg-[#f5f8fd] cursor-pointer"
                            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                            title="Xem nhanh Customer 360"
                          >
                            <Eye className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ================= SUB-TAB 2: TODAY (MY DAY) ================= */}
      {subTab === 'today' && (
        <div className="space-y-4">
          {/* Full-Width Today Workspace */}
          <div className="space-y-4">
            {/* 6 Today KPIs */}
            <div className="bg-white rounded-2xl border p-4" style={{ borderColor: T.cardBorder }}>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
                {data.today.kpis.map((k, idx) => (
                  <div
                    key={k.key}
                    className="p-3 rounded-xl border"
                    style={{
                      backgroundColor: idx === 0 ? T.sidebarBg : T.cardBg,
                      borderColor: idx === 0 ? T.sidebarBg : T.cardBorder,
                    }}
                  >
                    <div className="text-[10px] font-bold uppercase tracking-wide truncate" style={{ color: idx === 0 ? 'rgba(255,255,255,0.65)' : T.textMuted }}>
                      {k.label}
                    </div>
                    <div className="text-[22px] font-extrabold tabular-nums mt-1 leading-tight" style={{ color: idx === 0 ? '#ffffff' : k.color }}>
                      {k.value}
                    </div>
                    {k.progress !== undefined && (
                      <div className="w-full h-1.5 rounded-full overflow-hidden mt-1.5" style={{ backgroundColor: T.divider }}>
                        <div className="h-full rounded-full" style={{ width: `${k.progress}%`, backgroundColor: k.color }} />
                      </div>
                    )}
                    <div className="text-[10px] mt-1 truncate" style={{ color: idx === 0 ? 'rgba(255,255,255,0.75)' : T.textSecondary }}>
                      {k.sub}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* AI Suggested Focus (4 cards) */}
            <div className="rounded-2xl border p-4 space-y-3" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-1 h-4.5 rounded-xs" style={{ backgroundColor: T.primary }} />
                  <h3 className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>
                    Gợi ý ưu tiên hôm nay
                  </h3>
                </div>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {data.today.suggested_focus.map((f, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => {
                      setWorkFilter(f.filter_type)
                      setWorkPage(1)
                    }}
                    className="flex items-center gap-3 p-3 rounded-xl bg-white border text-left hover:border-[#1e4485] transition cursor-pointer"
                    style={{ borderColor: T.cardBorder }}
                  >
                    <span
                      className="w-9 h-9 rounded-lg flex items-center justify-center shrink-0"
                      style={{ backgroundColor: f.bg, color: f.color }}
                    >
                      <Sparkles className="w-4 h-4" />
                    </span>
                    <span className="text-xs font-bold leading-snug" style={{ color: T.textHeading }}>
                      {f.title}
                    </span>
                  </button>
                ))}
              </div>
            </div>

            {/* Priority Work Queue */}
            <div className="bg-white rounded-2xl border overflow-hidden" style={{ borderColor: T.cardBorder }}>
              <div className="p-4 pb-2.5 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>
                    Công việc ưu tiên
                  </span>
                  <span className="px-2 py-0.5 rounded-full text-[11px] font-extrabold text-white" style={{ backgroundColor: T.error }}>
                    {data.today.counts.all}
                  </span>
                </div>
              </div>

              {/* Filter Pills */}
              <div className="px-4 pb-3 flex flex-wrap gap-1.5">
                {[
                  { key: 'all', label: 'Tất cả', count: data.today.counts.all },
                  { key: 'service', label: 'Vấn đề DV', count: data.today.counts.service },
                  { key: 'maturity', label: 'Đáo hạn', count: data.today.counts.maturity },
                  { key: 'followup', label: 'Sau 48h hạ nhiệt', count: data.today.counts.followup },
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
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}>
                      <th className="py-2.5 px-3.5 lbl">Khách hàng</th>
                      <th className="py-2.5 px-2.5 lbl">Lý do cần xử lý</th>
                      <th className="py-2.5 px-2.5 lbl">Loại</th>
                      <th className="py-2.5 px-2.5 lbl">NBO / NBA</th>
                      <th className="py-2.5 px-2.5 lbl">Trạng thái</th>
                      <th className="py-2.5 px-3.5 lbl text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pagedWork.map((w) => {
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
                          <td className="py-2.5 px-3.5 whitespace-nowrap">
                            <div className="font-bold" style={{ color: T.textHeading }}>{w.full_name}</div>
                            <div className="text-[10.5px] font-mono" style={{ color: T.textMuted }}>CIF {w.cif} · {w.segment}</div>
                          </td>
                          <td className="py-2.5 px-2.5 font-medium leading-snug" style={{ color: T.textBody }}>{w.reason}</td>
                          <td className="py-2.5 px-2.5 whitespace-nowrap">
                            <span
                              className="px-2 py-0.5 rounded-md text-[10.5px] font-bold whitespace-nowrap"
                              style={{
                                backgroundColor: w.type === 'service' ? T.errorBg : w.type === 'maturity' ? T.warningBg : T.blueBg,
                                color: w.type === 'service' ? T.errorDark : w.type === 'maturity' ? T.warning : T.blue,
                              }}
                            >
                              {w.type_label}
                            </span>
                          </td>
                          <td className="py-2.5 px-2.5 min-w-[220px] leading-snug font-medium" style={{ color: T.textHeading }}>
                            {w.nba}
                          </td>
                          <td className="py-2.5 px-2.5 whitespace-nowrap">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation()
                                handleToggleWorkStatus(w)
                              }}
                              className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10.5px] font-bold cursor-pointer whitespace-nowrap"
                              style={{
                                backgroundColor: isDone ? T.successBg : T.warningBg,
                                color: isDone ? T.successDark : T.warning,
                              }}
                              title="Bấm để đánh dấu Hoàn thành / Mở lại"
                            >
                              <CheckCircle2 className="w-3 h-3" />
                              {w.status}
                            </button>
                          </td>
                          <td className="py-2.5 px-3.5 text-right whitespace-nowrap">
                            <div className="inline-flex items-center gap-1">
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  selectTodayCustomer(w.cif, true)
                                }}
                                className="p-1.5 rounded-lg border bg-white hover:bg-[#e6eefb] cursor-pointer"
                                style={{ borderColor: T.cardBorder, color: T.blue }}
                                title="Ghi Smart Note"
                              >
                                <FileEdit className="w-3.5 h-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  onAskAiForCustomer?.({ cif: w.cif, full_name: w.full_name })
                                }}
                                className="p-1.5 rounded-lg border bg-white hover:bg-[#e8effa] cursor-pointer"
                                style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                                title="Hỏi Trợ lý AI"
                              >
                                <Sparkles className="w-3.5 h-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  setFeedbackTarget({
                                    cif: w.cif,
                                    full_name: w.full_name,
                                    product_name: w.nba,
                                    item_key: w.item_key,
                                    initialMode: 'REJECTED',
                                  })
                                }}
                                className="p-1.5 rounded-lg border bg-white hover:bg-[#fdecec] cursor-pointer"
                                style={{ borderColor: T.cardBorder, color: T.errorDark }}
                                title="Từ chối khuyến nghị / Hẹn follow-up"
                              >
                                <ThumbsDown className="w-3.5 h-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  onOpenCustomer(w.cif)
                                }}
                                className="p-1.5 rounded-lg border bg-white hover:bg-[#f5f8fd] cursor-pointer"
                                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                                title="Xem nhanh Customer 360"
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

              {/* Pagination Footer */}
              <div className="px-4 py-2.5 flex items-center justify-between text-xs" style={{ borderTop: `1px solid ${T.divider}`, color: T.textMuted }}>
                <span>
                  Hiển thị {filteredWork.length === 0 ? 0 : (workPage - 1) * pageSize + 1} –{' '}
                  {Math.min(workPage * pageSize, filteredWork.length)} / {filteredWork.length}
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={workPage <= 1}
                    onClick={() => setWorkPage((p) => Math.max(1, p - 1))}
                    className="px-2.5 py-1 rounded-lg border bg-white disabled:opacity-40 cursor-pointer"
                    style={{ borderColor: T.cardBorder }}
                  >
                    Trước
                  </button>
                  <span className="font-bold px-1.5" style={{ color: T.textHeading }}>
                    {workPage} / {totalPages}
                  </span>
                  <button
                    type="button"
                    disabled={workPage >= totalPages}
                    onClick={() => setWorkPage((p) => Math.min(totalPages, p + 1))}
                    className="px-2.5 py-1 rounded-lg border bg-white disabled:opacity-40 cursor-pointer"
                    style={{ borderColor: T.cardBorder }}
                  >
                    Sau
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Slide-over Smart Note Side Drawer (opens only when RM clicks Ghi Smart Note) */}
          {noteDrawerOpen && activeTodayCust && (
            <div className="fixed inset-0 z-50 flex justify-end">
              <div
                className="fixed inset-0 bg-slate-900/35 backdrop-blur-[1px]"
                onClick={() => setNoteDrawerOpen(false)}
              />
              <div
                className="relative z-10 w-full max-w-lg h-full flex flex-col border-l shadow-2xl overflow-hidden"
                style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
              >
                <div
                  className="px-4 py-3 flex items-center justify-between gap-2 shrink-0"
                  style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
                >
                  <div className="min-w-0">
                    <div className="text-xs font-extrabold truncate" style={{ color: T.textHeading }}>
                      Smart Note · {activeTodayCust.full_name}
                    </div>
                    <div className="text-[10.5px] font-mono" style={{ color: T.textMuted }}>
                      CIF {activeTodayCust.cif} · {activeTodayCust.segment || ''}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {onAskAiForCustomer && (
                      <button
                        type="button"
                        onClick={() => {
                          setNoteDrawerOpen(false)
                          onAskAiForCustomer(activeTodayCust)
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-bold text-white cursor-pointer hover:opacity-95"
                        style={{ backgroundColor: T.primary }}
                      >
                        <Sparkles className="w-3 h-3" /> Hỏi Trợ lý AI
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setNoteDrawerOpen(false)}
                      className="w-7 h-7 rounded-lg border bg-white flex items-center justify-center cursor-pointer"
                      style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                <div className="flex-1 overflow-y-auto p-3">
                  <SmartNoteWorkspace
                    key={activeTodayCust.cif}
                    username={username}
                    customers={customers}
                    lockedCustomer={activeTodayCust}
                    compact
                    showToast={showToast}
                    onSaved={() => {
                      loadPortfolio()
                      onDataChanged?.()
                      setNoteDrawerOpen(false)
                    }}
                  />
                </div>
              </div>
            </div>
          )}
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
    </div>
  )
}
