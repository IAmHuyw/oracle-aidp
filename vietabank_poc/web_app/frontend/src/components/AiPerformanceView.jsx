import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Calendar,
  DollarSign,
  Filter,
  Heart,
  Info,
  Sparkles,
  Target,
  TrendingUp,
  Users,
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
import { api } from '../api'
import { avatarColor, fmtVnd, getInitials, SectionCard, SvgDonut, T } from '../theme'

const KPI_ICONS = {
  recs: Zap,
  accept: Users,
  interest: Heart,
  conv: TrendingUp,
  rev: DollarSign,
  acc: Target,
}

export default function AiPerformanceView({ username, showToast }) {
  const [dateRange, setDateRange] = useState('7d')
  const [branchId, setBranchId] = useState('ALL')
  const [data, setData] = useState(null)

  const load = async () => {
    try {
      const res = await api.getAiPerformance({
        username,
        date_range: dateRange,
        branch_id: branchId,
      })
      setData(res)
    } catch (err) {
      showToast?.(err.message, 'error')
    }
  }

  useEffect(() => {
    load()
  }, [username, dateRange, branchId])

  if (!data) {
    return (
      <div className="py-16 text-center text-xs" style={{ color: T.textMuted }}>
        Đang tải AI Performance Dashboard...
      </div>
    )
  }

  const funnel = data.funnel || []
  const maxFunnelVal = Math.max(funnel[0]?.value || 1, 1)

  const toneMap = {
    success: { bg: T.successBg, fg: T.successDark, icon: TrendingUp },
    info: { bg: T.blueBg, fg: T.blue, icon: Info },
    warning: { bg: T.warningBg, fg: T.warning, icon: Sparkles },
    error: { bg: T.errorBg, fg: T.errorDark, icon: AlertTriangle },
  }

  return (
    <div className="space-y-4 fade-up">
      {/* Header Filters */}
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div className="text-xs" style={{ color: T.textMuted }}>
          Theo dõi hiệu quả khuyến nghị NBO/NBA của AI, tỷ lệ RM sử dụng và doanh thu quy đổi thực tế
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-white border text-xs font-semibold" style={{ borderColor: T.cardBorder }}>
            <Calendar className="w-3.5 h-3.5" style={{ color: T.primary }} />
            <select
              value={dateRange}
              onChange={(e) => setDateRange(e.target.value)}
              className="bg-transparent font-bold focus:outline-none cursor-pointer"
              style={{ color: T.textHeading }}
            >
              <option value="7d">01/06/2026 · 07/06/2026 (7 ngày)</option>
              <option value="30d">Tháng 06/2026 (30 ngày)</option>
              <option value="90d">Quý II / 2026 (90 ngày)</option>
            </select>
          </div>
          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border text-xs font-semibold" style={{ borderColor: T.cardBorder }}>
            <Filter className="w-3.5 h-3.5" style={{ color: T.textMuted }} />
            <select
              value={branchId}
              onChange={(e) => setBranchId(e.target.value)}
              className="bg-transparent font-semibold focus:outline-none cursor-pointer"
              style={{ color: T.textHeading }}
            >
              <option value="ALL">Tất cả chi nhánh</option>
              {(data.branches || []).map((b) => (
                <option key={b.id} value={b.id}>
                  {b.id} · {b.name}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Row 1: 6 AI KPI Cards */}
      <div className="bg-white rounded-2xl border p-4" style={{ borderColor: T.cardBorder }}>
        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
          {(data.kpis || []).slice(0, 6).map((k) => {
            const Icon = KPI_ICONS[k.key] || Zap
            const up = !String(k.delta || '').startsWith('-')
            return (
              <div
                key={k.key}
                className="p-3.5 rounded-xl border bg-white flex flex-col justify-between"
                style={{ borderColor: T.cardBorder, borderTopWidth: 3, borderTopColor: k.color }}
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="text-[10.5px] font-bold uppercase tracking-wide leading-snug line-clamp-2" style={{ color: T.textMuted }}>
                    {k.label}
                  </span>
                  <span
                    className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0"
                    style={{ backgroundColor: k.bg, color: k.color }}
                  >
                    <Icon className="w-3.5 h-3.5" />
                  </span>
                </div>
                <div className="mt-2 flex items-baseline gap-1 flex-wrap">
                  <span className="text-[24px] font-extrabold tabular-nums leading-none" style={{ color: T.textHeading }}>
                    {k.value}
                  </span>
                  {k.unit && (
                    <span className="text-xs font-bold" style={{ color: T.textSecondary }}>
                      {k.unit}
                    </span>
                  )}
                </div>
                {k.base && (
                  <div className="text-[10.5px] mt-1 truncate" style={{ color: T.textLight }}>
                    {k.base}
                  </div>
                )}
                <div className="mt-2 flex items-center gap-1.5 flex-wrap">
                  <span
                    className="px-1.5 py-0.5 rounded-md text-[10px] font-bold"
                    style={{
                      backgroundColor: up ? T.successBg : T.errorBg,
                      color: up ? T.successDark : T.errorDark,
                    }}
                  >
                    {up ? '↗' : '↘'} {k.delta}
                  </span>
                  <span className="text-[10px] truncate" style={{ color: T.textMuted }}>
                    {k.compare}
                  </span>
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* Row 2: Recommendation Funnel + Conversion Rate Trend + Key Insights */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Recommendation Funnel (5 cols) */}
        <SectionCard
          className="lg:col-span-5"
          title="Recommendation Funnel"
          subtitle="Phễu chuyển đổi 6 tầng từ AI sinh gợi ý đến chốt đơn"
          bodyClassName="px-4 pb-4 pt-1"
        >
          <div className="space-y-2.5">
            {funnel.map((st, idx) => {
              const widthPct = Math.max(16, Math.round((st.value / maxFunnelVal) * 100))
              return (
                <div key={st.stage} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: st.color }} />
                      <span className="font-semibold truncate" style={{ color: T.textHeading }}>
                        {idx + 1}. {st.stage}
                      </span>
                    </div>
                    <div className="flex items-center gap-3 tabular-nums shrink-0">
                      <span className="font-bold" style={{ color: T.textHeading }}>
                        {st.value.toLocaleString('vi-VN')}
                      </span>
                      <span
                        className="font-extrabold w-12 text-right"
                        style={{ color: st.percent >= 50 ? T.successDark : T.textSecondary }}
                      >
                        {st.percent}%
                      </span>
                    </div>
                  </div>
                  <div className="h-4.5 rounded-md overflow-hidden flex items-center justify-center" style={{ backgroundColor: T.divider }}>
                    <div
                      className="h-full rounded-md transition-all"
                      style={{ width: `${widthPct}%`, backgroundColor: st.color, opacity: 0.92 }}
                    />
                  </div>
                </div>
              )
            })}
          </div>
          <div className="mt-3 pt-2.5 flex items-center justify-between text-xs" style={{ borderTop: `1px solid ${T.divider}`, color: T.textMuted }}>
            <span>
              Tỷ lệ chuyển đổi tổng thể:{' '}
              <strong style={{ color: T.successDark }}>{funnel[funnel.length - 1]?.percent || 0}%</strong>
            </span>
            <span className="text-[11px]">MLflow + Offer History</span>
          </div>
        </SectionCard>

        {/* Conversion Rate Trend (4 cols) */}
        <SectionCard
          className="lg:col-span-4"
          title="Conversion Rate Trend"
          subtitle="Biến động tỷ lệ chuyển đổi (%)"
          bodyClassName="px-4 pb-4 pt-1"
        >
          <div className="h-[248px]">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.conversion_trend}>
                <defs>
                  <linearGradient id="convGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={T.primary} stopOpacity={0.32} />
                    <stop offset="100%" stopColor={T.primary} stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#efe8dc" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: T.textMuted }} axisLine={{ stroke: T.cardBorder }} tickLine={false} />
                <YAxis unit="%" tick={{ fontSize: 11, fill: T.textMuted }} axisLine={false} tickLine={false} />
                <Tooltip
                  formatter={(v) => [`${v}%`, 'Conversion Rate']}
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

        {/* Key Insights (3 cols) */}
        <SectionCard
          className="lg:col-span-3"
          title="Key Insights"
          subtitle="Nhận định tự động"
          bodyClassName="px-4 pb-4 pt-1 space-y-3"
        >
          {(data.key_insights || []).map((ins, i) => {
            const st = toneMap[ins.tone] || toneMap.info
            const Icon = st.icon
            return (
              <div key={i} className="flex items-start gap-2.5 pb-2.5 border-b last:border-b-0 last:pb-0" style={{ borderColor: T.divider }}>
                <span
                  className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0 mt-0.5"
                  style={{ backgroundColor: st.bg, color: st.fg }}
                >
                  <Icon className="w-3.5 h-3.5" />
                </span>
                <div className="min-w-0">
                  <div className="text-xs font-bold leading-snug" style={{ color: T.textHeading }}>
                    {ins.title}
                  </div>
                  <p className="text-[11px] mt-0.5 leading-relaxed" style={{ color: T.textMuted }}>
                    {ins.desc}
                  </p>
                </div>
              </div>
            )
          })}
        </SectionCard>
      </div>

      {/* Row 3: Top Performing Recommendations + Top RM Performance + Revenue by Product */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Top Performing Recommendations (5 cols) */}
        <SectionCard
          className="lg:col-span-5"
          title="Top Performing Recommendations"
          subtitle="Hiệu quả chuyển đổi & doanh thu theo sản phẩm AI đề xuất"
          bodyClassName="px-4 pb-4 pt-1"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}>
                  <th className="py-2 px-2 lbl">Recommendation</th>
                  <th className="py-2 px-2 lbl text-right">Recs</th>
                  <th className="py-2 px-2 lbl text-right">Conv %</th>
                  <th className="py-2 px-2 lbl text-right">Conv.</th>
                  <th className="py-2 px-2 lbl text-right">Revenue</th>
                </tr>
              </thead>
              <tbody>
                {(data.top_recommendations || []).map((p) => (
                  <tr key={p.code} style={{ borderBottom: `1px solid ${T.divider}` }}>
                    <td className="py-2.5 px-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <span
                          className="w-7 h-7 rounded-lg flex items-center justify-center text-sm shrink-0"
                          style={{ backgroundColor: p.bg }}
                        >
                          {p.icon}
                        </span>
                        <span className="font-bold truncate" style={{ color: T.textHeading }} title={p.name}>
                          {p.name}
                        </span>
                      </div>
                    </td>
                    <td className="py-2.5 px-2 text-right font-bold tabular-nums" style={{ color: T.textHeading }}>
                      {p.recs}
                    </td>
                    <td className="py-2.5 px-2 text-right font-extrabold tabular-nums" style={{ color: T.successDark }}>
                      {p.conv_rate}%
                    </td>
                    <td className="py-2.5 px-2 text-right font-bold tabular-nums" style={{ color: T.textBody }}>
                      {p.converted}
                    </td>
                    <td className="py-2.5 px-2 text-right font-extrabold tabular-nums" style={{ color: T.primaryDark }}>
                      {fmtVnd(p.revenue)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        {/* Top RM Performance (4 cols) */}
        <SectionCard
          className="lg:col-span-4"
          title="Top RM Performance"
          subtitle="Xếp hạng RM theo tỷ lệ chuyển đổi từ gợi ý AI"
          bodyClassName="px-4 pb-4 pt-1"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}>
                  <th className="py-2 px-2 lbl">#</th>
                  <th className="py-2 px-2 lbl">RM Name</th>
                  <th className="py-2 px-2 lbl text-right">Recs</th>
                  <th className="py-2 px-2 lbl text-right">Conv. Rate</th>
                  <th className="py-2 px-2 lbl text-right">Conv.</th>
                </tr>
              </thead>
              <tbody>
                {(data.top_rms || []).map((rm) => (
                  <tr key={rm.rm_name} style={{ borderBottom: `1px solid ${T.divider}` }}>
                    <td className="py-2.5 px-2 font-bold" style={{ color: T.textMuted }}>
                      {String(rm.no).padStart(2, '0')}
                    </td>
                    <td className="py-2.5 px-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <span
                          className="w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-bold text-white shrink-0"
                          style={{ backgroundColor: avatarColor(rm.rm_name) }}
                        >
                          {getInitials(rm.rm_name)}
                        </span>
                        <span className="font-bold truncate" style={{ color: T.textHeading }}>
                          {rm.rm_name}
                        </span>
                      </div>
                    </td>
                    <td className="py-2.5 px-2 text-right font-semibold tabular-nums" style={{ color: T.textBody }}>
                      {rm.recs}
                    </td>
                    <td className="py-2.5 px-2 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <div className="w-8 h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: T.divider }}>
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
                    <td className="py-2.5 px-2 text-right font-extrabold tabular-nums" style={{ color: T.textHeading }}>
                      {rm.converted}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        {/* Revenue by Product (AI) (3 cols) */}
        <SectionCard
          className="lg:col-span-3"
          title="Revenue by Product (AI)"
          bodyClassName="px-4 pb-4 pt-1 flex flex-col items-center"
        >
          <SvgDonut
            data={(data.revenue_by_product || []).map((r) => ({
              name: r.name,
              value: r.revenue,
              color: r.color,
            }))}
            centerLabel="DOANH THU AI"
            centerValue={data.total_revenue_bn}
            centerUnit="Tỷ VND"
            size={138}
            strokeWidth={22}
          />
          <div className="w-full mt-3 space-y-1.5 text-xs">
            {(data.revenue_by_product || []).map((r) => (
              <div key={r.code} className="flex items-center justify-between gap-2 py-1 border-b last:border-b-0" style={{ borderColor: T.divider }}>
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: r.color }} />
                  <span className="truncate font-medium" style={{ color: T.textBody }} title={r.name}>
                    {r.name}
                  </span>
                </div>
                <div className="flex items-center gap-2 shrink-0 tabular-nums">
                  <span className="font-bold" style={{ color: T.textHeading }}>{fmtVnd(r.revenue)}</span>
                  <span className="font-bold w-10 text-right" style={{ color: r.color }}>{r.percent}%</span>
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>
    </div>
  )
}
