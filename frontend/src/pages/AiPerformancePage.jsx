import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Bell,
  Calendar,
  CalendarClock,
  CheckCircle2,
  ChevronRight,
  DollarSign,
  Download,
  Filter,
  Heart,
  Info,
  Search,
  Sparkles,
  Target,
  ThumbsDown,
  TrendingUp,
  Users,
  X,
  Zap,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../lib/api'
import { fmtDate, friendlyError, branchLabel } from '../lib/format'
import VabSelect from '../components/VabSelect'
import { Drawer } from '../components/OverlayPrimitives'
import LeadDetailDrawer from '../components/LeadDetailDrawer'
import { DashboardSkeleton, ErrorState } from '../components/StatePrimitives'
import { avatarColor, fmtVnd, getInitials, LEAD_STATUS_LABELS, SectionCard, SvgDonut, T, seriesColor } from '../lib/theme'
import { useRefresh } from '../lib/refresh'

const KPI_ICONS = {
  recs: Zap,
  accept: Users,
  interest: Heart,
  conv: TrendingUp,
  rev: DollarSign,
  acc: Target,
}

const DRILL_PAGE_SIZE = 20

export default function AiPerformanceView({ username, canFilterBranch = true, onOpenCustomer, onDataChanged, showToast }) {
  const [dateRange, setDateRange] = useState('30d')
  const [branchId, setBranchId] = useState('ALL')
  const [productCode, setProductCode] = useState('ALL')
  const [segment, setSegment] = useState('ALL')
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  // Drill-down drawer state
  const [drillCtx, setDrillCtx] = useState(null) // { title, stage, productCode, rmName }
  const [drillData, setDrillData] = useState(null)
  const [drillSearch, setDrillSearch] = useState('')
  const [drillLoading, setDrillLoading] = useState(false)
  const [drillPage, setDrillPage] = useState(1)
  const [activeLeadId, setActiveLeadId] = useState(null)

  useRefresh(() => load())
  const load = async () => {
    setError(null)
    try {
      const res = await api.getAiPerformance({
        username,
        date_range: dateRange,
        branch_id: branchId,
        product_code: productCode,
        segment,
      })
      setData(res)
    } catch (err) {
      const msg = friendlyError(err)
      setError(msg)
      showToast?.(msg, 'error')
    }
  }

  useEffect(() => {
    load()
  }, [username, dateRange, branchId, productCode, segment])

  const openDrilldown = async ({ title, stage = 'ALL', prod = productCode, rm = 'ALL' }) => {
    const ctx = { title, stage, productCode: prod, rmName: rm }
    setDrillCtx(ctx)
    setDrillData(null)
    setDrillSearch('')
    setDrillPage(1)
    setDrillLoading(true)
    try {
      const res = await api.getAiPerformanceProposals({
        date_range: dateRange,
        branch_id: branchId,
        product_code: prod,
        segment,
        stage,
        rm_name: rm,
      })
      setDrillData(res)
    } catch (err) {
      showToast?.(err.message || 'Không tải được chi tiết đề xuất', 'error')
    } finally {
      setDrillLoading(false)
    }
  }

  useEffect(() => {
    if (!drillCtx) return
    const timer = setTimeout(async () => {
      try {
        const res = await api.getAiPerformanceProposals({
          date_range: dateRange,
          branch_id: branchId,
          product_code: drillCtx.productCode,
          segment,
          stage: drillCtx.stage,
          rm_name: drillCtx.rmName,
          search: drillSearch,
        })
        setDrillData(res)
      } catch {
        // ignore transient errors
      }
    }, 180)
    return () => clearTimeout(timer)
  }, [drillSearch])

  if (!data) {
    if (error) {
      return <ErrorState title="Không tải được báo cáo Hiệu quả AI" message={error} onRetry={load} />
    }
    return <DashboardSkeleton />
  }

  const drillItems = drillData?.items || []
  const drillPages = Math.max(1, Math.ceil(drillItems.length / DRILL_PAGE_SIZE))
  const drillPageSafe = Math.min(drillPage, drillPages)
  const drillRows = drillItems.slice((drillPageSafe - 1) * DRILL_PAGE_SIZE, drillPageSafe * DRILL_PAGE_SIZE)

  const funnel = data.funnel || []
  const maxFunnelVal = Math.max(funnel[0]?.value || 1, 1)

  const toneMap = {
    success: { bg: T.successBg, fg: T.successDark, icon: TrendingUp },
    info: { bg: T.blueBg, fg: T.blue, icon: Info },
    warning: { bg: T.warningBg, fg: T.warning, icon: Sparkles },
    error: { bg: T.errorBg, fg: T.errorDark, icon: AlertTriangle },
  }

  return (
    <div className="space-y-6 fade-up">
      {/* Header Filters */}
      <div className="flex items-center justify-end gap-2 flex-wrap">
        {data.period_label && (
          <span className="text-xs font-semibold tabular-nums mr-1" style={{ color: T.textMuted }}>
            {data.period_label}
          </span>
        )}
        <VabSelect
          value={dateRange}
          onChange={setDateRange}
          icon={Calendar}
          size="pill"
          align="right"
          menuMinWidth={185}
          options={[
            { value: '7d', label: '7 ngày gần nhất' },
            { value: '30d', label: '30 ngày gần nhất' },
            { value: '90d', label: '90 ngày gần nhất' },
            { value: 'all', label: 'Toàn kỳ (6 tháng)' },
          ]}
        />
        <VabSelect
          value={productCode}
          onChange={setProductCode}
          align="right"
          menuMinWidth={210}
          options={[
            { value: 'ALL', label: 'Tất cả sản phẩm' },
            ...(data.filter_options?.products || []).map((p) => ({
              value: p.code,
              label: p.name,
            })),
          ]}
        />
        <VabSelect
          value={segment}
          onChange={setSegment}
          align="right"
          menuMinWidth={155}
          options={[
            { value: 'ALL', label: 'Tất cả phân khúc' },
            ...[...(data.filter_options?.segments || [])]
              .sort((a, b) => {
                const order = { Priority: 0, Affluent: 1, SME: 2, Mass: 3 }
                return (order[a] ?? 99) - (order[b] ?? 99) || String(a).localeCompare(String(b))
              })
              .map((s) => ({
                value: s,
                label: s,
              })),
          ]}
        />
        {canFilterBranch && (
          <VabSelect
            value={branchId}
            onChange={setBranchId}
            icon={Filter}
            align="right"
            menuMinWidth={210}
            options={[
              { value: 'ALL', label: 'Tất cả chi nhánh' },
              ...(data.branches || []).map((b) => ({
                value: b.id,
                label: branchLabel(b),
              })),
            ]}
          />
        )}
        <a
          href={api.exportAiPerformanceUrl({ date_range: dateRange, branch_id: branchId })}
          download
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold border transition hover:opacity-90"
          style={{ backgroundColor: T.primaryLight, borderColor: T.cardBorder, color: T.primaryDark }}
        >
          <Download className="w-3.5 h-3.5" />
          Xuất báo cáo
        </a>
      </div>

      {/* Row 1: 6 AI KPI Cards on 1 single row */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
        {(data.kpis || []).slice(0, 6).map((k) => {
          const Icon = KPI_ICONS[k.key] || Zap
          const up = !String(k.delta || '').startsWith('-')
          return (
            <div
              key={k.key}
              className="px-3.5 py-3 rounded-xl border bg-white flex flex-col justify-between min-w-0"
              style={{ borderColor: T.cardBorder }}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold leading-snug" style={{ color: T.textMuted }}>
                  {k.label}
                </span>
                <span
                  className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0"
                  style={{
                    color: T.textSecondary,
                  }}
                >
                  <Icon className="w-3.5 h-3.5" />
                </span>
              </div>
              <div className="mt-2.5 flex items-baseline gap-1.5 flex-wrap">
                <span className="text-[26px] font-extrabold tabular-nums leading-none" style={{ color: T.textHeading }}>
                  {k.value}
                </span>
                {k.unit && (
                  <span className="text-xs font-bold" style={{ color: T.textSecondary }}>
                    {k.unit}
                  </span>
                )}
              </div>
              {k.base && (
                <div className="text-xs mt-1.5 truncate" style={{ color: T.textLight }}>
                  {k.base}
                </div>
              )}
              <div className="mt-2.5 flex items-center gap-1.5 flex-wrap">
                {k.delta && (
                  <span
                    className="px-2 py-0.5 rounded-md text-xs font-bold"
                    style={{
                      color: up ? T.successDark : T.errorDark,
                    }}
                  >
                    {up ? '↗' : '↘'} {k.delta}
                  </span>
                )}
                <span className="text-xs truncate" style={{ color: T.textMuted }}>
                  {k.compare}
                </span>
              </div>
            </div>
          )
        })}
      </div>

      {/* Row 2: Conversion Funnel (6 cols) + Conversion Rate Trend (6 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left-Aligned Horizontal Progress Funnel (6 cols) */}
        <SectionCard
          className="lg:col-span-6"
          title="Phễu chuyển đổi đề xuất"
          action={
            <span
              className="text-xs font-bold px-2.5 py-0.5 rounded-full tabular-nums"
              style={{ backgroundColor: T.successBg, color: T.successDark }}
            >
              Chốt {funnel[funnel.length - 1]?.percent || 0}%
            </span>
          }
          bodyClassName="px-5 pb-5 pt-2"
        >
          <div className="space-y-3">
            {funnel.map((st, idx) => {
              const widthPct = Math.max(8, Math.round((st.value / maxFunnelVal) * 100))
              const isLast = idx === funnel.length - 1
              return (
                <button
                  key={st.stage}
                  type="button"
                  onClick={() => openDrilldown({ title: `Phễu · ${st.stage}`, stage: st.stage_key || 'ALL' })}
                  className="w-full text-left space-y-1.5 rounded-lg p-1 -mx-1 hover:bg-[#f5f8fd] transition cursor-pointer"
                  title="Bấm để xem danh sách đề xuất ở bước này"
                >
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: seriesColor(0) }} />
                      <span className="font-semibold truncate" style={{ color: T.textHeading }}>
                        {idx + 1}. {st.stage}
                      </span>
                    </div>
                    <div className="flex items-center gap-2.5 tabular-nums shrink-0">
                      <span className="font-bold" style={{ color: T.textHeading }}>
                        {st.value.toLocaleString('vi-VN')}
                      </span>
                      <span
                        className="font-extrabold w-12 text-right"
                        style={{ color: isLast || st.percent >= 50 ? T.successDark : T.textSecondary }}
                      >
                        {st.percent}%
                      </span>
                      <ChevronRight className="w-3.5 h-3.5" style={{ color: T.textLight }} />
                    </div>
                  </div>
                  <div
                    className="h-3.5 rounded-full overflow-hidden"
                    style={{ backgroundColor: T.deepWarmBg }}
                  >
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${widthPct}%`, backgroundColor: seriesColor(0) }}
                    />
                  </div>
                </button>
              )
            })}
          </div>
          <div className="mt-3.5 pt-2.5 flex items-center justify-between text-xs" style={{ borderTop: `1px solid ${T.divider}`, color: T.textMuted }}>
            <span>
              Tỷ lệ chuyển đổi tổng thể:{' '}
              <strong style={{ color: T.successDark }}>{funnel[funnel.length - 1]?.percent || 0}%</strong>
            </span>
            <span className="text-xs">Lịch sử chào bán</span>
          </div>
        </SectionCard>

        {/* Conversion Rate Trend (6 cols) */}
        <SectionCard
          className="lg:col-span-6"
          title="Xu hướng tỷ lệ chuyển đổi"
          bodyClassName="px-5 pb-5 pt-2"
        >
          <div className="h-[268px]">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.conversion_trend}>
                <defs>
                  <linearGradient id="convGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={T.primary} stopOpacity={0.32} />
                    <stop offset="100%" stopColor={T.primary} stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke={T.divider} vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11.5, fill: T.textMuted }} axisLine={{ stroke: T.cardBorder }} tickLine={false} />
                <YAxis unit="%" tick={{ fontSize: 11.5, fill: T.textMuted }} axisLine={false} tickLine={false} />
                <Tooltip
                  formatter={(v) => [`${v}%`, 'Tỷ lệ chuyển đổi']}
                  contentStyle={{ borderRadius: 12, border: `1px solid ${T.cardBorder}`, fontSize: 12 }}
                />
                <Area
                  type="monotone"
                  dataKey="value"
                  stroke={T.primary}
                  strokeWidth={2.5}
                  fill="url(#convGrad)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      {/* Row 3: Revenue by Product (7 cols) + Key Insights (5 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Revenue by Product (AI) (7 cols — horizontal donut + roomy legend) */}
        <SectionCard
          className="lg:col-span-7"
          title="Doanh thu AI theo sản phẩm"
          bodyClassName="px-5 pb-5 pt-2"
        >
          <div className="flex flex-wrap justify-center items-center gap-6 py-2">
            <SvgDonut
              data={(data.revenue_by_product || []).map((r, i) => ({
                name: r.name,
                value: r.revenue,
                color: seriesColor(i),
              }))}
              centerLabel="DOANH THU AI"
              centerValue={data.total_revenue_bn}
              centerUnit="Tỷ VND"
              size={168}
              strokeWidth={24}
            />
            <div className="flex-1 basis-[230px] min-w-0 space-y-2 text-xs">
              {(data.revenue_by_product || []).map((r, i) => (
                <div key={r.code} className="flex items-center justify-between gap-3 py-1.5 border-b last:border-b-0" style={{ borderColor: T.divider }}>
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: seriesColor(i) }} />
                    <span className="truncate font-semibold" style={{ color: T.textBody }} title={r.name}>
                      {r.name}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 shrink-0 tabular-nums">
                    <span className="font-bold" style={{ color: T.textHeading }}>{fmtVnd(r.revenue)}</span>
                    <span className="font-extrabold w-11 text-right" style={{ color: T.textBody }}>{r.percent}%</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </SectionCard>

        {/* Key Insights (5 cols) */}
        <SectionCard
          className="lg:col-span-5"
          title="Nhận định nổi bật"
          bodyClassName="px-5 pb-5 pt-2 space-y-3"
        >
          {(data.key_insights || []).map((ins, i) => {
            const st = toneMap[ins.tone] || toneMap.info
            const Icon = st.icon
            return (
              <div key={i} className="flex items-start gap-3 pb-3 border-b last:border-b-0 last:pb-0" style={{ borderColor: T.divider }}>
                <span
                  className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 mt-0.5"
                  style={{ backgroundColor: st.bg, color: st.fg }}
                >
                  <Icon className="w-4 h-4" />
                </span>
                <div className="min-w-0">
                  <div className="text-[12.5px] font-bold leading-snug" style={{ color: T.textHeading }}>
                    {ins.title}
                  </div>
                  <p className="text-xs mt-0.5 leading-relaxed" style={{ color: T.textMuted }}>
                    {ins.desc}
                  </p>
                </div>
              </div>
            )
          })}
        </SectionCard>
      </div>

      {/* Row 4: Top Performing Recommendations (6 cols) + Top RM Performance (6 cols) — zero clipped columns */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Top Performing Recommendations (6 cols) */}
        <SectionCard
          className="lg:col-span-6"
          title="Sản phẩm đề xuất hiệu quả"
          bodyClassName="px-5 pb-5 pt-2"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}>
                  <th className="py-2.5 px-2.5 lbl">Sản phẩm</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Đề xuất</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Tỷ lệ</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Chốt</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Doanh thu</th>
                </tr>
              </thead>
              <tbody>
                {(data.top_recommendations || []).map((p) => (
                  <tr
                    key={p.code}
                    onClick={() => openDrilldown({ title: `Sản phẩm · ${p.name}`, prod: p.code })}
                    className="hover:bg-[#f5f8fd] transition cursor-pointer"
                    style={{ borderBottom: `1px solid ${T.divider}` }}
                  >
                    <td className="py-3 px-2.5">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span
                          className="w-7 h-7 rounded-lg flex items-center justify-center text-sm shrink-0"
                          style={{ backgroundColor: T.deepWarmBg }}
                        >
                          {p.icon}
                        </span>
                        <span className="font-bold truncate max-w-[200px]" style={{ color: T.textHeading }} title={p.name}>
                          {p.name}
                        </span>
                      </div>
                    </td>
                    <td className="py-3 px-2.5 text-right font-bold tabular-nums" style={{ color: T.textHeading }}>
                      {p.recs}
                    </td>
                    <td className="py-3 px-2.5 text-right font-extrabold tabular-nums" style={{ color: T.successDark }}>
                      {p.conv_rate}%
                    </td>
                    <td className="py-3 px-2.5 text-right font-bold tabular-nums" style={{ color: T.textBody }}>
                      {p.converted}
                    </td>
                    <td className="py-3 px-2.5 text-right font-extrabold tabular-nums whitespace-nowrap" style={{ color: T.primaryDark }}>
                      {fmtVnd(p.revenue)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        {/* Top RM Performance (6 cols) */}
        <SectionCard
          className="lg:col-span-6"
          title="Hiệu quả RM tiêu biểu"
          bodyClassName="px-5 pb-5 pt-2"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}>
                  <th className="py-2.5 px-2.5 lbl">#</th>
                  <th className="py-2.5 px-2.5 lbl">Chuyên viên RM</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Đề xuất</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Tỷ lệ</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Chốt</th>
                </tr>
              </thead>
              <tbody>
                {(data.top_rms || []).map((rm) => (
                  <tr
                    key={rm.rm_name}
                    onClick={() => openDrilldown({ title: `RM · ${rm.rm_name}`, rm: rm.rm_name })}
                    className="hover:bg-[#f5f8fd] transition cursor-pointer"
                    style={{ borderBottom: `1px solid ${T.divider}` }}
                  >
                    <td className="py-3 px-2.5 font-bold" style={{ color: T.textMuted }}>
                      {String(rm.no).padStart(2, '0')}
                    </td>
                    <td className="py-3 px-2.5">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span
                          className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold text-white shrink-0"
                          style={{ backgroundColor: avatarColor(rm.rm_name) }}
                        >
                          {getInitials(rm.rm_name)}
                        </span>
                        <span className="font-bold truncate" style={{ color: T.textHeading }}>
                          {rm.rm_name}
                        </span>
                      </div>
                    </td>
                    <td className="py-3 px-2.5 text-right font-semibold tabular-nums" style={{ color: T.textBody }}>
                      {rm.recs}
                    </td>
                    <td className="py-3 px-2.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-2">
                        <div className="w-10 h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: T.divider }}>
                          <div
                            className="h-full rounded-full"
                            style={{ width: `${Math.min(100, rm.conv_rate * 2)}%`, backgroundColor: T.success }}
                          />
                        </div>
                        <span className="font-extrabold tabular-nums" style={{ color: T.successDark }}>
                          {rm.conv_rate}%
                        </span>
                      </div>
                    </td>
                    <td className="py-3 px-2.5 text-right font-extrabold tabular-nums" style={{ color: T.textHeading }}>
                      {rm.converted}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      </div>

      {/* Row 5: Feedback Loop (Rejected Reasons + Alert Handling & Recent RM Feedback) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <SectionCard
          className="lg:col-span-6"
          title="Phân bổ lý do RM từ chối khuyến nghị"
          action={
            <span className="text-xs font-bold px-2.5 py-0.5 rounded-full" style={{ backgroundColor: T.errorBg, color: T.errorDark }}>
              {data.rejected_count || 0} từ chối · {data.followup_count || 0} hẹn gọi
            </span>
          }
          bodyClassName="px-5 pb-5 pt-2 space-y-3"
        >
          {(data.rejected_reasons || []).length === 0 ? (
            <div className="py-8 text-center text-xs" style={{ color: T.textMuted }}>
              Chưa có phản hồi từ chối nào trong phạm vi này.
            </div>
          ) : (
            (data.rejected_reasons || []).map((item) => (
              <div key={item.reason} className="space-y-1.5">
                <div className="flex items-center justify-between text-xs gap-2">
                  <span className="font-semibold truncate" style={{ color: T.textHeading }}>
                    {item.reason}
                  </span>
                  <span className="font-bold tabular-nums shrink-0" style={{ color: T.textSecondary }}>
                    {item.count} ca ({item.percent}%)
                  </span>
                </div>
                <div className="h-2 rounded-full overflow-hidden" style={{ backgroundColor: T.divider }}>
                  <div
                    className="h-full rounded-full transition-all duration-300"
                    style={{ width: `${Math.max(8, item.percent)}%`, backgroundColor: T.error }}
                  />
                </div>
              </div>
            ))
          )}
        </SectionCard>

        <SectionCard
          className="lg:col-span-6"
          title="Xử lý Cảnh báo Real-time & Phản hồi RM gần đây"
          action={
            <span className="inline-flex items-center gap-1 text-xs font-bold px-2.5 py-0.5 rounded-full" style={{ backgroundColor: T.successBg, color: T.successDark }}>
              <Bell className="w-3 h-3" />
              Đã xử lý {data.alert_stats?.handled ?? 0}/{data.alert_stats?.total ?? 0} ({data.alert_stats?.handling_rate ?? 100}%)
            </span>
          }
          bodyClassName="px-5 pb-5 pt-2 space-y-2.5"
        >
          {(data.recent_feedback || []).length === 0 ? (
            <div className="py-8 text-center text-xs" style={{ color: T.textMuted }}>
              Chưa có phản hồi gần đây.
            </div>
          ) : (
            (data.recent_feedback || []).slice(0, 5).map((fb) => {
              const isRej = fb.action_type === 'REJECTED'
              return (
                <div
                  key={fb.feedback_id}
                  className="flex items-start justify-between gap-3 py-2 border-b last:border-b-0 text-xs"
                  style={{ borderColor: T.divider }}
                >
                  <div className="min-w-0 space-y-0.5">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-bold" style={{ color: T.textHeading }}>
                        {fb.full_name}
                      </span>
                      <span
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-bold"
                        style={{
                          backgroundColor: isRej ? T.errorBg : T.blueBg,
                          color: isRej ? T.errorDark : T.blue,
                        }}
                      >
                        {isRej ? <ThumbsDown className="w-2.5 h-2.5" /> : <CalendarClock className="w-2.5 h-2.5" />}
                        {isRej ? 'Từ chối' : `Hẹn ${fb.followup_date || 'follow-up'}`}
                      </span>
                    </div>
                    <div className="text-xs truncate" style={{ color: T.textSecondary }}>
                      {isRej ? fb.reject_reason : fb.product_name}
                      {fb.note ? ` · ${fb.note}` : ''}
                    </div>
                  </div>
                  <div className="text-xs font-mono shrink-0 text-right" style={{ color: T.textLight }}>
                    {fb.rm_name}
                  </div>
                </div>
              )
            })
          )}
        </SectionCard>
      </div>

      {/* Drill-down Drawer: exact list of proposals/leads behind any funnel stage, product, or RM */}
      <Drawer
        open={Boolean(drillCtx)}
        onClose={() => setDrillCtx(null)}
        ariaLabel={drillCtx?.title || 'Chi tiết đề xuất AI'}
        widthClass="w-full sm:w-[680px] lg:w-[780px]"
      >
        {drillCtx && (
          <>
            <div
              className="px-4 py-3 flex items-center justify-between gap-2 shrink-0"
              style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
            >
              <div className="min-w-0">
                <div className="text-sm font-extrabold truncate" style={{ color: T.textHeading }}>
                  {drillCtx.title}
                </div>
                <div className="text-xs tabular-nums" style={{ color: T.textMuted }}>
                  {drillData?.period_label || data.period_label} · {drillData?.total ?? 0} bản ghi · Doanh thu{' '}
                  <strong style={{ color: T.successDark }}>{fmtVnd(drillData?.total_revenue_vnd || 0)}</strong>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setDrillCtx(null)}
                aria-label="Đóng"
                className="w-8 h-8 rounded-lg border bg-white flex items-center justify-center cursor-pointer"
                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="px-4 py-3 border-b" style={{ borderColor: T.divider }}>
              <div className="relative">
                <Search className="w-3.5 h-3.5 absolute left-3 top-2.5" style={{ color: T.textLight }} />
                <input
                  value={drillSearch}
                  onChange={(e) => {
                    setDrillSearch(e.target.value)
                    setDrillPage(1)
                  }}
                  placeholder="Tìm khách hàng, RM hoặc mã Lead"
                  className="w-full pl-9 pr-3 py-1.5 text-xs rounded-lg border bg-white focus:outline-none"
                  style={{ borderColor: T.cardBorder }}
                />
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-4">
              {drillLoading && !drillData ? (
                <div className="py-10 text-center text-xs" style={{ color: T.textMuted }}>
                  Đang tải danh sách chi tiết...
                </div>
              ) : (drillData?.items || []).length === 0 ? (
                <div className="py-10 text-center text-xs" style={{ color: T.textMuted }}>
                  Không có bản ghi phù hợp.
                </div>
              ) : (
                <>
                <div className="overflow-x-auto">
                <table className="w-full text-[13px] text-left border-collapse">
                  <thead>
                    <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                      <th className="py-2 px-2 lbl">Mã / Ngày</th>
                      <th className="py-2 px-2 lbl">Khách hàng</th>
                      <th className="py-2 px-2 lbl">Sản phẩm</th>
                      <th className="py-2 px-2 lbl">Bước</th>
                      <th className="py-2 px-2 lbl text-right">Doanh thu</th>
                      <th className="py-2 px-2 text-right" />
                    </tr>
                  </thead>
                  <tbody>
                    {drillRows.map((it) => (
                      <tr key={it.proposal_id} className="hover:bg-[#f5f8fd]" style={{ borderBottom: `1px solid ${T.divider}` }}>
                        <td className="py-2 px-2 whitespace-nowrap">
                          <div className="font-bold tabular-nums" style={{ color: T.primaryDark }}>{it.lead_id || it.proposal_id}</div>
                          <div className="text-xs tabular-nums" style={{ color: T.textMuted }}>{fmtDate(it.date)}</div>
                        </td>
                        <td className="py-2 px-2 max-w-[190px]">
                          <button
                            type="button"
                            onClick={() => {
                              setDrillCtx(null)
                              onOpenCustomer?.(it.cif)
                            }}
                            title="Xem hồ sơ khách hàng"
                            className="font-semibold hover:underline cursor-pointer text-left"
                            style={{ color: T.textHeading }}
                          >
                            {it.full_name}
                          </button>
                          <div className="text-xs tabular-nums truncate" style={{ color: T.textMuted }}>
                            CIF {it.cif} · {it.rm_name}
                          </div>
                        </td>
                        <td className="py-2 px-2 min-w-[130px]" title={it.product_name} style={{ color: T.textBody }}>
                          {it.product_name}
                        </td>
                        <td className="py-2 px-2 whitespace-nowrap">
                          <span
                            className="px-2 py-0.5 rounded-full text-xs font-bold"
                            style={{
                              backgroundColor: it.stage === 'CONVERTED' ? T.successBg : it.status === 'REVERSED' ? T.errorBg : T.grayBg,
                              color: it.stage === 'CONVERTED' ? T.successDark : it.status === 'REVERSED' ? T.errorDark : T.grayText,
                            }}
                          >
                            {LEAD_STATUS_LABELS[it.status === 'REVERSED' ? 'REVERSED' : it.stage] || it.stage}
                          </span>
                        </td>
                        <td className="py-2 px-2 text-right font-bold tabular-nums whitespace-nowrap" style={{ color: it.revenue_vnd > 0 ? T.successDark : T.textMuted }}>
                          {it.revenue_vnd > 0 ? fmtVnd(it.revenue_vnd) : '—'}
                        </td>
                        <td className="py-2 px-2 text-right whitespace-nowrap">
                          <div className="inline-flex items-center gap-1">
                            {it.lead_id && (
                              <button
                                type="button"
                                onClick={() => setActiveLeadId(it.lead_id)}
                                className="px-2 py-1 rounded border bg-white text-xs font-bold cursor-pointer"
                                style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                              >
                                Lead
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                </div>
                {drillPages > 1 && (
                  <div className="flex items-center justify-between gap-2 pt-3 text-xs tabular-nums" style={{ color: T.textMuted }}>
                    <span>
                      {(drillPageSafe - 1) * DRILL_PAGE_SIZE + 1}–{Math.min(drillPageSafe * DRILL_PAGE_SIZE, drillItems.length)} trên{' '}
                      {drillItems.length}
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={drillPageSafe === 1}
                        onClick={() => setDrillPage(drillPageSafe - 1)}
                        className="px-3 py-1.5 rounded-lg border bg-white font-semibold cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                        style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                      >
                        Trước
                      </button>
                      <span>
                        {drillPageSafe}/{drillPages}
                      </span>
                      <button
                        type="button"
                        disabled={drillPageSafe === drillPages}
                        onClick={() => setDrillPage(drillPageSafe + 1)}
                        className="px-3 py-1.5 rounded-lg border bg-white font-semibold cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                        style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                      >
                        Sau
                      </button>
                    </div>
                  </div>
                )}
                </>
              )}
            </div>
          </>
        )}
      </Drawer>

      <LeadDetailDrawer
        leadId={activeLeadId}
        username={username}
        onClose={() => setActiveLeadId(null)}
        onUpdated={() => {
          load()
          if (drillCtx) openDrilldown({ title: drillCtx.title, stage: drillCtx.stage, prod: drillCtx.productCode, rm: drillCtx.rmName })
          onDataChanged?.()
        }}
        onOpenCustomer={onOpenCustomer}
        showToast={showToast}
      />
    </div>
  )
}
