import React, { useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Building2,
  Calendar,
  CheckCircle2,
  Clock,
  CreditCard,
  FileEdit,
  Landmark,
  Lock,
  Mail,
  MapPin,
  Phone,
  PlusCircle,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  User,
  UserCheck,
  Users,
  Wallet,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../api'
import {
  AiMatchRing,
  avatarColor,
  CARD_STATUS_LABELS,
  fmtVnd,
  getInitials,
  NBA_LABELS,
  parseInteractionNote,
  SectionCard,
  SegmentPill,
  Sparkline,
  SvgDonut,
  T,
} from '../theme'
import RmCopilotPanel from './RmCopilotPanel'
import SmartNoteWorkspace from './SmartNoteWorkspace'

export default function Customer360View({
  username,
  status,
  selectedCif,
  customerDetail,
  detailError,
  onSelectCif,
  onOpenLeadModal,
  onOpenPdfPage,
  onRefreshCustomer,
  showToast,
}) {
  const [c360Tab, setC360Tab] = useState('overview') // overview | ai | note | timeline
  const [prodFilter, setProdFilter] = useState('all')
  const [timelineType, setTimelineType] = useState('all')
  const [creatingPlan, setCreatingPlan] = useState(false)

  const handleCreateCarePlan = async () => {
    if (!customerDetail) return
    setCreatingPlan(true)
    try {
      const p = customerDetail.profile
      const steps = (customerDetail.care_steps || []).map((s) => s.title)
      await api.createCarePlan(String(p.cif), {
        username,
        title: p.sales_suppressed ? `Khôi phục sự cố ${p.open_ticket_id || ''}` : p.next_best_offer,
        steps,
      })
      showToast?.(`Đã tạo kế hoạch chăm sóc 5 bước cho ${p.full_name} & đồng bộ vào Timeline`)
      await onRefreshCustomer?.()
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setCreatingPlan(false)
    }
  }

  return (
    <div className="space-y-4 fade-up">
      {/* Quick Demo Persona Strip */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {[
            { cif: '200001', label: '200001 · Chặn bán (Điều 11)' },
            { cif: '200002', label: '200002 · Priority Đáo hạn' },
            { cif: '200003', label: '200003 · Sau 48h hạ nhiệt' },
          ].map((item) => {
            const active = String(selectedCif) === item.cif
            return (
              <button
                key={item.cif}
                type="button"
                onClick={() => onSelectCif(item.cif)}
                className="px-3 py-1.5 rounded-xl text-xs font-semibold border transition cursor-pointer"
                style={{
                  backgroundColor: active ? T.sidebarBg : '#ffffff',
                  color: active ? '#ffffff' : T.textSecondary,
                  borderColor: active ? T.sidebarBg : T.cardBorder,
                }}
              >
                {item.label}
              </button>
            )
          })}
        </div>
      </div>

      {/* 403 RLS Forbidden Alert */}
      {detailError && (
        <div
          className="rounded-2xl border p-5 space-y-2"
          style={{
            backgroundColor: T.errorBg,
            borderColor: '#e8b4a6',
            borderTopWidth: 3,
            borderTopColor: T.error,
          }}
        >
          <div className="flex items-center gap-2 font-extrabold text-sm" style={{ color: T.errorDark }}>
            <ShieldAlert className="w-5 h-5" />
            403 · Bị chặn bởi Row-Level Security (RLS)
          </div>
          <p className="text-xs leading-relaxed" style={{ color: T.errorDark }}>
            {String(detailError).replace(/^FORBIDDEN:\s*/i, '')}
          </p>
        </div>
      )}

      {customerDetail &&
        (() => {
          const p = customerDetail.profile
          const isSuppressed = p.sales_suppressed === 1
          const ps = customerDetail.portfolio_summary || {}
          const prof = customerDetail.profitability || {}
          const spending = customerDetail.spending || { categories: [], monthly_trend: [], top_merchants: [] }
          const risk = customerDetail.risk_snapshot || { cic: {}, aml: [], fraud: [] }
          const rel = customerDetail.relationships || { companies: [], individuals: [] }
          const products = customerDetail.unified_products || []
          const filteredProducts = prodFilter === 'all' ? products : products.filter((x) => x.category === prodFilter)
          const timeline = customerDetail.timeline || []
          const filteredTimeline = timelineType === 'all' ? timeline : timeline.filter((t) => t.type === timelineType)

          return (
            <>
              {/* FULL TEMPLATE IDENTITY HEADER (_B) */}
              <div className="bg-white rounded-2xl border p-4.5" style={{ borderColor: T.cardBorder }}>
                <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-center">
                  {/* Identity & Contact (6 cols) */}
                  <div className="xl:col-span-6 flex items-start gap-3.5 min-w-0">
                    <div
                      className="w-13 h-13 rounded-full flex items-center justify-center text-base font-extrabold text-white shrink-0"
                      style={{ backgroundColor: avatarColor(p.full_name) }}
                    >
                      {getInitials(p.full_name)}
                    </div>
                    <div className="min-w-0 flex-1 space-y-1.5">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h2 className="text-[18px] font-extrabold tracking-tight" style={{ color: T.textHeading }}>
                          {p.full_name}
                        </h2>
                        <span className="text-[11px] font-mono font-bold px-2 py-0.5 rounded-md border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}>
                          CIF {p.cif}
                        </span>
                        <SegmentPill segment={p.segment} />
                        {p.pii_masked && (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-bold" style={{ backgroundColor: T.warningBg, color: T.warning }}>
                            <Lock className="w-3 h-3" /> Đã che PII
                          </span>
                        )}
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1 text-[11.5px]" style={{ color: T.textSecondary }}>
                        <span className="inline-flex items-center gap-1.5 truncate">
                          <Calendar className="w-3 h-3 shrink-0" style={{ color: T.textLight }} />
                          NS: <strong style={{ color: T.textBody }}>{p.dob || '—'}</strong> ({p.age || '—'} tuổi)
                        </span>
                        <span className="inline-flex items-center gap-1.5 truncate font-mono">
                          <UserCheck className="w-3 h-3 shrink-0" style={{ color: T.textLight }} />
                          CCCD: <strong style={{ color: T.textBody }}>{p.id_card}</strong>
                        </span>
                        <span className="inline-flex items-center gap-1.5 truncate font-mono">
                          <Phone className="w-3 h-3 shrink-0" style={{ color: T.textLight }} />
                          {p.phone}
                        </span>
                        <span className="inline-flex items-center gap-1.5 truncate">
                          <Mail className="w-3 h-3 shrink-0" style={{ color: T.textLight }} />
                          {p.email || '—'}
                        </span>
                        <span className="inline-flex items-center gap-1.5 sm:col-span-2 truncate">
                          <MapPin className="w-3 h-3 shrink-0" style={{ color: T.textLight }} />
                          {p.address || p.branch_name}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Governance Badges: KYC / Tier / AML / Risk Rating (3 cols) */}
                  <div className="xl:col-span-3 grid grid-cols-2 gap-2">
                    {[
                      { label: 'KYC', value: 'Verified', ok: true },
                      { label: 'Xếp hạng', value: p.segment, ok: true },
                      { label: 'AML Status', value: 'Clear', ok: true },
                      { label: 'Risk Rating', value: `Hạng ${p.credit_rating}`, ok: true },
                    ].map((b) => (
                      <div key={b.label} className="px-2.5 py-1.5 rounded-xl border bg-[#f8fbff]" style={{ borderColor: '#d4e3f3' }}>
                        <div className="text-[9.5px] font-bold uppercase tracking-wider" style={{ color: T.textMuted }}>
                          {b.label}
                        </div>
                        <div className="text-xs font-extrabold flex items-center gap-1 mt-0.5" style={{ color: T.textHeading }}>
                          <CheckCircle2 className="w-3 h-3 shrink-0" style={{ color: T.success }} />
                          <span className="truncate">{b.value}</span>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* RM Phụ Trách Block (3 cols) */}
                  <div className="xl:col-span-3 p-3 rounded-xl border space-y-1 text-xs" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                    <div className="text-[9.5px] font-extrabold uppercase tracking-wider" style={{ color: T.primaryDark }}>
                      RM PHỤ TRÁCH
                    </div>
                    <div className="font-extrabold truncate" style={{ color: T.textHeading }}>
                      {p.portfolio_id || 'RM01'} · {p.rm_name}
                    </div>
                    <div className="text-[11px] truncate" style={{ color: T.textSecondary }}>
                      {p.branch_id} · {p.branch_name}
                    </div>
                    <div className="text-[11px] font-bold" style={{ color: T.successDark }}>
                      Tổng AUM: {fmtVnd(p.total_assets)}
                    </div>
                  </div>
                </div>
              </div>

              {/* 4 TEMPLATE TABS: Customer Overview | AI Analysis | Smart Note | Customer Timeline */}
              <div className="flex items-center gap-2.5 flex-wrap">
                {[
                  { key: 'overview', label: 'Customer Overview', icon: User },
                  { key: 'ai', label: 'AI Analysis', icon: Sparkles },
                  { key: 'note', label: 'Smart Note', icon: FileEdit },
                  { key: 'timeline', label: `Customer Timeline (${timeline.length})`, icon: Clock },
                ].map((t) => {
                  const Icon = t.icon
                  const active = c360Tab === t.key
                  return (
                    <button
                      key={t.key}
                      type="button"
                      onClick={() => setC360Tab(t.key)}
                      className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-[13px] font-bold border transition cursor-pointer"
                      style={{
                        backgroundColor: active ? T.textHeading : '#ffffff',
                        borderColor: active ? T.textHeading : T.cardBorder,
                        color: active ? '#ffffff' : T.textHeading,
                      }}
                    >
                      <Icon className="w-4 h-4" style={{ color: T.primary }} />
                      {t.label}
                    </button>
                  )
                })}
              </div>

              {/* ================= TAB 1: CUSTOMER OVERVIEW ================= */}
              {c360Tab === 'overview' && (
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                  {/* Portfolio Summary (8 cols) */}
                  <SectionCard className="lg:col-span-8" title="Portfolio Summary" bodyClassName="px-4 pb-4 pt-1 space-y-3">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div className="p-3.5 rounded-xl border flex items-center justify-between gap-2" style={{ borderColor: T.cardBorder, borderTopWidth: 3, borderTopColor: T.primary }}>
                        <div>
                          <div className="lbl">TOTAL PORTFOLIO VALUE</div>
                          <div className="text-[22px] font-extrabold tabular-nums mt-1" style={{ color: T.textHeading }}>
                            {fmtVnd(ps.total_value)}
                          </div>
                          <div className="flex items-center gap-1.5 mt-1 text-[11px]">
                            <span className="px-1.5 py-0.5 rounded font-bold" style={{ backgroundColor: T.successBg, color: T.successDark }}>
                              ↗ {ps.total_delta || '+6.4%'}
                            </span>
                            <span style={{ color: T.textMuted }}>Tăng trưởng 30 ngày</span>
                          </div>
                        </div>
                        <Sparkline color={T.primary} up />
                      </div>

                      <div className="p-3.5 rounded-xl border flex items-center justify-between gap-2" style={{ borderColor: T.cardBorder, borderTopWidth: 3, borderTopColor: ps.casa_trend_up ? T.success : T.error }}>
                        <div>
                          <div className="lbl">CASA (KHÔNG KỲ HẠN)</div>
                          <div className="text-[22px] font-extrabold tabular-nums mt-1" style={{ color: T.textHeading }}>
                            {fmtVnd(ps.casa_value)}
                          </div>
                          <div className="flex items-center gap-1.5 mt-1 text-[11px]">
                            <span
                              className="px-1.5 py-0.5 rounded font-bold"
                              style={{
                                backgroundColor: ps.casa_trend_up ? T.successBg : T.errorBg,
                                color: ps.casa_trend_up ? T.successDark : T.errorDark,
                              }}
                            >
                              {ps.casa_trend_up ? '↗' : '↘'} {ps.casa_delta || '+3.2%'}
                            </span>
                            <span style={{ color: T.textMuted }}>so với 30 ngày trước</span>
                          </div>
                        </div>
                        <Sparkline color={ps.casa_trend_up ? T.success : T.error} up={ps.casa_trend_up} />
                      </div>
                    </div>

                    <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
                      {[
                        { label: 'DEPOSIT', val: fmtVnd(ps.deposit_value), sub: ps.deposit_delta, color: T.success, up: true },
                        { label: 'LOAN', val: fmtVnd(ps.loan_value), sub: `${ps.loan_count || 0} HĐ vay`, color: T.purple, up: true },
                        { label: 'CARD OUTST.', val: fmtVnd(ps.card_outstanding), sub: `${ps.card_count || 0} thẻ`, color: T.primaryDark, up: true },
                        { label: 'INSURANCE', val: fmtVnd(ps.insurance_value), sub: ps.insurance_value > 0 ? 'Đang hiệu lực' : 'Chưa tham gia', color: T.warning, up: ps.insurance_value > 0 },
                        { label: 'INVESTMENT', val: fmtVnd(ps.investment_value), sub: ps.investment_value > 0 ? 'Quỹ mở' : 'Cơ hội mở mới', color: T.blue, up: ps.investment_value > 0 },
                      ].map((m) => (
                        <div key={m.label} className="p-2.5 rounded-xl border bg-white space-y-1" style={{ borderColor: T.cardBorder, borderTopWidth: 3, borderTopColor: m.color }}>
                          <div className="text-[9.5px] font-bold uppercase tracking-wide truncate" style={{ color: T.textMuted }}>{m.label}</div>
                          <div className="text-[14px] font-extrabold tabular-nums truncate" style={{ color: T.textHeading }}>{m.val}</div>
                          <div className="text-[10px] truncate" style={{ color: T.textLight }}>{m.sub}</div>
                          <Sparkline color={m.color} up={m.up} width={72} height={16} />
                        </div>
                      ))}
                    </div>
                  </SectionCard>

                  {/* Customer Profitability TOI / NII / NFI (4 cols) */}
                  <SectionCard
                    className="lg:col-span-4"
                    title="Customer Profitability"
                    subtitle={`Đơn vị: ${prof.unit || 'triệu VND'}`}
                    bodyClassName="px-4 pb-4 pt-1"
                  >
                    <table className="w-full text-xs text-right border-collapse">
                      <thead>
                        <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                          <th className="py-2 text-left lbl">Chỉ tiêu</th>
                          <th className="py-2 lbl">CM</th>
                          <th className="py-2 lbl">YTD</th>
                          <th className="py-2 lbl">PY</th>
                          <th className="py-2 lbl">Avg YTD</th>
                        </tr>
                      </thead>
                      <tbody>
                        {[
                          { key: 'TOI', name: 'Tổng thu nhập', data: prof.toi || {} },
                          { key: 'NII', name: 'Thu nhập lãi thuần', data: prof.nii || {} },
                          { key: 'NFI', name: 'Thu nhập phí', data: prof.nfi || {} },
                        ].map((row) => (
                          <tr key={row.key} style={{ borderBottom: `1px solid ${T.divider}` }}>
                            <td className="py-2.5 text-left">
                              <div className="font-extrabold" style={{ color: T.textHeading }}>{row.key}</div>
                              <div className="text-[10px]" style={{ color: T.textMuted }}>{row.name}</div>
                            </td>
                            <td className="py-2.5 font-bold tabular-nums" style={{ color: T.primaryDark }}>{row.data.cm ?? '—'}</td>
                            <td className="py-2.5 font-bold tabular-nums" style={{ color: T.textHeading }}>{row.data.ytd ?? '—'}</td>
                            <td className="py-2.5 tabular-nums" style={{ color: T.textSecondary }}>{row.data.py ?? '—'}</td>
                            <td className="py-2.5 tabular-nums font-semibold" style={{ color: T.successDark }}>{row.data.avg_ytd ?? '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </SectionCard>

                  {/* Sản phẩm đang nắm giữ (6 cols) */}
                  <SectionCard
                    className="lg:col-span-6"
                    title={`Sản phẩm đang nắm giữ (${products.length})`}
                    action={
                      <div className="flex flex-wrap gap-1">
                        {[
                          { key: 'all', label: 'Tất cả' },
                          { key: 'deposit', label: 'Tiền gửi' },
                          { key: 'loan', label: 'Vay' },
                          { key: 'card', label: 'Thẻ' },
                          { key: 'insurance', label: 'BH' },
                          { key: 'investment', label: 'Đầu tư' },
                        ].map((f) => (
                          <button
                            key={f.key}
                            type="button"
                            onClick={() => setProdFilter(f.key)}
                            className="px-2 py-0.5 rounded-md text-[10.5px] font-bold cursor-pointer"
                            style={{
                              backgroundColor: prodFilter === f.key ? T.primary : T.warmBg,
                              color: prodFilter === f.key ? '#ffffff' : T.textSecondary,
                            }}
                          >
                            {f.label}
                          </button>
                        ))}
                      </div>
                    }
                    bodyClassName="px-4 pb-4 pt-1"
                  >
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs text-left border-collapse">
                        <thead>
                          <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                            <th className="py-2 lbl">Sản phẩm</th>
                            <th className="py-2 lbl">Số TK / HĐ</th>
                            <th className="py-2 lbl text-right">Số dư</th>
                            <th className="py-2 lbl">Ngày mở</th>
                            <th className="py-2 lbl text-right">Trạng thái</th>
                          </tr>
                        </thead>
                        <tbody>
                          {filteredProducts.length === 0 ? (
                            <tr>
                              <td colSpan={5} className="py-6 text-center" style={{ color: T.textMuted }}>
                                Không có sản phẩm trong nhóm này
                              </td>
                            </tr>
                          ) : (
                            filteredProducts.map((pr, idx) => {
                              const bad = String(pr.status || '').toUpperCase() !== 'ACTIVE'
                              return (
                                <tr key={`${pr.code}-${idx}`} style={{ borderBottom: `1px solid ${T.divider}` }}>
                                  <td className="py-2.5 font-bold" style={{ color: T.textHeading }}>
                                    {pr.name}
                                    <span className="ml-1.5 text-[10px] font-normal px-1.5 py-0.5 rounded bg-[#faf7f1]" style={{ color: T.textMuted }}>
                                      {pr.category_label}
                                    </span>
                                  </td>
                                  <td className="py-2.5 font-mono text-[11px]" style={{ color: T.textSecondary }}>{pr.code}</td>
                                  <td className="py-2.5 text-right font-extrabold tabular-nums" style={{ color: T.textHeading }}>
                                    {fmtVnd(pr.balance)}
                                  </td>
                                  <td className="py-2.5 text-[11px]" style={{ color: T.textMuted }}>{pr.open_date}</td>
                                  <td className="py-2.5 text-right">
                                    <span
                                      className="px-2 py-0.5 rounded-full text-[10px] font-bold"
                                      style={{
                                        backgroundColor: bad ? T.errorBg : T.successBg,
                                        color: bad ? T.errorDark : T.successDark,
                                      }}
                                    >
                                      {CARD_STATUS_LABELS[pr.status] || pr.status}
                                    </span>
                                  </td>
                                </tr>
                              )
                            })
                          )}
                        </tbody>
                      </table>
                    </div>
                  </SectionCard>

                  {/* Hoạt động gần đây (3 cols) */}
                  <SectionCard
                    className="lg:col-span-3"
                    title="Hoạt động gần đây"
                    action={
                      <button
                        type="button"
                        onClick={() => setC360Tab('timeline')}
                        className="text-[11px] font-bold cursor-pointer"
                        style={{ color: T.primaryDark }}
                      >
                        Xem toàn bộ →
                      </button>
                    }
                    bodyClassName="px-4 pb-4 pt-1 space-y-2.5"
                  >
                    {timeline.slice(0, 4).map((ev) => (
                      <div key={ev.id} className="p-2.5 rounded-xl border text-xs" style={{ backgroundColor: T.warmBg, borderColor: T.divider }}>
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold truncate" style={{ color: T.textHeading }}>{ev.title}</span>
                          <span className="text-[10px] font-mono shrink-0" style={{ color: T.textMuted }}>{ev.sort_date}</span>
                        </div>
                        <p className="text-[11px] mt-1 line-clamp-2" style={{ color: T.textSecondary }}>
                          {parseInteractionNote(ev.desc).text || ev.desc}
                        </p>
                      </div>
                    ))}
                  </SectionCard>

                  {/* Customer Signals (3 cols) */}
                  <SectionCard className="lg:col-span-3" title="Customer Signals" bodyClassName="px-4 pb-4 pt-1 space-y-2.5">
                    {(customerDetail.signals || []).map((s, idx) => {
                      const col = s.level === 'High' ? { bg: T.errorBg, fg: T.errorDark } : s.level === 'Medium' ? { bg: T.warningBg, fg: T.warning } : { bg: T.successBg, fg: T.successDark }
                      return (
                        <div key={idx} className="flex items-start gap-2.5 pb-2.5 border-b last:border-b-0 last:pb-0" style={{ borderColor: T.divider }}>
                          <span className="w-6 h-6 rounded-md flex items-center justify-center text-xs font-extrabold shrink-0" style={{ backgroundColor: col.bg, color: col.fg }}>
                            {s.level === 'High' ? '!' : s.level === 'Medium' ? '~' : '✓'}
                          </span>
                          <div className="min-w-0">
                            <div className="text-xs font-bold leading-snug" style={{ color: T.textHeading }}>{s.title}</div>
                            <div className="text-[10.5px] mt-0.5" style={{ color: T.textMuted }}>{s.time} · Mức {s.level}</div>
                          </div>
                        </div>
                      )
                    })}
                  </SectionCard>

                  {/* Relationship Summary (4 cols) */}
                  <SectionCard className="lg:col-span-4" title="Relationship Summary" bodyClassName="px-4 pb-4 pt-1 space-y-3 text-xs">
                    <div className="flex items-center gap-4 px-3 py-2 rounded-xl" style={{ backgroundColor: T.warmBg }}>
                      <div>
                        <span style={{ color: T.textMuted }}>Companies: </span>
                        <strong style={{ color: T.warning }}>{rel.companies.length}</strong>
                      </div>
                      <span className="w-px h-4" style={{ backgroundColor: T.cardBorder }} />
                      <div>
                        <span style={{ color: T.textMuted }}>Individuals: </span>
                        <strong style={{ color: T.primaryDark }}>{rel.individuals.length}</strong>
                      </div>
                    </div>
                    <div className="space-y-2">
                      {rel.companies.map((c, i) => (
                        <div key={i} className="p-2.5 rounded-xl border flex items-start gap-2.5" style={{ borderColor: T.divider }}>
                          <span className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: T.warningBg, color: T.warning }}>
                            <Building2 className="w-3.5 h-3.5" />
                          </span>
                          <div className="min-w-0">
                            <div className="font-bold truncate" style={{ color: T.textHeading }}>{c.name}</div>
                            <div className="text-[11px]" style={{ color: T.textMuted }}>{c.role} · MST: {c.tax_code}</div>
                          </div>
                        </div>
                      ))}
                      {rel.individuals.map((ind, i) => (
                        <div key={i} className="p-2.5 rounded-xl border flex items-start gap-2.5" style={{ borderColor: T.divider }}>
                          <span className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: T.blueBg, color: T.blue }}>
                            <Users className="w-3.5 h-3.5" />
                          </span>
                          <div className="min-w-0">
                            <div className="font-bold truncate" style={{ color: T.textHeading }}>{ind.name}</div>
                            <div className="text-[11px]" style={{ color: T.textMuted }}>{ind.relation}</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </SectionCard>

                  {/* Risk Snapshot: CIC / AML / Fraud (8 cols) */}
                  <SectionCard className="lg:col-span-8" title="Risk Snapshot (CIC · AML · Fraud)" bodyClassName="px-4 pb-4 pt-1">
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                      <div className="p-3 rounded-xl border space-y-2" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                        <div className="font-extrabold flex items-center gap-1.5" style={{ color: T.textHeading }}>
                          <ShieldCheck className="w-4 h-4" style={{ color: T.success }} /> CIC
                        </div>
                        <div>
                          <div className="text-[10px] uppercase font-bold" style={{ color: T.textMuted }}>Credit Score</div>
                          <div className="text-2xl font-extrabold tabular-nums" style={{ color: T.success }}>
                            {risk.cic?.score || 720}
                          </div>
                          <div className="text-[11px] font-bold" style={{ color: T.successDark }}>{risk.cic?.group}</div>
                        </div>
                        <div className="pt-1 border-t" style={{ borderColor: T.divider }}>
                          <div className="text-[10px]" style={{ color: T.textMuted }}>Dư nợ TCTD khác</div>
                          <div className="font-bold tabular-nums" style={{ color: T.textHeading }}>{fmtVnd(risk.cic?.other_bank_debt)}</div>
                        </div>
                      </div>

                      <div className="p-3 rounded-xl border space-y-2" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                        <div className="font-extrabold flex items-center gap-1.5" style={{ color: T.textHeading }}>
                          <ShieldCheck className="w-4 h-4" style={{ color: T.blue }} /> AML
                        </div>
                        {(risk.aml || []).map((r, i) => (
                          <div key={i} className="flex items-center justify-between gap-2 py-1 border-b last:border-b-0" style={{ borderColor: T.divider }}>
                            <span style={{ color: T.textMuted }}>{r.key}</span>
                            <span className="font-bold" style={{ color: r.tone === 'success' ? T.successDark : T.textHeading }}>{r.val}</span>
                          </div>
                        ))}
                      </div>

                      <div className="p-3 rounded-xl border space-y-2" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                        <div className="font-extrabold flex items-center gap-1.5" style={{ color: T.textHeading }}>
                          <ShieldAlert className="w-4 h-4" style={{ color: isSuppressed ? T.error : T.success }} /> Fraud & Bảo mật
                        </div>
                        {(risk.fraud || []).map((r, i) => (
                          <div key={i} className="flex items-center justify-between gap-2 py-1 border-b last:border-b-0" style={{ borderColor: T.divider }}>
                            <span style={{ color: T.textMuted }}>{r.key}</span>
                            <span
                              className="font-bold"
                              style={{
                                color: r.tone === 'error' ? T.errorDark : r.tone === 'warning' ? T.warning : T.successDark,
                              }}
                            >
                              {r.val}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </SectionCard>
                </div>
              )}

              {/* ================= TAB 2: AI ANALYSIS + RM COPILOT ================= */}
              {c360Tab === 'ai' && (
                <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
                  {/* Left AI Analytics Canvas (8 cols) */}
                  <div className="xl:col-span-8 space-y-4">
                    {/* Spending Analysis (3 Cards) */}
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                      {/* Donut: Chi tiêu theo danh mục */}
                      <SectionCard title="Chi tiêu theo danh mục" subtitle="6 tháng gần nhất" bodyClassName="px-3.5 pb-3.5 pt-1">
                        <div className="flex flex-col items-center gap-2">
                          <SvgDonut
                            data={spending.categories.map((c) => ({ name: c.name, value: c.percent, color: c.color }))}
                            centerLabel="TỔNG 6T"
                            centerValue={fmtVnd(spending.total_6m)}
                            size={112}
                            strokeWidth={18}
                          />
                          <div className="w-full space-y-1 text-[11px]">
                            {spending.categories.map((c) => (
                              <div key={c.name} className="flex items-center justify-between gap-1.5">
                                <span className="flex items-center gap-1.5 truncate">
                                  <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: c.color }} />
                                  <span className="truncate" style={{ color: T.textBody }}>{c.name}</span>
                                </span>
                                <span className="font-bold tabular-nums shrink-0" style={{ color: T.textHeading }}>{c.percent}%</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      </SectionCard>

                      {/* Bar Chart: Xu hướng chi tiêu theo tháng */}
                      <SectionCard title="Xu hướng chi tiêu" subtitle="Triệu VND / tháng" bodyClassName="px-3 pb-3 pt-1">
                        <div className="h-[205px]">
                          <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={spending.monthly_trend}>
                              <CartesianGrid strokeDasharray="3 3" stroke="#efe8dc" vertical={false} />
                              <XAxis dataKey="month" tick={{ fontSize: 10, fill: T.textMuted }} axisLine={false} tickLine={false} />
                              <YAxis tick={{ fontSize: 10, fill: T.textMuted }} axisLine={false} tickLine={false} width={30} />
                              <Tooltip formatter={(v) => [`${v} tr VND`, 'Chi tiêu']} contentStyle={{ borderRadius: 10, fontSize: 11 }} />
                              <Bar dataKey="value" fill={T.primary} radius={[5, 5, 0, 0]} maxBarSize={24} isAnimationActive={false} />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      </SectionCard>

                      {/* Top Merchants */}
                      <SectionCard title="Top nhà cung cấp" subtitle="Merchant nổi bật" bodyClassName="px-3.5 pb-3.5 pt-1 space-y-2">
                        {spending.top_merchants.map((m) => (
                          <div key={m.name} className="flex items-center gap-2 py-1 border-b last:border-b-0 text-xs" style={{ borderColor: T.divider }}>
                            <span
                              className="w-6 h-6 rounded-full flex items-center justify-center text-[9.5px] font-extrabold shrink-0"
                              style={{ backgroundColor: m.bg, color: m.color }}
                            >
                              {m.initials}
                            </span>
                            <span className="flex-1 truncate font-semibold" style={{ color: T.textHeading }}>{m.name}</span>
                            <span className="font-bold tabular-nums text-[11px]" style={{ color: T.textBody }}>{fmtVnd(m.amount)}</span>
                          </div>
                        ))}
                      </SectionCard>
                    </div>

                    {/* 4 AI Insight Cards */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                      {(customerDetail.ai_insights || []).map((ins, i) => (
                        <div key={i} className="bg-white rounded-2xl border p-3.5 flex flex-col justify-between" style={{ borderColor: T.cardBorder, borderTopWidth: 3, borderTopColor: ins.accent }}>
                          <div>
                            <div className="flex items-center justify-between gap-1 mb-1.5">
                              <span className="text-[9.5px] font-extrabold uppercase px-2 py-0.5 rounded-full" style={{ backgroundColor: `${ins.accent}1a`, color: ins.accent }}>
                                {ins.severity_label}
                              </span>
                            </div>
                            <div className="text-xs font-extrabold leading-snug" style={{ color: T.textHeading }}>{ins.title}</div>
                            <p className="text-[11px] mt-1 leading-relaxed" style={{ color: T.textMuted }}>{ins.desc}</p>
                          </div>
                          <div className="mt-3 pt-2 border-t flex items-center gap-2" style={{ borderColor: T.divider }}>
                            <span className="text-base font-extrabold tabular-nums" style={{ color: ins.accent }}>{ins.metric}</span>
                            <div className="flex-1">
                              <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: T.divider }}>
                                <div className="h-full rounded-full" style={{ width: `${ins.bar_width}%`, backgroundColor: ins.accent }} />
                              </div>
                              <div className="text-[9.5px] mt-0.5 font-bold uppercase" style={{ color: T.textLight }}>{ins.metric_label}</div>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>

                    {/* NBO Card (Full Drivers + Loyalty Perks) + 5-Step RM Care Roadmap */}
                    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                      {/* NBO Decision Card (7 cols) */}
                      <div
                        className="lg:col-span-7 bg-white rounded-2xl border p-4.5 space-y-3.5"
                        style={{ borderColor: T.cardBorder, borderTopWidth: 3, borderTopColor: isSuppressed ? T.error : T.primary }}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="w-7 h-7 rounded-lg flex items-center justify-center" style={{ backgroundColor: isSuppressed ? T.errorBg : T.warningBg, color: isSuppressed ? T.error : T.primaryDark }}>
                              {isSuppressed ? <ShieldAlert className="w-4 h-4" /> : <Sparkles className="w-4 h-4" />}
                            </span>
                            <span className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>
                              {isSuppressed ? 'Chặn bán hàng (Điều 11)' : 'Gợi ý sản phẩm phù hợp (NBO)'}
                            </span>
                          </div>
                          <span className="text-[10.5px] font-bold px-2.5 py-0.5 rounded-full border" style={{ backgroundColor: isSuppressed ? T.errorBg : T.warmBg, borderColor: T.cardBorder, color: isSuppressed ? T.errorDark : T.textSecondary }}>
                            Next Best Offer
                          </span>
                        </div>

                        <div className="flex items-start gap-4">
                          <div className="flex-1 min-w-0 space-y-2">
                            <div className="text-[15px] font-extrabold" style={{ color: isSuppressed ? T.errorDark : T.textHeading }}>
                              {isSuppressed ? 'TẠM DỪNG CHÀO BÁN SẢN PHẨM' : p.next_best_offer}
                            </div>
                            <p className="text-xs leading-relaxed" style={{ color: T.textBody }}>{p.rm_action_guidance}</p>

                            <div className="pt-1">
                              <div className="text-[11px] font-extrabold mb-1.5" style={{ color: T.textHeading }}>Lý do AI đề xuất</div>
                              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-[11px]" style={{ color: T.textBody }}>
                                {(customerDetail.nbo_drivers || []).map((d, i) => (
                                  <div key={i} className="flex items-start gap-1.5">
                                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0 mt-0.5" style={{ color: isSuppressed ? T.error : T.success }} />
                                    <span>{d}</span>
                                  </div>
                                ))}
                              </div>
                            </div>
                          </div>

                          <AiMatchRing
                            score={p.propensity_score || 0}
                            color={isSuppressed ? T.error : T.primaryDark}
                            trackColor={isSuppressed ? T.errorBg : T.warningBg}
                            label={isSuppressed ? 'BLOCKED' : 'AI MATCH'}
                          />
                        </div>

                        {/* Loyalty & Ưu đãi đi kèm */}
                        <div className="pt-3 border-t border-dashed" style={{ borderColor: T.cardBorder }}>
                          <div className="text-[11px] font-extrabold mb-2" style={{ color: T.textHeading }}>
                            Loyalty & Ưu đãi đi kèm (Quy định VietABank)
                          </div>
                          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                            {(customerDetail.loyalty_perks || []).map((lk, i) => (
                              <div key={i} className="p-2.5 rounded-xl border text-[11px]" style={{ backgroundColor: T.warmBg, borderColor: T.divider }}>
                                <div className="font-bold" style={{ color: T.textHeading }}>{lk.title}</div>
                                <div className="text-[10.5px] mt-0.5" style={{ color: T.textMuted }}>{lk.desc}</div>
                              </div>
                            ))}
                          </div>
                        </div>

                        {!isSuppressed ? (
                          <button
                            type="button"
                            onClick={() =>
                              onOpenLeadModal?.({
                                cif: p.cif,
                                full_name: p.full_name,
                                product_code: p.next_best_offer_code,
                                product_name: p.next_best_offer,
                                notes: p.rm_action_guidance,
                              })
                            }
                            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white cursor-pointer"
                            style={{ backgroundColor: T.primary }}
                          >
                            <PlusCircle className="w-4 h-4" /> Tạo Lead ngay
                          </button>
                        ) : (
                          <div className="inline-flex items-center gap-1.5 text-xs font-bold" style={{ color: T.errorDark }}>
                            <Lock className="w-3.5 h-3.5" /> Khóa tạo Lead · Sự cố {p.open_ticket_id}
                          </div>
                        )}
                      </div>

                      {/* Hành động cho RM — Lộ trình 5 bước (5 cols) */}
                      <div className="lg:col-span-5 bg-white rounded-2xl border p-4.5 flex flex-col justify-between" style={{ borderColor: T.cardBorder, borderTopWidth: 3, borderTopColor: T.primary }}>
                        <div>
                          <div className="flex items-center justify-between gap-2 mb-3">
                            <div>
                              <div className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>Hành động cho RM</div>
                              <div className="text-[11px]" style={{ color: T.textMuted }}>Lộ trình chăm sóc 5 bước do AI đề xuất</div>
                            </div>
                            <span className="px-2.5 py-0.5 rounded-full text-[10.5px] font-bold border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}>
                              5 bước
                            </span>
                          </div>

                          <div className="space-y-2.5">
                            {(customerDetail.care_steps || []).map((st, idx) => (
                              <div key={idx} className="flex items-start gap-2.5 text-xs">
                                <span
                                  className="w-5.5 h-5.5 rounded-full flex items-center justify-center text-[10.5px] font-extrabold text-white shrink-0 mt-0.5"
                                  style={{ backgroundColor: st.tone === 'urgent' ? T.error : st.tone === 'primary' ? T.primary : T.textMuted }}
                                >
                                  {idx + 1}
                                </span>
                                <div className="min-w-0 flex-1">
                                  <div className="font-semibold leading-snug" style={{ color: T.textBody }}>{st.title}</div>
                                  <span
                                    className="inline-block mt-1 px-2 py-0.5 rounded-full text-[9.5px] font-bold"
                                    style={{
                                      backgroundColor: st.tone === 'urgent' ? T.errorBg : st.tone === 'primary' ? T.warningBg : T.divider,
                                      color: st.tone === 'urgent' ? T.errorDark : st.tone === 'primary' ? T.primaryDark : T.textSecondary,
                                    }}
                                  >
                                    {st.timing}
                                  </span>
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>

                        <button
                          type="button"
                          disabled={creatingPlan}
                          onClick={handleCreateCarePlan}
                          className="mt-4 w-full py-2.5 rounded-xl text-xs font-bold text-white flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                          style={{ backgroundColor: T.primary }}
                        >
                          <Calendar className="w-3.5 h-3.5" />
                          {creatingPlan ? 'Đang lưu kế hoạch...' : 'Tạo kế hoạch chăm sóc'}
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Right Sticky Panel: RM Copilot (4 cols) */}
                  <div className="xl:col-span-4 sticky top-0">
                    <RmCopilotPanel
                      key={selectedCif}
                      cif={selectedCif}
                      username={username}
                      status={status}
                      disabled={!!detailError}
                      onOpenLeadModal={onOpenLeadModal}
                      onOpenPdfPage={onOpenPdfPage}
                      heightClass="h-[calc(100vh-145px)]"
                    />
                  </div>
                </div>
              )}

              {/* ================= TAB 3: SMART NOTE (EMBEDDED) ================= */}
              {c360Tab === 'note' && (
                <SmartNoteWorkspace
                  username={username}
                  lockedCustomer={p}
                  showToast={showToast}
                  onSaved={() => onRefreshCustomer?.()}
                />
              )}

              {/* ================= TAB 4: CUSTOMER TIMELINE ================= */}
              {c360Tab === 'timeline' && (
                <SectionCard
                  title="Customer Timeline"
                  subtitle={`${filteredTimeline.length} sự kiện tương tác, Smart Note, đề xuất NBO & Lead`}
                  action={
                    <div className="flex items-center gap-2">
                      <select
                        value={timelineType}
                        onChange={(e) => setTimelineType(e.target.value)}
                        className="text-xs px-3 py-1.5 rounded-xl border bg-white font-semibold"
                        style={{ borderColor: T.cardBorder }}
                      >
                        <option value="all">Tất cả loại sự kiện</option>
                        <option value="Sự cố / CSKH">Sự cố / CSKH</option>
                        <option value="Smart Note AI">Smart Note AI</option>
                        <option value="Tương tác RM">Tương tác RM</option>
                        <option value="Đề xuất NBO">Đề xuất NBO</option>
                        <option value="Lead CRM">Lead CRM</option>
                      </select>
                      <button
                        type="button"
                        onClick={() => onRefreshCustomer?.()}
                        className="p-2 rounded-lg border bg-white hover:bg-[#faf7f1] cursor-pointer"
                        style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                      >
                        <RefreshCw className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  }
                  bodyClassName="px-5 pb-5 pt-2"
                >
                  <div className="space-y-3">
                    {filteredTimeline.map((ev, idx) => {
                      const isLast = idx === filteredTimeline.length - 1
                      const isErr = ev.type === 'Sự cố / CSKH' || ev.status.includes('Điều 11')
                      const parsed = parseInteractionNote(ev.desc)
                      const iconBg = isErr ? T.errorBg : ev.type === 'Smart Note AI' ? T.purpleBg : ev.type === 'Lead CRM' ? T.successBg : T.warningBg
                      const iconFg = isErr ? T.error : ev.type === 'Smart Note AI' ? T.purple : ev.type === 'Lead CRM' ? T.successDark : T.primaryDark
                      return (
                        <div key={ev.id} className="flex gap-4">
                          {/* Date Column */}
                          <div className="w-16 shrink-0 text-center pt-1">
                            <div className="text-[20px] font-extrabold leading-none tabular-nums" style={{ color: T.textHeading }}>
                              {ev.day}
                            </div>
                            <div className="text-[10px] font-bold uppercase mt-1" style={{ color: T.textMuted }}>
                              Th{ev.month}/{String(ev.year).slice(2)}
                            </div>
                            <div className="text-[10.5px] font-mono mt-0.5" style={{ color: T.textLight }}>
                              {ev.time}
                            </div>
                          </div>

                          {/* Vertical Line + Icon */}
                          <div className="flex flex-col items-center shrink-0">
                            <div className="w-9 h-9 rounded-xl flex items-center justify-center" style={{ backgroundColor: iconBg, color: iconFg }}>
                              {isErr ? <ShieldAlert className="w-4 h-4" /> : ev.type === 'Smart Note AI' ? <Sparkles className="w-4 h-4" /> : <Activity className="w-4 h-4" />}
                            </div>
                            {!isLast && <div className="w-0.5 flex-1 my-1.5 rounded-full" style={{ backgroundColor: T.divider }} />}
                          </div>

                          {/* Event Card */}
                          <div
                            className="flex-1 p-3.5 rounded-xl border text-xs mb-1"
                            style={{
                              backgroundColor: isErr ? T.errorBg : T.deepWarmBg,
                              borderColor: isErr ? '#efc2b7' : T.divider,
                            }}
                          >
                            <div className="flex items-center justify-between gap-2 flex-wrap mb-1.5">
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="px-2 py-0.5 rounded-md text-[10.5px] font-bold" style={{ backgroundColor: iconBg, color: iconFg }}>
                                  {ev.type}
                                </span>
                                <span className="font-extrabold" style={{ color: T.textHeading }}>
                                  {ev.title}
                                </span>
                              </div>
                              <span
                                className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-white border"
                                style={{ borderColor: T.cardBorder, color: isErr ? T.errorDark : T.successDark }}
                              >
                                {ev.status} · {ev.channel}
                              </span>
                            </div>
                            {parsed.badges.length > 0 && (
                              <div className="flex flex-wrap gap-1 mb-1.5">
                                {parsed.badges.map((b, bi) => (
                                  <span key={bi} className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-white border" style={{ borderColor: T.cardBorder, color: b.tone === 'error' ? T.errorDark : T.textSecondary }}>
                                    {b.label}
                                  </span>
                                ))}
                              </div>
                            )}
                            <p className="leading-relaxed" style={{ color: T.textBody }}>
                              {parsed.text || ev.desc}
                            </p>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </SectionCard>
              )}
            </>
          )
        })()}
    </div>
  )
}
