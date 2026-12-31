import React, { useMemo, useState } from 'react'
import {
  ArrowUpRight,
  Building2,
  Calendar,
  Download,
  Landmark,
  Search,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  Trophy,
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
import { fmtBnVal, fmtPct, branchLabel } from '../lib/format'
import VabSelect from '../components/VabSelect'
import { DashboardSkeleton, ErrorState } from '../components/StatePrimitives'
import {
  avatarColor,
  getInitials,
  KpiCard,
  PageTabs,
  PALETTE,
  SectionCard,
  shortNboLabel,
  SvgDonut,
  T,
} from '../lib/theme'

const CLEAN_KPI_LABELS = {
  aum: 'Tổng tài sản (AUM)',
  deposit: 'Tổng huy động',
  casa: 'Số dư CASA',
  loan: 'Dư nợ cho vay',
  toi: 'Thu nhập (TOI)',
  profit: 'LN trước thuế',
  alerts: 'Cảnh báo cần xử lý',
}

const CLEAN_OPP_LABELS = {
  Deposit: 'Tiền gửi có kỳ hạn',
  deposit: 'Tiền gửi có kỳ hạn',
}

const KPI_ICONS = {
  aum: Wallet,
  deposit: Landmark,
  casa: TrendingUp,
  loan: Landmark,
  toi: Sparkles,
  profit: Trophy,
  alerts: ShieldAlert,
}

export default function ExecutiveDashboardView({
  dashboard,
  error = null,
  onRetry,
  username,
  period,
  onChangePeriod,
  branchId = 'ALL',
  onChangeBranch,
  region = 'ALL',
  onChangeRegion,
  canFilterBranch = false,
  canOpenLeads = true,
  canOpenPortfolio = false,
  onOpenSuppressedList,
  onOpenCustomer,
  onNavigate,
  onFilterRm,
}) {
  const [subTab, setSubTab] = useState('overview') // overview | regions | rms
  const [branchSearch, setBranchSearch] = useState('')
  const [rmSearch, setRmSearch] = useState('')

  if (!dashboard) {
    if (error) return <ErrorState title="Không tải được Tổng quan điều hành" message={error} onRetry={onRetry} />
    return <DashboardSkeleton />
  }

  const bankKpis = dashboard.bank_kpis || []
  const regions = dashboard.region_summary || []
  const maxRegionLoan = Math.max(...regions.map((r) => Number(r.loan_bn ?? r.total_assets_bn ?? 0)), 1)
  const totalRegionLoan = regions.reduce((acc, r) => acc + Number(r.loan_bn ?? r.total_assets_bn ?? 0), 0)
  const oppDist = dashboard.opportunity_dist || dashboard.nbo_dist || []
  const totalOpportunities =
    dashboard.kpis?.total_opportunities ?? oppDist.reduce((acc, x) => acc + Number(x.value || 0), 0)
  const availableBranches = dashboard.available_branches || []
  const hasMultiBranches = availableBranches.length > 1
  const orgTree = dashboard.org_tree || []
  const branchSummary = dashboard.branch_summary || []
  const filteredBranches = branchSummary.filter((b) => {
    const q = branchSearch.trim().toLowerCase()
    if (!q) return true
    return `${b.branch_id} ${b.branch_name} ${b.region || ''}`.toLowerCase().includes(q)
  })
  const topRms = dashboard.top_rms || []
  const allRms = dashboard.all_rms || topRms
  const filteredRms = allRms.filter((rm) => {
    const q = rmSearch.trim().toLowerCase()
    if (!q) return true
    return `${rm.rm_name} ${rm.branch_id || ''} ${rm.branch_name || ''}`.toLowerCase().includes(q)
  })
  const aiInsights = dashboard.ai_insights || []
  const effectiveTab = subTab === 'regions' && !hasMultiBranches ? 'overview' : subTab
  const subTabOptions = [
    { key: 'overview', label: 'Tổng quan' },
    ...(hasMultiBranches ? [{ key: 'regions', label: 'Khu vực & Chi nhánh', count: branchSummary.length }] : []),
    { key: 'rms', label: 'Đội ngũ RM', count: allRms.length },
  ]

  return (
    <div className="space-y-5 fade-up">
      {/* Unified Underline Page Tabs + Global Filters */}
      <PageTabs
        tabs={subTabOptions}
        activeKey={effectiveTab}
        onChange={setSubTab}
        right={
          <>
            {canFilterBranch && onChangeRegion && orgTree.length > 1 && (
              <VabSelect
                value={region}
                onChange={(val) => {
                  onChangeRegion(val)
                  if (val !== 'ALL') onChangeBranch?.('ALL')
                }}
                size="sm"
                align="right"
                menuMinWidth={170}
                options={[
                  { value: 'ALL', label: 'Tất cả khu vực' },
                  ...orgTree.map((rg) => ({
                    value: rg.code,
                    label: `${rg.label} (${rg.branches.length} CN)`,
                  })),
                ]}
              />
            )}
            {canFilterBranch && onChangeBranch && (
              <VabSelect
                value={branchId}
                onChange={onChangeBranch}
                size="sm"
                align="right"
                menuMinWidth={210}
                options={[
                  { value: 'ALL', label: 'Toàn hàng' },
                  ...(region !== 'ALL'
                    ? (orgTree.find((rg) => rg.code === region)?.branches || [])
                    : availableBranches
                  ).map((b) => ({
                    value: b.id,
                    label: branchLabel(b),
                  })),
                ]}
              />
            )}
            <VabSelect
              value={period}
              onChange={onChangePeriod}
              icon={Calendar}
              size="sm"
              align="right"
              menuMinWidth={165}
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
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[12.5px] font-semibold border transition hover:opacity-90"
              style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.primaryDark }}
            >
              <Download className="w-3.5 h-3.5" />
              Xuất báo cáo
            </a>
          </>
        }
      />

      {effectiveTab === 'regions' && hasMultiBranches && (
        <div className="space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
            {regions.map((rg) => (
              <div
                key={rg.region_code || rg.region}
                onClick={() => {
                  if (canFilterBranch && onChangeRegion && rg.region_code) {
                    onChangeRegion(region === rg.region_code ? 'ALL' : rg.region_code)
                  }
                }}
                className="bg-white rounded-xl border p-4 space-y-2 cursor-pointer hover:shadow-xs transition"
                style={{
                  borderColor: region === rg.region_code ? T.primary : T.cardBorder,
                  backgroundColor: region === rg.region_code ? T.primaryLight : T.cardBg,
                }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-extrabold uppercase" style={{ color: T.textHeading }}>{rg.region}</span>
                  <span className="text-xs font-bold" style={{ color: T.successDark }}>↗ {rg.delta} (minh họa)</span>
                </div>
                <div className="text-xl font-extrabold tabular-nums" style={{ color: T.textHeading }}>
                  {Number(rg.total_assets_bn || 0).toFixed(2)} tỷ <span className="text-xs font-semibold" style={{ color: T.textMuted }}>AUM</span>
                </div>
                <div className="grid grid-cols-3 gap-1.5 pt-2 border-t text-[11px] tabular-nums" style={{ borderColor: T.divider }}>
                  <div>
                    <div style={{ color: T.textMuted }}>Dư nợ</div>
                    <div className="font-bold" style={{ color: T.textHeading }}>{Number(rg.loan_bn || 0).toFixed(2)} tỷ</div>
                  </div>
                  <div>
                    <div style={{ color: T.textMuted }}>TOI</div>
                    <div className="font-bold" style={{ color: T.primaryDark }}>{Number(rg.toi_bn || 0).toFixed(2)} tỷ</div>
                  </div>
                  <div>
                    <div style={{ color: T.textMuted }}>Cơ hội</div>
                    <div className="font-bold" style={{ color: T.successDark }}>{rg.opportunities ?? 0}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <SectionCard
            title={`Hiệu quả theo Chi nhánh (${filteredBranches.length})`}
            action={
              <div className="relative">
                <Search className="w-3.5 h-3.5 absolute left-2.5 top-2" style={{ color: T.textLight }} />
                <input
                  value={branchSearch}
                  onChange={(e) => setBranchSearch(e.target.value)}
                  placeholder="Tìm mã CN, tên CN, khu vực…"
                  className="pl-8 pr-3 py-1.5 text-xs rounded-lg border bg-white focus:outline-none w-[210px]"
                  style={{ borderColor: T.cardBorder, color: T.textHeading }}
                />
              </div>
            }
            bodyClassName="px-4 pb-4 pt-1"
          >
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left border-collapse">
                <thead>
                  <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                    <th className="py-2.5 px-2.5 lbl">Chi nhánh</th>
                    <th className="py-2.5 px-2.5 lbl">Khu vực</th>
                    <th className="py-2.5 px-2.5 lbl text-right">KH</th>
                    <th className="py-2.5 px-2.5 lbl text-right">AUM</th>
                    <th className="py-2.5 px-2.5 lbl text-right">Huy động</th>
                    <th className="py-2.5 px-2.5 lbl text-right">CASA</th>
                    <th className="py-2.5 px-2.5 lbl text-right">Dư nợ</th>
                    <th className="py-2.5 px-2.5 lbl text-right">TOI</th>
                    <th className="py-2.5 px-2.5 lbl text-right">Cơ hội</th>
                    <th className="py-2.5 px-2.5 lbl text-right">Sự cố mở</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredBranches.map((b) => (
                    <tr
                      key={b.branch_id}
                      onClick={() => {
                        if (canFilterBranch && onChangeBranch) {
                          onChangeBranch(b.branch_id)
                          setSubTab('overview')
                        }
                      }}
                      className="hover:bg-[#f5f8fd] transition cursor-pointer"
                      style={{ borderBottom: `1px solid ${T.divider}` }}
                    >
                      <td className="py-2.5 px-2.5 whitespace-nowrap">
                        <div className="inline-flex items-center gap-2 font-bold" style={{ color: T.textHeading }}>
                          <Building2 className="w-3.5 h-3.5" style={{ color: T.primary }} />
                          <span>{b.branch_id}</span>
                          <span className="font-normal" style={{ color: T.textSecondary }}>{b.branch_name}</span>
                        </div>
                      </td>
                      <td className="py-2.5 px-2.5 whitespace-nowrap" style={{ color: T.textSecondary }}>{b.region}</td>
                      <td className="py-2.5 px-2.5 text-right font-semibold tabular-nums">{b.total_customers}</td>
                      <td className="py-2.5 px-2.5 text-right font-extrabold tabular-nums" style={{ color: T.textHeading }}>{Number(b.total_assets_billion_vnd || 0).toFixed(2)} tỷ</td>
                      <td className="py-2.5 px-2.5 text-right tabular-nums">{Number(b.deposit_bn || 0).toFixed(2)} tỷ</td>
                      <td className="py-2.5 px-2.5 text-right tabular-nums">{Number(b.casa_bn || 0).toFixed(2)} tỷ</td>
                      <td className="py-2.5 px-2.5 text-right tabular-nums">{Number(b.loan_bn || 0).toFixed(2)} tỷ</td>
                      <td className="py-2.5 px-2.5 text-right font-bold tabular-nums" style={{ color: T.primaryDark }}>{Number(b.toi_bn || 0).toFixed(2)} tỷ</td>
                      <td className="py-2.5 px-2.5 text-right font-bold tabular-nums" style={{ color: T.successDark }}>{b.opportunities ?? 0}</td>
                      <td className="py-2.5 px-2.5 text-right font-bold tabular-nums" style={{ color: b.suppressed_customers > 0 ? T.errorDark : T.textMuted }}>{b.suppressed_customers}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>
        </div>
      )}

      {effectiveTab === 'rms' && (
        <SectionCard
          title={`Hiệu quả Đội ngũ RM (${filteredRms.length})`}
          action={
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-2" style={{ color: T.textLight }} />
              <input
                value={rmSearch}
                onChange={(e) => setRmSearch(e.target.value)}
                placeholder={hasMultiBranches ? 'Tìm tên RM, chi nhánh…' : 'Tìm tên RM…'}
                className="pl-8 pr-3 py-1.5 text-xs rounded-lg border bg-white focus:outline-none w-[210px]"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              />
            </div>
          }
          bodyClassName="px-4 pb-4 pt-1"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                  <th className="py-2.5 px-2.5 lbl">#</th>
                  <th className="py-2.5 px-2.5 lbl">Chuyên viên RM</th>
                  {hasMultiBranches && <th className="py-2.5 px-2.5 lbl">Chi nhánh</th>}
                  <th className="py-2.5 px-2.5 lbl text-right">KH</th>
                  <th className="py-2.5 px-2.5 lbl text-right">AUM</th>
                  <th className="py-2.5 px-2.5 lbl text-right">TOI</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Cơ hội</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Chốt</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Chuyển đổi</th>
                  <th className="py-2.5 px-2.5 lbl text-right">Sự cố mở</th>
                </tr>
              </thead>
              <tbody>
                {filteredRms.map((rm, idx) => (
                  <tr
                    key={`${rm.branch_id || ''}-${rm.rm_name}`}
                    onClick={() => onFilterRm?.(rm.rm_name)}
                    className="hover:bg-[#f5f8fd] transition cursor-pointer"
                    style={{ borderBottom: `1px solid ${T.divider}` }}
                  >
                    <td className="py-2.5 px-2.5 font-bold tabular-nums" style={{ color: T.textMuted }}>
                      {idx + 1}
                    </td>
                    <td className="py-2.5 px-2.5 whitespace-nowrap">
                      <div className="inline-flex items-center gap-2.5">
                        <span
                          className="w-7 h-7 rounded-full flex items-center justify-center text-[11px] font-extrabold text-white shrink-0"
                          style={{ backgroundColor: avatarColor(rm.rm_name) }}
                        >
                          {getInitials(rm.rm_name)}
                        </span>
                        <span className="font-bold" style={{ color: T.textHeading }}>{rm.rm_name}</span>
                      </div>
                    </td>
                    {hasMultiBranches && (
                      <td className="py-2.5 px-2.5 whitespace-nowrap" style={{ color: T.textSecondary }}>
                        <span className="font-semibold" style={{ color: T.textHeading }}>{rm.branch_id}</span>
                        {rm.branch_name ? ` · ${rm.branch_name}` : ''}
                      </td>
                    )}
                    <td className="py-2.5 px-2.5 text-right font-semibold tabular-nums">{rm.total_customers}</td>
                    <td className="py-2.5 px-2.5 text-right font-extrabold tabular-nums" style={{ color: T.textHeading }}>
                      {Number(rm.sales_bn || 0).toFixed(2)} tỷ
                    </td>
                    <td className="py-2.5 px-2.5 text-right font-bold tabular-nums" style={{ color: T.primaryDark }}>
                      {Number(rm.toi_bn || 0).toFixed(2)} tỷ
                    </td>
                    <td className="py-2.5 px-2.5 text-right font-semibold tabular-nums">{rm.opportunities ?? 0}</td>
                    <td className="py-2.5 px-2.5 text-right font-bold tabular-nums" style={{ color: T.successDark }}>
                      {rm.converted ?? 0}
                    </td>
                    <td className="py-2.5 px-2.5 text-right">
                      <span
                        className="inline-block px-2 py-0.5 rounded-full font-bold tabular-nums"
                        style={{ backgroundColor: T.successBg, color: T.successDark }}
                      >
                        {Number(rm.conv_rate || 0).toFixed(1)}%
                      </span>
                    </td>
                    <td
                      className="py-2.5 px-2.5 text-right font-bold tabular-nums"
                      style={{ color: (rm.suppressed_customers || 0) > 0 ? T.errorDark : T.textMuted }}
                    >
                      {rm.suppressed_customers ?? 0}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      )}

      {effectiveTab === 'overview' && (
      <>

      {/* Row 1: 6 Executive Bank KPI Cards on 1 single row */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
        {bankKpis.map((k) => {
          const Icon = KPI_ICONS[k.key] || Wallet
          const isAlert = k.key === 'alerts'
          const fmtVal = typeof k.value === 'string' ? k.value.replace('.', ',') : k.value
          const fmtDelta = typeof k.delta === 'string' ? k.delta.replace('.', ',') : k.delta
          const fmtCompare = typeof k.compare === 'string' ? k.compare.replace(/(\d+)\.(\d+)/g, '$1,$2') : k.compare
          return (
            <KpiCard
              key={k.key}
              compact
              label={CLEAN_KPI_LABELS[k.key] || k.label}
              value={fmtVal}
              unit={k.unit}
              delta={fmtDelta}
              compare={fmtCompare}
              pillTone={isAlert ? 'error' : 'success'}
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
            <span className="text-xs font-bold px-2.5 py-1 rounded-lg border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}>
              6 tháng · số minh họa
            </span>
          }
          bodyClassName="px-5 pb-5 pt-2"
        >
          <div className="flex items-center gap-4 text-xs font-semibold mb-3 flex-wrap" style={{ color: T.textSecondary }}>
            {[
              { label: 'Huy động', color: PALETTE[0] },
              { label: 'CASA', color: PALETTE[1] },
              { label: 'Dư nợ vay', color: PALETTE[2] },
              { label: 'TOI (trục phải)', color: PALETTE[3] },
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
                <CartesianGrid strokeDasharray="3 3" stroke={T.divider} vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: T.textMuted }} axisLine={{ stroke: T.cardBorder }} tickLine={false} />
                <YAxis yAxisId="left" tick={{ fontSize: 11, fill: T.textMuted }} axisLine={false} tickLine={false} width={38} />
                <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11, fill: PALETTE[3] }} axisLine={false} tickLine={false} width={36} />
                <Tooltip contentStyle={{ borderRadius: 12, border: `1px solid ${T.cardBorder}`, fontSize: 11.5 }} />
                <Line yAxisId="left" type="monotone" dataKey="deposit" name="Huy động (tỷ)" stroke={PALETTE[0]} strokeWidth={2} dot={{ r: 2 }} isAnimationActive={false} />
                <Line yAxisId="left" type="monotone" dataKey="casa" name="CASA (tỷ)" stroke={PALETTE[1]} strokeDasharray="7 3" strokeWidth={2} dot={{ r: 2 }} isAnimationActive={false} />
                <Line yAxisId="left" type="monotone" dataKey="loan" name="Dư nợ (tỷ)" stroke={PALETTE[2]} strokeDasharray="3 3" strokeWidth={2} dot={{ r: 2 }} isAnimationActive={false} />
                <Line yAxisId="right" type="monotone" dataKey="toi" name="TOI (tỷ)" stroke={PALETTE[3]} strokeDasharray="9 3 2 3" strokeWidth={2} dot={{ r: 2 }} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        {/* Cơ hội kinh doanh Donut (5 cols) */}
        <SectionCard
          className="lg:col-span-5"
          title="Cơ hội kinh doanh"
          bodyClassName="px-5 pb-5 pt-2 flex flex-col justify-between"
        >
          <div className="flex flex-wrap items-center justify-center gap-5 py-2">
            <SvgDonut
              data={oppDist.map((item, i) => ({
                ...item,
                name: CLEAN_OPP_LABELS[item.label || item.name] || item.label || item.name,
                color: PALETTE[i % PALETTE.length],
              }))}
              centerLabel="Tổng cơ hội"
              centerValue={totalOpportunities}
              size={156}
              strokeWidth={20}
            />
            <div className="flex-1 basis-[215px] min-w-0 space-y-2.5">
              {oppDist.map((item, i) => {
                const pct =
                  item.percent !== undefined
                    ? fmtPct(item.percent, 1)
                    : totalOpportunities
                    ? fmtPct((item.value / totalOpportunities) * 100, 1)
                    : '0,0%'
                const rawLabel = item.label || shortNboLabel(item.name)
                const displayLabel = CLEAN_OPP_LABELS[rawLabel] || rawLabel
                return (
                  <div key={item.key || item.name} className="flex items-center gap-2 text-[13px]">
                    <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: PALETTE[i % PALETTE.length] }} />
                    <span className="truncate flex-1 font-medium" style={{ color: T.textBody }} title={displayLabel}>
                      {displayLabel}
                    </span>
                    <span className="font-bold tabular-nums shrink-0" style={{ color: T.textHeading }}>
                      {item.value}
                    </span>
                    <span className="text-[12.5px] tabular-nums w-12 text-right shrink-0" style={{ color: T.textMuted }}>
                      ({pct})
                    </span>
                  </div>
                )
              })}
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate(canOpenPortfolio ? 'portfolio' : canOpenLeads ? 'leads' : 'list')}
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
            <span className="text-xs font-bold px-2.5 py-0.5 rounded-lg border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}>
              6 tháng · số minh họa
            </span>
          }
          bodyClassName="px-5 pb-5 pt-2"
        >
          <div className="h-[230px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dashboard.casa_ratio_6m || []}>
                <CartesianGrid strokeDasharray="3 3" stroke={T.divider} vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: T.textMuted }} axisLine={{ stroke: T.cardBorder }} tickLine={false} />
                <YAxis unit="%" tick={{ fontSize: 11, fill: T.textMuted }} axisLine={false} tickLine={false} width={38} />
                <Tooltip formatter={(v) => [`${v}%`, 'CASA Ratio']} contentStyle={{ borderRadius: 10, fontSize: 11.5 }} />
                <Bar dataKey="value" fill={PALETTE[0]} radius={[5, 5, 0, 0]} maxBarSize={32} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        {/* Phân bố theo khu vực (Theo dư nợ) */}
        <SectionCard
          className="lg:col-span-4"
          title="Phân bố theo khu vực"
          action={
            <span className="text-xs font-bold px-2.5 py-0.5 rounded-lg border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}>
              Dư nợ · % minh họa
            </span>
          }
          bodyClassName="px-5 pb-5 pt-2 flex flex-col justify-between space-y-4"
        >
          <div className="space-y-4">
            {regions.map((reg, idx) => {
              const val = Number(reg.loan_bn ?? reg.total_assets_bn ?? 0)
              const widthPct = Math.max(16, Math.round((val / maxRegionLoan) * 100))
              const sharePct = totalRegionLoan > 0 ? fmtPct((val / totalRegionLoan) * 100, 1) : '0%'
              const barColor = idx === 0 ? PALETTE[0] : PALETTE[2]
              const cleanDelta = String(reg.delta || '').replace('.', ',')
              return (
                <div key={reg.region_code || reg.region} className="space-y-1.5">
                  <div className="flex flex-wrap gap-1 items-center justify-between text-[13px]">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <span className="font-semibold truncate" style={{ color: T.textHeading }}>
                        {reg.region}
                      </span>
                      {idx === 0 && (
                        <span className="text-[11.5px] font-semibold px-1.5 py-0.5 rounded-md" style={{ backgroundColor: T.warmBg, color: T.textSecondary }}>
                          Dẫn đầu
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2 shrink-0 tabular-nums">
                      <span className="font-bold" style={{ color: T.textHeading }}>{fmtBnVal(val)}</span>
                      <span className="text-[12.5px] font-semibold" style={{ color: cleanDelta.startsWith('-') ? T.errorDark : T.successDark }}>{cleanDelta.startsWith('-') ? '↓' : '↑'} {cleanDelta}</span>
                    </div>
                  </div>
                  <div className="h-6 rounded-md overflow-hidden" style={{ backgroundColor: T.divider }}>
                    <div
                      className="h-full rounded-md flex items-center justify-end pr-2 text-[12px] font-semibold text-white tabular-nums"
                      style={{ width: `${widthPct}%`, backgroundColor: barColor }}
                    >
                      {sharePct}
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
          <div className="pt-3 flex items-center justify-between text-[13px]" style={{ borderTop: `1px solid ${T.divider}` }}>
            <span style={{ color: T.textMuted }}>
              Tổng dư nợ: <strong style={{ color: T.textHeading }}>{fmtBnVal(totalRegionLoan)}</strong>
            </span>
            <button
              type="button"
              onClick={() => onNavigate('list')}
              className="font-semibold inline-flex items-center gap-0.5 cursor-pointer hover:underline"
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
              color: PALETTE[i % PALETTE.length],
            }))}
            centerLabel="Tổng KH"
            size={132}
            strokeWidth={18}
          />
          <div className="w-full mt-4 space-y-2">
            {(dashboard.segment_dist || []).map((s, i) => {
              const pct = dashboard.kpis.total_customers
                ? ((s.value / dashboard.kpis.total_customers) * 100).toFixed(0)
                : '0'
              const col = PALETTE[i % PALETTE.length]
              return (
                <div key={s.name} className="flex items-center justify-between text-[13px]">
                  <span className="flex items-center gap-2 font-medium" style={{ color: T.textHeading }}>
                    <span className="w-2.5 h-2.5 rounded-xs" style={{ backgroundColor: col }} />
                    {s.name}
                  </span>
                  <span className="font-semibold tabular-nums" style={{ color: T.textHeading }}>
                    {s.value} ({pct}%)
                  </span>
                </div>
              )
            })}
          </div>
        </SectionCard>
      </div>

      {/* Row 4: Hiệu quả RM (7 cols) + Cảnh báo & Gợi ý AI (5 cols) — align-items start to prevent panel-void */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Hiệu quả RM — Top 5 RM (7 cols) */}
        <SectionCard
          className="lg:col-span-7"
          title="Hiệu quả RM"
          action={
            <button
              type="button"
              onClick={() => setSubTab('rms')}
              className="text-[12.5px] font-semibold inline-flex items-center gap-0.5 cursor-pointer hover:underline"
              style={{ color: T.primaryDark }}
            >
              Xem tất cả ({allRms.length}) <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          }
          bodyClassName="px-5 pb-4 pt-1"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-[13.5px] text-left border-collapse">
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
                          className="w-7 h-7 rounded-full flex items-center justify-center text-[12px] font-bold text-white shrink-0"
                          style={{ backgroundColor: avatarColor(rm.rm_name) }}
                        >
                          {getInitials(rm.rm_name)}
                        </span>
                        <span className="font-semibold truncate" style={{ color: T.textHeading }}>
                          {rm.rm_name}
                        </span>
                      </div>
                    </td>
                    <td className="py-3 px-2 text-right font-medium tabular-nums">{rm.total_customers}</td>
                    <td className="py-3 px-2 text-right font-medium tabular-nums" style={{ color: T.primaryDark }}>{rm.opportunities}</td>
                    <td className="py-3 px-2 text-right font-semibold tabular-nums" style={{ color: T.successDark }}>{fmtPct(rm.conv_rate, 1)}</td>
                    <td className="py-3 pl-2 text-right font-bold tabular-nums" style={{ color: T.textHeading }}>{fmtBnVal(rm.sales_bn)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        {/* Cảnh báo & Gợi ý AI (5 cols) — clean list, no LIVE badge or icon-in-box slop */}
        <SectionCard
          className="lg:col-span-5"
          title="Cảnh báo & Gợi ý AI"
          action={
            <button
              type="button"
              onClick={() => onNavigate('ai')}
              className="text-[12.5px] font-semibold inline-flex items-center gap-0.5 cursor-pointer hover:underline"
              style={{ color: T.primaryDark }}
            >
              Xem hiệu quả AI <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          }
          bodyClassName="px-5 pb-4 pt-1"
        >
          <div className="divide-y" style={{ borderColor: T.divider }}>
            {aiInsights.map((item, i) => {
              const barColor =
                item.tone === 'error'
                  ? T.error
                  : item.tone === 'warning'
                  ? T.warning
                  : item.tone === 'info'
                  ? T.primary
                  : T.success
              const tagText = item.badge
                ? item.badge.charAt(0).toUpperCase() + item.badge.slice(1).toLowerCase()
                : ''
              return (
                <button
                  key={i}
                  type="button"
                  onClick={() => {
                    if (item.cif) onOpenCustomer(item.cif)
                    else if (item.nav_tab) onNavigate(item.nav_tab === 'leads' && !canOpenLeads ? 'list' : item.nav_tab)
                  }}
                  className="w-full text-left py-3 first:pt-2 last:pb-1 transition hover:opacity-85 flex items-start gap-3 cursor-pointer"
                >
                  <span className="w-1 self-stretch rounded-full shrink-0 mt-0.5" style={{ backgroundColor: barColor }} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[13.5px] font-semibold leading-snug" style={{ color: T.textHeading }}>
                        {String(item.title || '').replace(/(\d+)\.(\d+)/g, '$1,$2')}
                      </span>
                      {tagText && (
                        <span className="text-[12px] font-medium shrink-0" style={{ color: barColor }}>
                          {tagText}
                        </span>
                      )}
                    </div>
                    <p className="text-[12.5px] leading-relaxed mt-0.5" style={{ color: T.textSecondary }}>
                      {item.desc}
                    </p>
                  </div>
                </button>
              )
            })}
          </div>
        </SectionCard>
      </div>
      </>
      )}
    </div>
  )
}
