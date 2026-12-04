import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Bell,
  Calendar,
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
  TrendingUp,
  Users,
  Wallet,
  Zap,
} from 'lucide-react'
import { api } from '../api'
import { avatarColor, fmtVnd, getInitials, SectionCard, SegmentPill, T } from '../theme'
import RmCopilotPanel from './RmCopilotPanel'
import SmartNoteWorkspace from './SmartNoteWorkspace'

export default function RmPortfolioView({
  username,
  status,
  customers = [],
  onOpenCustomer,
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
  const [rightTab, setRightTab] = useState('ai') // ai | note
  const [activeTodayCust, setActiveTodayCust] = useState(null)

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

  const selectTodayCustomer = (cif, switchTab = null) => {
    const found = customers.find((c) => String(c.cif) === String(cif))
    if (found) setActiveTodayCust(found)
    if (switchTab) setRightTab(switchTab)
  }

  if (!data) {
    return (
      <div className="py-16 text-center text-xs" style={{ color: T.textMuted }}>
        Đang tải RM Portfolio...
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
            { key: 'portfolio', label: 'Portfolio', sub: 'All Customers' },
            { key: 'today', label: 'Today', sub: 'My Day' },
          ].map((t) => {
            const active = subTab === t.key
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setSubTab(t.key)}
                className="inline-flex items-baseline gap-2 px-4 py-2 rounded-xl border transition cursor-pointer"
                style={{
                  backgroundColor: active ? T.textHeading : '#ffffff',
                  borderColor: active ? T.textHeading : T.cardBorder,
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
            Tháng 06/2026
          </span>
          <button
            type="button"
            onClick={loadPortfolio}
            className="p-2 rounded-lg bg-white border hover:bg-[#faf7f1] cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
            title="Làm mới"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* ================= SUB-TAB 1: PORTFOLIO (ALL CUSTOMERS) ================= */}
      {subTab === 'portfolio' && (
        <div className="space-y-4">
          {/* 1. Sản phẩm chỉ tiêu (KPI) — 6 Progress Cards */}
          <SectionCard
            title="Sản phẩm chỉ tiêu (KPI)"
            subtitle="Tiến độ tháng 06/2026 so với kế hoạch"
            action={
              <span
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-bold"
                style={{ backgroundColor: T.warningBg, color: T.primaryDark }}
              >
                <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: T.primary }} />
                Đang theo dõi
              </span>
            }
            bodyClassName="px-4 pb-4 pt-1"
          >
            <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
              {data.kpi_targets.map((k) => (
                <div
                  key={k.key}
                  className="p-3.5 rounded-xl border bg-white space-y-2 hover:shadow-xs transition"
                  style={{ borderColor: T.cardBorder, borderTopWidth: 3, borderTopColor: k.color }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-bold truncate" style={{ color: T.textMuted }}>
                      {k.label}
                    </span>
                    <span className="text-[15px] font-extrabold tabular-nums" style={{ color: k.color }}>
                      {k.progress}%
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: T.divider }}>
                    <div
                      className="h-full rounded-full transition-all"
                      style={{ width: `${k.progress}%`, backgroundColor: k.color }}
                    />
                  </div>
                  <div className="flex items-center justify-between text-[10.5px]" style={{ color: T.textMuted }}>
                    <span className="font-bold" style={{ color: T.textHeading }}>{k.current}</span>
                    <span>{k.target}</span>
                  </div>
                </div>
              ))}
            </div>
          </SectionCard>

          {/* 2. Cơ hội kinh doanh — 7 Cards */}
          <SectionCard
            title="Cơ hội kinh doanh"
            subtitle="Phân bổ theo nhóm sản phẩm — bấm vào từng nhóm để lọc AI Opportunity Queue"
            action={
              <span
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-bold"
                style={{ backgroundColor: T.blueBg, color: T.blue }}
              >
                7 nhóm
              </span>
            }
            bodyClassName="px-4 pb-4 pt-1"
          >
            <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 gap-2.5">
              {data.business_opportunities.map((opp) => {
                const active = productFilter === opp.key
                return (
                  <button
                    key={opp.key}
                    type="button"
                    onClick={() => setProductFilter(active ? 'ALL' : opp.key)}
                    className="text-left p-3 rounded-xl border transition cursor-pointer hover:shadow-xs"
                    style={{
                      backgroundColor: active ? opp.bg : '#ffffff',
                      borderColor: active ? opp.color : T.cardBorder,
                      borderTopWidth: 3,
                      borderTopColor: opp.color,
                    }}
                  >
                    <div className="text-[10.5px] font-bold uppercase tracking-wide line-clamp-2 min-h-[28px]" style={{ color: T.textMuted }}>
                      {opp.label}
                    </div>
                    <div className="text-[26px] font-extrabold tabular-nums leading-none mt-1.5" style={{ color: T.textHeading }}>
                      {opp.value}
                    </div>
                    <div className="text-[10.5px] mt-1.5 line-clamp-2 leading-snug" style={{ color: T.textSecondary }}>
                      {opp.sub}
                    </div>
                  </button>
                )
              })}
            </div>
          </SectionCard>

          {/* 3. AI Opportunity Queue (TOP PRIORITY) */}
          <div className="rounded-2xl border overflow-hidden" style={{ backgroundColor: '#fffaf0', borderColor: T.cardBorder }}>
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
                      AI Opportunity Queue
                    </h3>
                    <span
                      className="text-[10px] font-extrabold px-2 py-0.5 rounded-full text-white"
                      style={{ backgroundColor: T.primary }}
                    >
                      TOP PRIORITY
                    </span>
                  </div>
                  <div className="text-xs" style={{ color: T.textMuted }}>
                    Danh sách khách hàng có điểm xác suất chốt đơn (MLflow) cao nhất giúp đạt KPI
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 flex-wrap">
                <select
                  value={productFilter}
                  onChange={(e) => setProductFilter(e.target.value)}
                  className="text-xs px-3 py-1.5 rounded-xl border bg-white font-semibold"
                  style={{ borderColor: T.cardBorder }}
                >
                  <option value="ALL">All Products</option>
                  <option value="Thẻ">Thẻ</option>
                  <option value="Deposit">Deposit</option>
                  <option value="CASA">CASA</option>
                </select>
                <select
                  value={priorityFilter}
                  onChange={(e) => setPriorityFilter(e.target.value)}
                  className="text-xs px-3 py-1.5 rounded-xl border bg-white font-semibold"
                  style={{ borderColor: T.cardBorder }}
                >
                  <option value="ALL">All Priority</option>
                  <option value="High">High</option>
                  <option value="Medium">Medium</option>
                  <option value="Low">Low</option>
                </select>
                <div className="relative">
                  <Search className="w-3.5 h-3.5 absolute left-2.5 top-2" style={{ color: T.textLight }} />
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Tìm khách hàng..."
                    className="pl-8 pr-3 py-1.5 text-xs rounded-xl border bg-white focus:outline-none focus:border-[#f2a024]"
                    style={{ borderColor: T.cardBorder }}
                  />
                </div>
              </div>
            </div>

            <div className="overflow-x-auto bg-white">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}>
                    <th className="py-2.5 px-4 lbl">Customer</th>
                    <th className="py-2.5 px-3 lbl">Tier</th>
                    <th className="py-2.5 px-3 lbl">Product KPI</th>
                    <th className="py-2.5 px-3 lbl">Recommendation (NBO)</th>
                    <th className="py-2.5 px-3 lbl text-center">AI Score</th>
                    <th className="py-2.5 px-3 lbl">Key Driver</th>
                    <th className="py-2.5 px-3 lbl">Priority</th>
                    <th className="py-2.5 px-4 lbl text-right">Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {data.opportunity_queue.map((row) => (
                    <tr
                      key={row.cif}
                      className="hover:bg-[#faf7f1] transition"
                      style={{ borderBottom: `1px solid ${T.divider}` }}
                    >
                      <td className="py-3 px-4">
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
                            <div className="font-bold hover:underline" style={{ color: T.textHeading }}>
                              {row.full_name}
                            </div>
                            <div className="text-[10.5px] font-mono" style={{ color: T.textMuted }}>
                              CIF {row.cif} · {row.branch_id}
                            </div>
                          </div>
                        </button>
                      </td>
                      <td className="py-3 px-3">
                        <SegmentPill segment={row.segment} />
                      </td>
                      <td className="py-3 px-3">
                        <span
                          className="px-2 py-0.5 rounded-md font-bold text-[11px]"
                          style={{
                            backgroundColor: row.product_kpi === 'Thẻ' ? T.warningBg : row.product_kpi === 'Deposit' ? T.successBg : T.purpleBg,
                            color: row.product_kpi === 'Thẻ' ? T.warning : row.product_kpi === 'Deposit' ? T.successDark : T.purple,
                          }}
                        >
                          {row.product_kpi}
                        </span>
                      </td>
                      <td className="py-3 px-3 font-semibold" style={{ color: T.textHeading }}>
                        {row.recommendation}
                      </td>
                      <td className="py-3 px-3 text-center">
                        <span
                          className="inline-flex items-center justify-center px-2.5 py-0.5 rounded-full font-extrabold tabular-nums"
                          style={{
                            backgroundColor: row.score >= 85 ? T.successBg : T.warningBg,
                            color: row.score >= 85 ? T.successDark : T.warning,
                          }}
                        >
                          {row.score}%
                        </span>
                      </td>
                      <td className="py-3 px-3 max-w-[240px]" style={{ color: T.textSecondary }}>
                        {row.driver}
                      </td>
                      <td className="py-3 px-3">
                        <span
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-bold"
                          style={{
                            backgroundColor: row.priority === 'High' ? T.errorBg : row.priority === 'Medium' ? T.warningBg : T.divider,
                            color: row.priority === 'High' ? T.errorDark : row.priority === 'Medium' ? T.warning : T.textSecondary,
                          }}
                        >
                          <span
                            className="w-1.5 h-1.5 rounded-full"
                            style={{ backgroundColor: row.priority === 'High' ? T.error : row.priority === 'Medium' ? T.primary : T.textMuted }}
                          />
                          {row.priority}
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
                            onClick={() => onOpenCustomer(row.cif)}
                            className="p-1.5 rounded-lg border bg-white hover:bg-[#faf7f1] cursor-pointer"
                            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                            title="Mở Customer 360"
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
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
          {/* Main Left Workspace (8 cols) */}
          <div className="xl:col-span-8 space-y-4">
            {/* 6 Today KPIs */}
            <div className="bg-white rounded-2xl border p-4" style={{ borderColor: T.cardBorder }}>
              <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2.5">
                {data.today.kpis.map((k, idx) => (
                  <div
                    key={k.key}
                    className="p-3 rounded-xl border"
                    style={{
                      backgroundColor: idx === 0 ? T.sidebarBg : '#ffffff',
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
            <div className="rounded-2xl border p-4 space-y-3" style={{ backgroundColor: '#fffaf0', borderColor: '#f0b357' }}>
              <div className="flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="w-1 h-4.5 rounded-xs" style={{ backgroundColor: T.primary }} />
                    <h3 className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>
                      AI Suggested Focus
                    </h3>
                  </div>
                  <div className="text-xs font-semibold pl-3 mt-0.5" style={{ color: T.primaryDark }}>
                    4 gợi ý ưu tiên cho hôm nay
                  </div>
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
                    className="flex items-center gap-3 p-3 rounded-xl bg-white border text-left hover:border-[#f2a024] transition cursor-pointer"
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
                    Priority Work Queue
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
                  { key: 'followup', label: 'Follow-up 48h', count: data.today.counts.followup },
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
                        backgroundColor: active ? T.primary : '#ffffff',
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
                      <th className="py-2.5 px-3.5 lbl">Customer</th>
                      <th className="py-2.5 px-2.5 lbl">Reason in Today</th>
                      <th className="py-2.5 px-2.5 lbl">Type</th>
                      <th className="py-2.5 px-2.5 lbl">NBO / NBA</th>
                      <th className="py-2.5 px-2.5 lbl">Status</th>
                      <th className="py-2.5 px-3.5 lbl text-right">Actions</th>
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
                          className="cursor-pointer transition hover:bg-[#faf7f1]"
                          style={{
                            backgroundColor: isSelected ? '#fff7e8' : undefined,
                            borderBottom: `1px solid ${T.divider}`,
                            opacity: isDone ? 0.65 : 1,
                          }}
                        >
                          <td className="py-2.5 px-3.5">
                            <div className="font-bold" style={{ color: T.textHeading }}>{w.full_name}</div>
                            <div className="text-[10.5px] font-mono" style={{ color: T.textMuted }}>CIF {w.cif} · {w.segment}</div>
                          </td>
                          <td className="py-2.5 px-2.5 font-medium" style={{ color: T.textBody }}>{w.reason}</td>
                          <td className="py-2.5 px-2.5">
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
                          <td className="py-2.5 px-2.5 max-w-[200px] truncate" title={w.nba} style={{ color: T.textSecondary }}>
                            {w.nba}
                          </td>
                          <td className="py-2.5 px-2.5">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation()
                                handleToggleWorkStatus(w)
                              }}
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-bold cursor-pointer"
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
                                  selectTodayCustomer(w.cif, 'note')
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
                                  selectTodayCustomer(w.cif, 'ai')
                                }}
                                className="p-1.5 rounded-lg border bg-white hover:bg-[#fbeccd] cursor-pointer"
                                style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                                title="Hỏi RM Copilot"
                              >
                                <Sparkles className="w-3.5 h-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  onOpenCustomer(w.cif)
                                }}
                                className="p-1.5 rounded-lg border bg-white hover:bg-[#faf7f1] cursor-pointer"
                                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                                title="Xem Customer 360"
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

          {/* Sticky Right Panel: RM Copilot + Smart Note (4 cols) */}
          <div className="xl:col-span-4 space-y-2.5 sticky top-0">
            <div className="flex gap-1 p-1 rounded-xl border" style={{ backgroundColor: '#f5efe2', borderColor: T.cardBorder }}>
              {[
                { key: 'ai', label: 'RM Copilot', icon: Sparkles },
                { key: 'note', label: 'Smart Note', icon: FileEdit },
              ].map((t) => {
                const Icon = t.icon
                const active = rightTab === t.key
                return (
                  <button
                    key={t.key}
                    type="button"
                    onClick={() => setRightTab(t.key)}
                    className="flex-1 py-2 rounded-lg text-xs font-bold flex items-center justify-center gap-1.5 transition cursor-pointer"
                    style={{
                      backgroundColor: active ? '#ffffff' : 'transparent',
                      color: active ? T.textHeading : T.textSecondary,
                      boxShadow: active ? '0 1px 3px rgba(0,0,0,0.08)' : 'none',
                    }}
                  >
                    <Icon className="w-3.5 h-3.5" style={{ color: active ? T.primary : T.textMuted }} />
                    {t.label}
                  </button>
                )
              })}
            </div>

            {rightTab === 'ai' ? (
              <RmCopilotPanel
                key={activeTodayCust?.cif || 'none'}
                cif={activeTodayCust?.cif}
                username={username}
                status={status}
                compact
                onOpenLeadModal={onOpenLeadModal}
                onOpenPdfPage={onOpenPdfPage}
                heightClass="h-[calc(100vh-205px)]"
              />
            ) : (
              <div className="h-[calc(100vh-205px)]">
                <SmartNoteWorkspace
                  username={username}
                  customers={customers}
                  lockedCustomer={activeTodayCust}
                  compact
                  showToast={showToast}
                  onSaved={() => {
                    loadPortfolio()
                    onDataChanged?.()
                  }}
                />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
