import React from 'react'
import {
  ArrowUpRight,
  Calendar,
  Download,
  Landmark,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  Wallet,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../lib/api'
import VabSelect from '../components/VabSelect'
import {
  avatarColor,
  getInitials,
  KpiCard,
  PALETTE,
  SectionCard,
  shortNboLabel,
  SvgDonut,
  T,
} from '../lib/theme'

const KPI_ICONS = {
  aum: Wallet,
  deposit: Landmark,
  casa: TrendingUp,
  loan: Landmark,
  toi: Sparkles,
  alerts: ShieldAlert,
}

export default function ExecutiveDashboardView({
  dashboard,
  username,
  period,
  onChangePeriod,
  branchId = 'ALL',
  onChangeBranch,
  canFilterBranch = false,
  canOpenLeads = true,
  onOpenSuppressedList,
  onOpenCustomer,
  onNavigate,
  onFilterRm,
}) {
  if (!dashboard) return null

  const bankKpis = dashboard.bank_kpis || []
  const regions = dashboard.region_summary || []
  const maxRegionAssets = Math.max(...regions.map((r) => Number(r.total_assets_bn || 0)), 1)
  const totalRegionAssets = regions.reduce((acc, r) => acc + Number(r.total_assets_bn || 0), 0)
  const topRms = dashboard.top_rms || []
  const aiInsights = dashboard.ai_insights || []

  return (
    <div className="space-y-6 fade-up">
      {/* Header Control Bar: Branch Filter (HO_ADMIN/ALL) + Date Picker + Export Report */}
      <div className="flex items-center justify-end gap-2.5 flex-wrap">
        {canFilterBranch && onChangeBranch && (
          <VabSelect
            value={branchId}
            onChange={onChangeBranch}
            size="pill"
            align="right"
            menuMinWidth={200}
            options={[
              { value: 'ALL', label: 'Toàn hàng (ALL)' },
              { value: 'HN01', label: 'Chi nhánh HN01' },
              { value: 'HN02', label: 'Chi nhánh HN02' },
              { value: 'HCM01', label: 'Chi nhánh HCM01' },
              { value: 'HCM02', label: 'Chi nhánh HCM02' },
              { value: 'DN01', label: 'Chi nhánh DN01' },
              { value: 'CT01', label: 'Chi nhánh CT01' },
            ]}
          />
        )}
        <VabSelect
          value={period}
          onChange={onChangePeriod}
          icon={Calendar}
          size="pill"
          align="right"
          menuMinWidth={170}
          options={[
            { value: '12/2026', label: 'Tháng 12/2026' },
            { value: '11/2026', label: 'Tháng 11/2026' },
            { value: '10/2026', label: 'Tháng 10/2026' },
            { value: 'Q4/2026', label: 'Quý IV / 2026' },
          ]}
        />
        <a
          href={api.exportDashboardUrl(username, period, branchId)}
          download
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold border transition hover:opacity-90"
          style={{ backgroundColor: T.primaryLight, borderColor: T.cardBorder, color: T.primaryDark }}
        >
          <Download className="w-3.5 h-3.5" />
          Xuất báo cáo
        </a>
      </div>

      {/* Row 1: 6 Executive Bank KPI Cards on 1 single row */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        {bankKpis.map((k) => {
          const Icon = KPI_ICONS[k.key] || Wallet
          const isAlert = k.key === 'alerts'
          return (
            <KpiCard
              key={k.key}
              compact
              label={k.label}
              value={k.value}
              unit={k.unit}
              delta={k.delta}
              compare={k.compare}
              pillTone={isAlert ? 'error' : 'success'}
              topColor={k.color}
              iconBg={k.bg}
              iconColor={k.color}
              icon={Icon}
              onClick={
                isAlert
                  ? () => (canOpenLeads ? onNavigate('leads') : onOpenSuppressedList?.())
                  : k.key === 'aum'
                  ? () => onNavigate('list')
                  : undefined
              }
            />
          )
        })}
      </div>

      {/* Row 2: Multi-line KPI Trend (7 cols) + NBO Opportunities Donut (5 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Xu hướng KPI trọng yếu 6 tháng (7 cols) */}
        <SectionCard
          className="lg:col-span-7"
          title="Xu hướng KPI trọng yếu"
          action={
            <span className="text-[11px] font-bold px-2.5 py-1 rounded-lg border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}>
              6 tháng qua
            </span>
          }
          bodyClassName="px-5 pb-5 pt-2"
        >
          <div className="flex items-center gap-4 text-[11.5px] font-semibold mb-3 flex-wrap" style={{ color: T.textSecondary }}>
            {[
              { label: 'Huy động', color: T.success },
              { label: 'CASA', color: T.blue },
              { label: 'Dư nợ vay', color: T.primaryDark },
              { label: 'TOI', color: T.purple },
            ].map((s) => (
              <span key={s.label} className="inline-flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full" style={{ backgroundColor: s.color }} />
                {s.label}
              </span>
            ))}
          </div>
          <div className="h-[240px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dashboard.kpi_trends_6m || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#efe8dc" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: T.textMuted }} axisLine={{ stroke: T.cardBorder }} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: T.textMuted }} axisLine={false} tickLine={false} width={38} />
                <Tooltip contentStyle={{ borderRadius: 12, border: `1px solid ${T.cardBorder}`, fontSize: 11.5 }} />
                <Line type="monotone" dataKey="deposit" name="Huy động (tỷ)" stroke={T.success} strokeWidth={2.4} dot={{ r: 3.5 }} isAnimationActive={false} />
                <Line type="monotone" dataKey="casa" name="CASA (tỷ)" stroke={T.blue} strokeWidth={2.4} dot={{ r: 3.5 }} isAnimationActive={false} />
                <Line type="monotone" dataKey="loan" name="Dư nợ (tỷ)" stroke={T.primaryDark} strokeWidth={2.4} dot={{ r: 3.5 }} isAnimationActive={false} />
                <Line type="monotone" dataKey="toi" name="TOI (tỷ)" stroke={T.purple} strokeWidth={2.4} dot={{ r: 3.5 }} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        {/* Cơ hội kinh doanh NBO Donut (5 cols) */}
        <SectionCard
          className="lg:col-span-5"
          title="Cơ hội kinh doanh (NBO)"
          bodyClassName="px-5 pb-5 pt-2 flex flex-col justify-between"
        >
          <div className="flex items-center gap-5 py-2">
            <SvgDonut
              data={(dashboard.nbo_dist || []).map((item, i) => ({
                ...item,
                color: PALETTE[i % PALETTE.length],
              }))}
              centerLabel="TỔNG KH"
              size={156}
              strokeWidth={24}
            />
            <div className="flex-1 min-w-0 space-y-2.5">
              {(dashboard.nbo_dist || []).map((item, i) => {
                const pct = dashboard.kpis.total_customers
                  ? ((item.value / dashboard.kpis.total_customers) * 100).toFixed(1)
                  : '0.0'
                return (
                  <div key={item.name} className="flex items-center gap-2 text-xs">
                    <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: PALETTE[i % PALETTE.length] }} />
                    <span className="truncate flex-1 font-medium" style={{ color: T.textBody }} title={item.name}>
                      {shortNboLabel(item.name)}
                    </span>
                    <span className="font-bold tabular-nums shrink-0" style={{ color: T.textHeading }}>
                      {item.value}
                    </span>
                    <span className="text-[11px] tabular-nums w-11 text-right shrink-0" style={{ color: T.textMuted }}>
                      ({pct}%)
                    </span>
                  </div>
                )
              })}
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('portfolio')}
            className="mt-3 pt-3 text-xs font-bold flex items-center justify-center gap-1 hover:opacity-80 transition cursor-pointer"
            style={{ borderTop: `1px solid ${T.divider}`, color: T.primaryDark }}
          >
            Xem chi tiết <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </SectionCard>
      </div>

      {/* Row 3: CASA Ratio (5 cols) + Phân bố khu vực (4 cols) + Phân khúc (3 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* CASA Ratio theo tháng (5 cols) */}
        <SectionCard
          className="lg:col-span-5"
          title="CASA Ratio theo tháng"
          action={
            <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-lg border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}>
              6 tháng
            </span>
          }
          bodyClassName="px-5 pb-5 pt-2"
        >
          <div className="h-[230px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dashboard.casa_ratio_6m || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#efe8dc" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: T.textMuted }} axisLine={{ stroke: T.cardBorder }} tickLine={false} />
                <YAxis unit="%" tick={{ fontSize: 11, fill: T.textMuted }} axisLine={false} tickLine={false} width={38} />
                <Tooltip formatter={(v) => [`${v}%`, 'CASA Ratio']} contentStyle={{ borderRadius: 10, fontSize: 11.5 }} />
                <Bar dataKey="value" fill={T.primary} radius={[6, 6, 0, 0]} maxBarSize={32} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        {/* Phân bố theo khu vực Bắc / Trung / Nam (4 cols) */}
        <SectionCard
          className="lg:col-span-4"
          title="Phân bố theo khu vực"
          bodyClassName="px-5 pb-5 pt-2 flex flex-col justify-between space-y-4"
        >
          <div className="space-y-3.5">
            {regions.map((reg, idx) => {
              const val = Number(reg.total_assets_bn || 0)
              const widthPct = Math.max(16, Math.round((val / maxRegionAssets) * 100))
              const sharePct = totalRegionAssets > 0 ? ((val / totalRegionAssets) * 100).toFixed(1) : '0'
              const barColor = [T.primary, T.success, T.blue, T.purple][idx % 4]
              return (
                <div key={reg.region} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <span className="font-bold truncate" style={{ color: T.textHeading }}>
                        {reg.region}
                      </span>
                      {idx === 0 && (
                        <span className="text-[9.5px] font-extrabold px-1.5 py-0.5 rounded uppercase" style={{ backgroundColor: T.warningBg, color: T.warning }}>
                          TOP
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2 shrink-0 tabular-nums">
                      <span className="font-extrabold" style={{ color: T.textHeading }}>{val} tỷ</span>
                      <span className="text-[10.5px] font-bold" style={{ color: T.success }}>↗ {reg.delta}</span>
                    </div>
                  </div>
                  <div className="h-5 rounded-md overflow-hidden" style={{ backgroundColor: T.divider }}>
                    <div
                      className="h-full rounded-md flex items-center justify-end pr-2 text-[10.5px] font-bold text-white tabular-nums"
                      style={{ width: `${widthPct}%`, backgroundColor: barColor }}
                    >
                      {sharePct}%
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
          <div className="pt-3 flex items-center justify-between text-xs" style={{ borderTop: `1px solid ${T.divider}` }}>
            <span style={{ color: T.textMuted }}>
              Tổng: <strong style={{ color: T.textHeading }}>{totalRegionAssets.toFixed(1)} tỷ</strong>
            </span>
            <button
              type="button"
              onClick={() => onNavigate('list')}
              className="font-bold inline-flex items-center gap-0.5 cursor-pointer"
              style={{ color: T.primaryDark }}
            >
              Xem chi tiết <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </SectionCard>

        {/* Phân khúc khách hàng (3 cols) */}
        <SectionCard
          className="lg:col-span-3"
          title="Phân khúc"
          bodyClassName="px-5 pb-5 pt-2 flex flex-col items-center justify-between"
        >
          <SvgDonut
            data={(dashboard.segment_dist || []).map((s, i) => ({
              ...s,
              color: [T.blue, T.success, T.primary, T.purple][i % 4],
            }))}
            centerLabel="TỔNG"
            size={132}
            strokeWidth={20}
          />
          <div className="w-full mt-4 space-y-2">
            {(dashboard.segment_dist || []).map((s, i) => {
              const pct = dashboard.kpis.total_customers
                ? ((s.value / dashboard.kpis.total_customers) * 100).toFixed(0)
                : '0'
              const col = [T.blue, T.success, T.primary, T.purple][i % 4]
              return (
                <div key={s.name} className="flex items-center justify-between text-xs">
                  <span className="flex items-center gap-2 font-semibold" style={{ color: T.textHeading }}>
                    <span className="w-2.5 h-2.5 rounded-xs" style={{ backgroundColor: col }} />
                    {s.name}
                  </span>
                  <span className="font-bold tabular-nums" style={{ color: col }}>
                    {s.value} ({pct}%)
                  </span>
                </div>
              )
            })}
          </div>
        </SectionCard>
      </div>

      {/* Row 4: Hiệu quả RM (7 cols) + Cảnh báo & Gợi ý AI LIVE (5 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Hiệu quả RM — Top 5 RM (7 cols) */}
        <SectionCard
          className="lg:col-span-7"
          title="Hiệu quả RM"
          action={
            <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-lg border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}>
              Top 5 RM
            </span>
          }
          bodyClassName="px-5 pb-4 pt-1"
        >
          <table className="w-full text-xs text-left border-collapse">
            <thead>
              <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                <th className="py-2.5 lbl">Chuyên viên RM</th>
                <th className="py-2.5 lbl text-right">Tổng KH</th>
                <th className="py-2.5 lbl text-right">Cơ hội</th>
                <th className="py-2.5 lbl text-right">Chuyển đổi</th>
                <th className="py-2.5 lbl text-right">Tổng AUM</th>
              </tr>
            </thead>
            <tbody>
              {topRms.map((rm) => (
                <tr
                  key={rm.rm_name}
                  onClick={() => onFilterRm?.(rm.rm_name)}
                  className="cursor-pointer hover:bg-[#f5f8fd] transition"
                  style={{ borderBottom: `1px solid ${T.divider}` }}
                >
                  <td className="py-3 pr-3">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span
                        className="w-7 h-7 rounded-full flex items-center justify-center text-[10.5px] font-bold text-white shrink-0"
                        style={{ backgroundColor: avatarColor(rm.rm_name) }}
                      >
                        {getInitials(rm.rm_name)}
                      </span>
                      <span className="font-bold truncate" style={{ color: T.textHeading }}>
                        {rm.rm_name}
                      </span>
                    </div>
                  </td>
                  <td className="py-3 px-2 text-right font-semibold tabular-nums">{rm.total_customers}</td>
                  <td className="py-3 px-2 text-right font-semibold tabular-nums" style={{ color: T.primaryDark }}>{rm.opportunities}</td>
                  <td className="py-3 px-2 text-right font-extrabold tabular-nums" style={{ color: T.successDark }}>{rm.conv_rate}%</td>
                  <td className="py-3 pl-2 text-right font-extrabold tabular-nums" style={{ color: T.textHeading }}>{rm.sales_bn} tỷ</td>
                </tr>
              ))}
            </tbody>
          </table>
        </SectionCard>

        {/* AI Insights & Alerts LIVE (5 cols) */}
        <SectionCard
          className="lg:col-span-5"
          title="Cảnh báo & Gợi ý AI"
          action={
            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10.5px] font-extrabold" style={{ backgroundColor: T.successBg, color: T.successDark }}>
              <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: T.success }} />
              LIVE
            </span>
          }
          bodyClassName="px-5 pb-5 pt-2 flex flex-col justify-between space-y-2.5"
        >
          <div className="space-y-2.5">
            {aiInsights.map((item, i) => {
              const toneStyle =
                item.tone === 'error'
                  ? { bg: T.errorBg, fg: T.errorDark, icon: ShieldAlert }
                  : item.tone === 'warning'
                  ? { bg: T.warningBg, fg: T.warning, icon: Sparkles }
                  : { bg: T.successBg, fg: T.successDark, icon: TrendingUp }
              const Icon = toneStyle.icon
              return (
                <button
                  key={i}
                  type="button"
                  onClick={() => item.cif && onOpenCustomer(item.cif)}
                  className="w-full text-left p-3 rounded-xl border transition hover:shadow-xs flex items-start gap-3 cursor-pointer"
                  style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
                >
                  <span className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 mt-0.5" style={{ backgroundColor: toneStyle.bg, color: toneStyle.fg }}>
                    <Icon className="w-4 h-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="text-[10px] font-extrabold uppercase tracking-wide" style={{ color: toneStyle.fg }}>
                      {item.badge}
                    </div>
                    <div className="text-[12.5px] font-bold truncate mt-0.5" style={{ color: T.textHeading }}>
                      {item.title}
                    </div>
                    <p className="text-[11px] leading-snug mt-0.5 line-clamp-2" style={{ color: T.textMuted }}>
                      {item.desc}
                    </p>
                  </div>
                </button>
              )
            })}
          </div>
          <button
            type="button"
            onClick={() => onNavigate('ai')}
            className="pt-2 text-xs font-bold flex items-center justify-center gap-1 cursor-pointer"
            style={{ borderTop: `1px solid ${T.divider}`, color: T.primaryDark }}
          >
            Xem tất cả insights <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </SectionCard>
      </div>
    </div>
  )
}
