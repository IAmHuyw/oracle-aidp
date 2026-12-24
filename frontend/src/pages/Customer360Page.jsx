import React, { useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Building2,
  Calendar,
  CalendarClock,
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
  ThumbsDown,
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
import { api } from '../lib/api'
import { fmtDate, humanizeBankingText } from '../lib/format'
import VabSelect from '../components/VabSelect'
import { Modal } from '../components/OverlayPrimitives'
import RecommendationFeedbackModal from '../components/RecommendationFeedbackModal'
import { Customer360Skeleton, PaginationBar } from '../components/StatePrimitives'
import {
  AiMatchRing,
  avatarColor,
  CARD_STATUS_LABELS,
  fmtVnd,
  getInitials,
  NBA_LABELS,
  PageTabs,
  parseInteractionNote,
  SectionCard,
  SegmentPill,
  SvgDonut,
  seriesColor,
  T,
} from '../lib/theme'
import SmartNoteWorkspace from './SmartNotePage'

export default function Customer360View({
  username,
  status,
  selectedCif,
  customerDetail,
  detailError,
  onRetryDetail,
  visibleCustomers = [],
  canCreateLead = true,
  canCreateSmartNote = true,
  canCloseIncident = false,
  onSelectCif,
  onOpenLeadModal,
  onOpenPdfPage,
  onAskAiForCustomer,
  onOpenSmartNoteFor,
  onRefreshCustomer,
  showToast,
}) {
  const [c360Tab, setC360Tab] = useState('overview') // overview | ai | risk | timeline
  const [prodFilter, setProdFilter] = useState('all')
  const [prodPage, setProdPage] = useState(1)
  const [prodPageSize, setProdPageSize] = useState(6)
  const [timelineType, setTimelineType] = useState('all')
  const [timelinePage, setTimelinePage] = useState(1)
  const [timelinePageSize, setTimelinePageSize] = useState(8)
  const [creatingPlan, setCreatingPlan] = useState(false)
  const [savedPlanCifs, setSavedPlanCifs] = useState({})
  const [activeCall, setActiveCall] = useState(null)
  const [feedbackTarget, setFeedbackTarget] = useState(null)
  const [showCloseIncident, setShowCloseIncident] = useState(false)
  const [resolutionNote, setResolutionNote] = useState('')
  const [skipCooling, setSkipCooling] = useState(false)
  const [skipCoolingReason, setSkipCoolingReason] = useState('')
  const [closingIncident, setClosingIncident] = useState(false)

  const closeIncidentDialog = () => {
    setShowCloseIncident(false)
    setResolutionNote('')
    setSkipCooling(false)
    setSkipCoolingReason('')
  }

  const handleCloseIncident = async () => {
    if (!customerDetail?.profile || !resolutionNote.trim()) {
      showToast?.('Vui lòng nhập kết quả xử lý sự cố.', 'error')
      return
    }
    if (skipCooling && !skipCoolingReason.trim()) {
      showToast?.('Vui lòng nhập lý do bỏ qua 48 giờ chờ.', 'error')
      return
    }
    setClosingIncident(true)
    try {
      const p = customerDetail.profile
      await api.closeIncident(String(p.cif), {
        ticket_id: p.open_ticket_id || '',
        // The bypass reason goes first so that it is kept in the audit log
        resolution_note: skipCooling
          ? `Bỏ qua 48 giờ chờ: ${skipCoolingReason.trim()}. ${resolutionNote.trim()}`
          : resolutionNote.trim(),
        cooling_off_passed: skipCooling,
        username,
      })
      showToast?.(
        skipCooling
          ? `Đã đóng phiếu ${p.open_ticket_id || ''} & mở lại tư vấn cho ${p.full_name}`
          : `Đã đóng phiếu ${p.open_ticket_id || ''} — tư vấn mở lại sau 48 giờ`,
      )
      closeIncidentDialog()
      await onRefreshCustomer?.()
    } catch (err) {
      showToast?.(err.message || 'Không thể đóng phiếu sự cố', 'error')
    } finally {
      setClosingIncident(false)
    }
  }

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
      setSavedPlanCifs((prev) => ({ ...prev, [String(p.cif)]: true }))
      showToast?.(`Đã lưu kế hoạch 5 bước cho ${p.full_name} vào Lịch sử`)
      await onRefreshCustomer?.()
      setC360Tab('timeline')
    } catch (err) {
      showToast?.(err.message, 'error')
    } finally {
      setCreatingPlan(false)
    }
  }

  return (
    <div className="space-y-4 fade-up">
      {/* Customer Selector & Ask AI Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <VabSelect
            value={String(selectedCif || '')}
            onChange={onSelectCif}
            searchable
            searchPlaceholder="Tìm theo tên, mã CIF, phân khúc..."
            icon={User}
            menuMinWidth={320}
            menuMaxWidth={380}
            className="w-[290px] sm:w-[330px]"
            options={
              visibleCustomers.length > 0
                ? visibleCustomers.slice(0, 100).map((c) => ({
                    value: String(c.cif),
                    label: c.full_name,
                    displayLabel: `CIF ${c.cif} · ${c.full_name}`,
                    sublabel: `CIF ${c.cif} · ${c.branch_id}${c.rm_name ? ` · ${c.rm_name}` : ''}`,
                    badge: c.segment,
                    searchText: `${c.cif} ${c.full_name} ${c.segment} ${c.branch_id}`,
                  }))
                : [{ value: String(selectedCif || ''), label: `CIF ${selectedCif}` }]
            }
          />
        </div>

        {customerDetail?.profile && (
          <div className="flex items-center gap-2 flex-wrap">
            {canCreateSmartNote && onOpenSmartNoteFor && (
              <button
                type="button"
                onClick={() => onOpenSmartNoteFor(customerDetail.profile)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold border bg-white hover:bg-[#f5f8fd] transition cursor-pointer"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              >
                <FileEdit className="w-3.5 h-3.5" style={{ color: T.primary }} />
                Ghi Smart Note
              </button>
            )}
            {onAskAiForCustomer && (
              <button
                type="button"
                onClick={() => onAskAiForCustomer(customerDetail.profile)}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-extrabold text-white shadow-xs hover:opacity-95 transition cursor-pointer"
                style={{ backgroundColor: T.primary }}
              >
                <Sparkles className="w-3.5 h-3.5" />
                Hỏi AI về hồ sơ này
              </button>
            )}
          </div>
        )}
      </div>

      {/* 403 RLS Forbidden Alert */}
      {detailError && (
        <div
          role="alert"
          className="rounded-2xl border p-5 space-y-2"
          style={{
            backgroundColor: T.errorBg,
            borderColor: '#e8b4a6',
            borderTopWidth: 3,
            borderTopColor: T.error,
          }}
        >
          <div className="flex items-center gap-2 font-bold text-[14.5px]" style={{ color: T.errorDark }}>
            <ShieldAlert className="w-5 h-5" />
            {detailError.status === 403
              ? 'Không có quyền truy cập hồ sơ này'
              : detailError.status === 404
                ? 'Không tìm thấy khách hàng'
                : 'Không tải được hồ sơ khách hàng'}
          </div>
          <p className="text-[13px] leading-relaxed" style={{ color: T.errorDark }}>
            {detailError.message}
          </p>
          {detailError.status !== 403 && detailError.status !== 404 && (
            <button
              type="button"
              onClick={onRetryDetail}
              className="px-3 py-1.5 rounded-lg border text-[13px] font-semibold cursor-pointer"
              style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textHeading }}
            >
              Thử lại
            </button>
          )}
        </div>
      )}

      {!customerDetail && !detailError && <Customer360Skeleton />}

      {customerDetail &&
        (() => {
          const p = customerDetail.profile
          const isSuppressed = p.sales_suppressed === 1
          const ps = customerDetail.portfolio_summary || {}
          const recon = customerDetail.reconciliation || null
          const prof = customerDetail.profitability || {}
          const spending = customerDetail.spending || { categories: [], monthly_trend: [], top_merchants: [] }
          const risk = customerDetail.risk_snapshot || { cic: {}, aml: [], fraud: [] }
          const amlStatus = risk.aml?.find((entry) => entry.key === 'Trạng thái AML')
          const kycReview = risk.aml?.find((entry) => entry.key === 'Rà soát KYC gần nhất')
          const rel = customerDetail.relationships || { companies: [], individuals: [] }
          const products = customerDetail.unified_products || []
          const filteredProducts = prodFilter === 'all' ? products : products.filter((x) => x.category === prodFilter)
          const safeProdPage = Math.min(prodPage, Math.max(1, Math.ceil(filteredProducts.length / prodPageSize)))
          const pagedProducts = filteredProducts.slice((safeProdPage - 1) * prodPageSize, safeProdPage * prodPageSize)
          const timeline = customerDetail.timeline || []
          const filteredTimeline = timelineType === 'all' ? timeline : timeline.filter((t) => t.type === timelineType)
          const safeTimelinePage = Math.min(timelinePage, Math.max(1, Math.ceil(filteredTimeline.length / timelinePageSize)))
          const pagedTimeline = filteredTimeline.slice((safeTimelinePage - 1) * timelinePageSize, safeTimelinePage * timelinePageSize)

          return (
            <>
              {/* FULL TEMPLATE IDENTITY HEADER — flattened (no nested bordered boxes) */}
              <div className="bg-white rounded-xl border p-5" style={{ borderColor: T.cardBorder }}>
                <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-center">
                  {/* Identity & Contact (6 cols) */}
                  <div className="xl:col-span-6 flex items-start gap-3.5 min-w-0">
                    <div
                      className="w-12 h-12 rounded-full flex items-center justify-center text-[15px] font-bold text-white shrink-0"
                      style={{ backgroundColor: avatarColor(p.full_name) }}
                    >
                      {getInitials(p.full_name)}
                    </div>
                    <div className="min-w-0 flex-1 space-y-1.5">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h2 className="text-[18px] font-bold tracking-tight" style={{ color: T.textHeading }}>
                          {p.full_name}
                        </h2>
                        <span className="text-[12.5px] tabular-nums font-semibold px-2 py-0.5 rounded-md" style={{ backgroundColor: T.warmBg, color: T.textSecondary }}>
                          CIF {p.cif}
                        </span>
                        <SegmentPill segment={p.segment} />
                        {p.pii_masked && (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[12px] font-semibold" style={{ backgroundColor: T.warningBg, color: T.warning }}>
                            <Lock className="w-3 h-3" /> Đã ẩn thông tin nhạy cảm
                          </span>
                        )}
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1 text-[13px]" style={{ color: T.textSecondary }}>
                        <span className="inline-flex items-center gap-1.5 truncate tabular-nums">
                          <Calendar className="w-3.5 h-3.5 shrink-0" style={{ color: T.textLight }} />
                          Ngày sinh: <strong style={{ color: T.textBody }}>{fmtDate(p.dob)}</strong> ({p.age || '—'} tuổi)
                        </span>
                        <span className="inline-flex items-center gap-1.5 truncate tabular-nums">
                          <UserCheck className="w-3.5 h-3.5 shrink-0" style={{ color: T.textLight }} />
                          CCCD: <strong style={{ color: T.textBody }}>{p.id_card}</strong>
                        </span>
                        <span className="inline-flex items-center gap-1.5 truncate tabular-nums">
                          <Phone className="w-3.5 h-3.5 shrink-0" style={{ color: T.textLight }} />
                          <span>{p.phone}</span>
                          {canCreateSmartNote && (
                            <button
                              type="button"
                              onClick={() =>
                                setActiveCall({
                                  cif: p.cif,
                                  full_name: p.full_name,
                                  masked: Boolean(p.pii_masked),
                                  startedAt: new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }),
                                })
                              }
                              className="ml-1 inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[12px] font-semibold border transition hover:opacity-90 cursor-pointer"
                              style={{ backgroundColor: T.successBg, borderColor: '#b8e4cf', color: T.successDark }}
                              title="Gọi qua tổng đài nội bộ"
                            >
                              <Phone className="w-2.5 h-2.5" /> Gọi
                            </button>
                          )}
                        </span>
                        <span className="inline-flex items-center gap-1.5 truncate" title={p.email || ''}>
                          <Mail className="w-3.5 h-3.5 shrink-0" style={{ color: T.textLight }} />
                          <span className="truncate">{p.email || '—'}</span>
                        </span>
                        <span className="inline-flex items-center gap-1.5 sm:col-span-2 truncate">
                          <MapPin className="w-3.5 h-3.5 shrink-0" style={{ color: T.textLight }} />
                          <span className="truncate">{p.address || p.branch_name}</span>
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Governance Attributes: clean soft surface strip without 4 nested bordered tiles (3 cols) */}
                  <div className="xl:col-span-3 grid grid-cols-2 gap-x-4 gap-y-2.5 px-4 py-3 rounded-xl" style={{ backgroundColor: T.warmBg }}>
                    {[
                      { label: 'Rà soát KYC', value: fmtDate(kycReview?.val) },
                      { label: 'Phân khúc', value: p.segment },
                      { label: 'Trạng thái AML', value: humanizeBankingText(amlStatus?.val || '—'), tone: amlStatus?.tone },
                      { label: 'Xếp hạng TD', value: p.credit_rating ? `Hạng ${p.credit_rating}` : '—' },
                    ].map((b) => (
                      <div key={b.label} className="min-w-0">
                        <div className="text-[12px] font-medium whitespace-nowrap" style={{ color: T.textMuted }}>
                          {b.label}
                        </div>
                        <div className="text-[13px] font-semibold flex items-center gap-1 mt-0.5 whitespace-nowrap" style={{ color: T.textHeading }}>
                          {b.tone === 'success' && <CheckCircle2 className="w-3.5 h-3.5 shrink-0" style={{ color: T.success }} />}
                          <span className="truncate" style={{ color: b.tone === 'error' ? T.errorDark : b.tone === 'warning' ? T.warning : T.textHeading }}>
                            {b.value}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* RM Phụ Trách Block (3 cols) */}
                  <div className="xl:col-span-3 px-4 py-3 rounded-xl space-y-1 text-[13px]" style={{ backgroundColor: T.warmBg }}>
                    <div className="text-[12px] font-semibold" style={{ color: T.primaryDark }}>
                      RM phụ trách
                    </div>
                    <div className="font-bold truncate" style={{ color: T.textHeading }}>
                      {p.rm_name}
                    </div>
                    <div className="text-[12.5px] truncate" style={{ color: T.textSecondary }}>
                      {p.branch_id} · {p.branch_name}
                    </div>
                    <div className="text-[12.5px] font-semibold tabular-nums" style={{ color: T.successDark }}>
                      Tổng AUM: {fmtVnd(p.total_assets)}
                    </div>
                  </div>
                </div>
              </div>

              {/* Live Click-to-Call Banner */}
              {activeCall && String(activeCall.cif) === String(p.cif) && (
                <div
                  className="rounded-xl border px-4 py-2.5 flex items-center justify-between gap-3 flex-wrap fade-up"
                  style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
                >
                  <div className="flex items-center gap-2.5 text-[13px]">
                    <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: T.success }} />
                    <span className="font-bold" style={{ color: T.successDark }}>
                      Đang gọi tổng đài · {activeCall.full_name} (CIF {activeCall.cif})
                    </span>
                    <span className="text-[12.5px]" style={{ color: T.textSecondary }}>
                      {activeCall.masked ? 'Chế độ bảo mật số · ' : ''}Bắt đầu lúc {activeCall.startedAt}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setActiveCall(null)
                        if (onOpenSmartNoteFor) {
                          onOpenSmartNoteFor(p)
                        } else {
                          setC360Tab('timeline')
                        }
                        showToast?.('Đã kết thúc cuộc gọi — mời ghi nhận Smart Note')
                      }}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[12.5px] font-semibold text-white cursor-pointer"
                      style={{ backgroundColor: T.primary }}
                    >
                      <FileEdit className="w-3.5 h-3.5" /> Kết thúc & Ghi Smart Note
                    </button>
                    <button
                      type="button"
                      onClick={() => setActiveCall(null)}
                      className="px-2.5 py-1.5 rounded-lg border text-[12.5px] font-semibold bg-white cursor-pointer"
                      style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                    >
                      Tắt máy
                    </button>
                  </div>
                </div>
              )}

              {/* Unified Underline Page Tabs */}
              <PageTabs
                tabs={[
                  { key: 'overview', label: 'Tổng quan', icon: User },
                  { key: 'ai', label: 'Phân tích AI & NBO', icon: Sparkles },
                  { key: 'risk', label: 'Chi tiêu & Rủi ro', icon: ShieldCheck },
                  { key: 'timeline', label: 'Lịch sử', icon: Clock, count: timeline.length },
                ]}
                activeKey={c360Tab}
                onChange={setC360Tab}
              />

              {/* ================= TAB 1: CUSTOMER OVERVIEW ================= */}
              {c360Tab === 'overview' && (
                <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
                  {/* Portfolio Summary (8 cols) — flattened with hairline dividers instead of 9 nested cards */}
                  <SectionCard className="xl:col-span-8" title="Tổng quan tài sản" bodyClassName="px-5 pb-5 pt-2 space-y-4">
                    <div
                      className="grid grid-cols-1 sm:grid-cols-2 divide-y sm:divide-y-0 sm:divide-x rounded-xl"
                      style={{ backgroundColor: T.warmBg, borderColor: T.divider }}
                    >
                      <div className="px-4 py-3.5">
                        <div className="text-[12.5px] font-medium" style={{ color: T.textMuted }}>
                          Tổng giá trị danh mục
                        </div>
                        <div className="text-[24px] font-bold tabular-nums mt-1 leading-tight" style={{ color: T.textHeading }}>
                          {fmtVnd(ps.total_value)}
                        </div>
                        <div className="flex items-center gap-1.5 mt-1.5 text-[12.5px]">
                          <span className="font-semibold tabular-nums" style={{ color: T.successDark }}>
                            {String(ps.total_delta || '—').replace('.', ',')}
                          </span>
                          <span style={{ color: T.textMuted }}>tăng trưởng 30 ngày</span>
                        </div>
                      </div>

                      <div className="px-4 py-3.5" style={{ borderColor: T.divider }}>
                        <div className="text-[12.5px] font-medium" style={{ color: T.textMuted }}>
                          CASA (không kỳ hạn)
                        </div>
                        <div className="text-[24px] font-bold tabular-nums mt-1 leading-tight" style={{ color: T.textHeading }}>
                          {fmtVnd(ps.casa_value)}
                        </div>
                        <div className="flex items-center gap-1.5 mt-1.5 text-[12.5px]">
                          <span
                            className="font-semibold tabular-nums"
                            style={{
                              color: !ps.casa_delta ? T.textSecondary : ps.casa_trend_up ? T.successDark : T.errorDark,
                            }}
                          >
                            {String(ps.casa_delta || '—').replace('.', ',')}
                          </span>
                          <span style={{ color: T.textMuted }}>so với 30 ngày trước</span>
                        </div>
                      </div>
                    </div>

                    {/* CRM <-> Core Banking Reconciliation Strip */}
                    {recon && (
                      <div
                        className="rounded-lg px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-[13px]"
                        style={{ backgroundColor: recon.matched ? T.warmBg : T.warningBg }}
                      >
                        <div className="flex items-center gap-2">
                          <span
                            className="w-2 h-2 rounded-full shrink-0"
                            style={{ backgroundColor: recon.matched ? T.success : T.warning }}
                          />
                          <span className="font-semibold" style={{ color: T.textHeading }}>
                            Đối chiếu CRM & Core Banking:
                          </span>
                          <span
                            className="font-semibold"
                            style={{ color: recon.matched ? T.successDark : T.warning }}
                          >
                            {recon.matched ? 'Khớp số liệu' : 'Có chênh lệch'}
                          </span>
                        </div>
                        <div className="flex items-center gap-4 tabular-nums text-[13px]">
                          <span style={{ color: T.textSecondary }}>
                            CRM: <strong style={{ color: T.textHeading }}>{fmtVnd(recon.crm_balance)}</strong>
                          </span>
                          <span style={{ color: T.textSecondary }}>
                            Core: <strong style={{ color: T.textHeading }}>{fmtVnd(recon.core_balance)}</strong>
                          </span>
                        </div>
                      </div>
                    )}

                    <div
                      className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 divide-y sm:divide-y-0 sm:divide-x pt-1"
                      style={{ borderTop: `1px solid ${T.divider}`, borderColor: T.divider }}
                    >
                      {[
                        { label: 'Tiền gửi', val: fmtVnd(ps.deposit_value), sub: String(ps.deposit_delta || '').replace('.', ',') },
                        { label: 'Cho vay', val: fmtVnd(ps.loan_value), sub: `${ps.loan_count || 0} HĐ vay` },
                        { label: 'Dư nợ thẻ', val: fmtVnd(ps.card_outstanding), sub: `${ps.card_count || 0} thẻ` },
                        { label: 'Bảo hiểm', val: fmtVnd(ps.insurance_value), sub: ps.insurance_value > 0 ? 'Đang hiệu lực' : 'Chưa tham gia' },
                        { label: 'Đầu tư', val: fmtVnd(ps.investment_value), sub: ps.investment_value > 0 ? 'Quỹ mở' : 'Cơ hội mở mới' },
                      ].map((m, idx) => (
                        <div key={m.label} className={`py-2.5 ${idx > 0 ? 'sm:pl-3.5' : ''} pr-3 space-y-0.5`} style={{ borderColor: T.divider }}>
                          <div className="text-[12px] font-medium truncate" style={{ color: T.textMuted }}>{m.label}</div>
                          <div className="text-[15px] font-bold tabular-nums truncate" style={{ color: T.textHeading }}>{m.val}</div>
                          <div className="text-[12px] truncate" style={{ color: T.textSecondary }}>{m.sub}</div>
                        </div>
                      ))}
                    </div>
                  </SectionCard>

                  {/* Customer Profitability TOI / NII / NFI (4 cols) */}
                  <SectionCard
                    className="xl:col-span-4"
                    title="Hiệu quả sinh lời"
                    action={<span className="text-[12px] font-medium" style={{ color: T.textMuted }}>{prof.unit || 'triệu VND'}</span>}
                    bodyClassName="px-5 pb-4 pt-1"
                  >
                    <div className="overflow-x-auto">
                      <table className="w-full text-[13px] text-right border-collapse">
                        <thead>
                          <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                            <th className="py-2 text-left lbl">Chỉ tiêu</th>
                            <th className="py-2 px-1.5 lbl">Tháng</th>
                            <th className="py-2 px-1.5 lbl">Lũy kế</th>
                            <th className="py-2 px-1.5 lbl">Năm trước</th>
                            <th className="py-2 pl-1.5 lbl">TB năm</th>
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
                                <div className="font-bold" style={{ color: T.textHeading }}>{row.key}</div>
                                <div className="text-[12px]" style={{ color: T.textMuted }}>{row.name}</div>
                              </td>
                              <td className="py-2.5 px-1.5 font-semibold tabular-nums" style={{ color: T.primaryDark }}>{row.data.cm != null ? String(row.data.cm).replace('.', ',') : '—'}</td>
                              <td className="py-2.5 px-1.5 font-semibold tabular-nums" style={{ color: T.textHeading }}>{row.data.ytd != null ? String(row.data.ytd).replace('.', ',') : '—'}</td>
                              <td className="py-2.5 px-1.5 tabular-nums" style={{ color: T.textSecondary }}>{row.data.py != null ? String(row.data.py).replace('.', ',') : '—'}</td>
                              <td className="py-2.5 pl-1.5 tabular-nums font-medium" style={{ color: T.textBody }}>{row.data.avg_ytd != null ? String(row.data.avg_ytd).replace('.', ',') : '—'}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </SectionCard>

                  {/* Sản phẩm đang nắm giữ (12 cols) */}
                  <SectionCard
                    className="xl:col-span-12"
                    title={`Sản phẩm đang nắm giữ (${products.length})`}
                    action={
                      <div className="flex flex-wrap gap-1">
                        {[
                          { key: 'all', label: 'Tất cả' },
                          { key: 'deposit', label: 'Tiền gửi' },
                          { key: 'loan', label: 'Vay' },
                          { key: 'card', label: 'Thẻ' },
                          { key: 'insurance', label: 'Bảo hiểm' },
                          { key: 'investment', label: 'Đầu tư' },
                        ].map((f) => (
                          <button
                            key={f.key}
                            type="button"
                            onClick={() => {
                              setProdFilter(f.key)
                              setProdPage(1)
                            }}
                            className="px-2.5 py-1 rounded-md text-[12.5px] font-semibold cursor-pointer transition"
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
                    bodyClassName="px-5 pb-5 pt-2"
                  >
                    <div className="overflow-x-auto">
                      <table className="w-full text-[13.5px] text-left border-collapse">
                        <thead>
                          <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                            <th className="py-2.5 pr-3 lbl">Sản phẩm</th>
                            <th className="py-2.5 px-3 lbl">Số TK / HĐ</th>
                            <th className="py-2.5 px-3 lbl text-right">Số dư</th>
                            <th className="py-2.5 px-3 lbl">Ngày mở</th>
                            <th className="py-2.5 pl-3 lbl text-right">Trạng thái</th>
                          </tr>
                        </thead>
                        <tbody>
                          {filteredProducts.length === 0 ? (
                            <tr>
                              <td colSpan={5} className="py-6 text-center text-[13px]" style={{ color: T.textMuted }}>
                                Không có sản phẩm trong nhóm này
                              </td>
                            </tr>
                          ) : (
                            pagedProducts.map((pr, idx) => {
                              const bad = String(pr.status || '').toUpperCase() !== 'ACTIVE'
                              return (
                                <tr key={`${pr.code}-${idx}`} style={{ borderBottom: `1px solid ${T.divider}` }}>
                                  <td className="py-3 pr-3 font-semibold" style={{ color: T.textHeading }}>
                                    {pr.name}
                                    <span className="ml-2 text-[12px] font-medium px-2 py-0.5 rounded-md" style={{ backgroundColor: T.warmBg, color: T.textMuted }}>
                                      {pr.category_label}
                                    </span>
                                  </td>
                                  <td className="py-3 px-3 tabular-nums text-[13px] whitespace-nowrap" style={{ color: T.textSecondary }}>{pr.code}</td>
                                  <td className="py-3 px-3 text-right font-bold tabular-nums whitespace-nowrap" style={{ color: T.textHeading }}>
                                    {fmtVnd(pr.balance)}
                                  </td>
                                  <td className="py-3 px-3 text-[13px] tabular-nums whitespace-nowrap" style={{ color: T.textMuted }}>{fmtDate(pr.open_date)}</td>
                                  <td className="py-3 pl-3 text-right whitespace-nowrap">
                                    {bad ? (
                                      <span
                                        className="px-2.5 py-0.5 rounded-md text-[12px] font-semibold"
                                        style={{ backgroundColor: T.errorBg, color: T.errorDark }}
                                      >
                                        {CARD_STATUS_LABELS[pr.status] || pr.status}
                                      </span>
                                    ) : (
                                      <span className="vab-status-dot ok">
                                        {CARD_STATUS_LABELS[pr.status] || pr.status}
                                      </span>
                                    )}
                                  </td>
                                </tr>
                              )
                            })
                          )}
                        </tbody>
                      </table>
                    </div>
                    {filteredProducts.length > prodPageSize && (
                      <PaginationBar
                        page={safeProdPage}
                        pageSize={prodPageSize}
                        total={filteredProducts.length}
                        onPageChange={setProdPage}
                        onPageSizeChange={setProdPageSize}
                        pageSizeOptions={[6, 10, 20]}
                        itemLabel="sản phẩm"
                        className="px-0 pt-3 pb-0 mt-2"
                      />
                    )}
                  </SectionCard>

                  {/* Hoạt động gần đây (7 cols) */}
                  <SectionCard
                    className="xl:col-span-7"
                    title="Hoạt động gần đây"
                    action={
                      <button
                        type="button"
                        onClick={() => setC360Tab('timeline')}
                        className="text-[12.5px] font-semibold cursor-pointer hover:underline"
                        style={{ color: T.primaryDark }}
                      >
                        Xem toàn bộ →
                      </button>
                    }
                    bodyClassName="px-5 pb-4 pt-1 divide-y"
                  >
                    {timeline.slice(0, 4).map((ev) => (
                      <div key={ev.id} className="py-3 first:pt-2 last:pb-1 text-[13px]" style={{ borderColor: T.divider }}>
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold truncate" style={{ color: T.textHeading }}>{ev.title}</span>
                          <span className="text-[12.5px] tabular-nums shrink-0" style={{ color: T.textMuted }}>{fmtDate(ev.sort_date)}</span>
                        </div>
                        <p className="text-[13px] mt-1 line-clamp-2 leading-relaxed" style={{ color: T.textSecondary }}>
                          {parseInteractionNote(ev.desc).text || ev.desc}
                        </p>
                      </div>
                    ))}
                  </SectionCard>

                  {/* Customer Signals (5 cols) — aligned to content height so no 260px panel-void */}
                  <SectionCard className="xl:col-span-5" title="Tín hiệu nổi bật" bodyClassName="px-5 pb-4 pt-1 divide-y">
                    {(customerDetail.signals || []).map((s, idx) => {
                      const col = s.level === 'High' ? { bg: T.errorBg, fg: T.errorDark } : s.level === 'Medium' ? { bg: T.warningBg, fg: T.warning } : { bg: T.successBg, fg: T.successDark }
                      const lvlVn = s.level === 'High' ? 'Mức cao' : s.level === 'Medium' ? 'Trung bình' : 'Thấp'
                      const cleanTitle = String(s.title || '').replace(/Điều\s+11/g, 'Điều\u00A011')
                      return (
                        <div key={idx} className="flex items-start gap-2.5 py-3 first:pt-2 last:pb-1" style={{ borderColor: T.divider }}>
                          <span className="w-6 h-6 rounded-md flex items-center justify-center shrink-0 mt-0.5" style={{ backgroundColor: col.bg, color: col.fg }}>
                            {s.level === 'High' ? <AlertTriangle className="w-3.5 h-3.5" /> : s.level === 'Medium' ? <Clock className="w-3.5 h-3.5" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                          </span>
                          <div className="min-w-0 flex-1">
                            <div className="text-[13.5px] font-semibold leading-snug" style={{ color: T.textHeading }}>{cleanTitle}</div>
                            <div className="text-[12.5px] mt-1 tabular-nums" style={{ color: T.textMuted }}>{fmtDate(s.time)} · {lvlVn}</div>
                          </div>
                        </div>
                      )
                    })}
                  </SectionCard>
                </div>
              )}

              {/* ================= TAB 2: AI ANALYSIS & NBO (ACTIONABLE RECOMMENDATIONS ONLY) ================= */}
              {c360Tab === 'ai' && (
                <div className="space-y-4">
                  <div className="space-y-4">
                    {/* 4 AI Insight Cards — clean banking terminology (no MLflow / Propensity Score / Guardrail / BLOCK jargon) */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                      {(customerDetail.ai_insights || []).map((ins, i) => {
                        const cleanTitle = String(ins.title || '')
                          .replace(/Trạng thái Guardrail Điều 11/gi, 'Kiểm soát tuân thủ Điều\u00A011')
                          .replace(/Xác suất chốt đơn\s*\(MLflow\)/gi, 'Khả năng chuyển đổi')
                        const cleanDesc = String(ins.desc || '')
                          .replace(/Mô hình Propensity Score huấn luyện từ lịch sử chào bán dự báo mức độ phản hồi tích cực\./gi, 'Đánh giá dựa trên lịch sử giao dịch và mức độ quan tâm của nhóm khách hàng tương đồng.')
                          .replace(/Propensity Score/gi, 'độ phù hợp sản phẩm')
                        const cleanMetric = String(ins.metric || '') === 'BLOCK' ? 'Tạm chặn' : String(ins.metric || '').replace('.', ',')
                        const cleanMetricLbl = String(ins.metric_label || '')
                          .replace(/PROPENSITY SCORE/gi, 'Độ phù hợp')
                          .replace(/TĂNG CHI TIÊU 6T/gi, 'Tăng chi tiêu 6T')
                          .replace(/TUÂN THỦ CSKH/gi, 'Tuân thủ CSKH')
                          .replace(/ĐỘ SÂU QUAN HỆ/gi, 'Độ sâu quan hệ')
                        const cleanSev = String(ins.severity_label || '')
                          .replace(/^CROSS-SELL$/i, 'Bán chéo')
                          .replace(/^CƠ HỘI$/i, 'Cơ hội')
                          .replace(/^CHẶN BÁN$/i, 'Chặn bán')
                          .replace(/^TẠM DỪNG$/i, 'Tạm dừng')
                        return (
                          <div key={i} className="bg-white rounded-xl border p-4 flex flex-col justify-between" style={{ borderColor: T.cardBorder }}>
                            <div>
                              <div className="flex items-center justify-between gap-1 mb-2">
                                <span className="text-[12px] font-semibold px-2 py-0.5 rounded-md" style={{ backgroundColor: ins.severity === 'high' ? T.errorBg : ins.severity === 'warning' ? T.warningBg : T.grayBg, color: ins.severity === 'high' ? T.errorDark : ins.severity === 'warning' ? T.warning : T.grayText }}>
                                  {cleanSev}
                                </span>
                              </div>
                              <div className="text-[14px] font-bold leading-snug" style={{ color: T.textHeading }}>{cleanTitle}</div>
                              <p className="text-[13px] mt-1.5 leading-relaxed" style={{ color: T.textSecondary }}>{cleanDesc}</p>
                            </div>
                            <div className="mt-3 pt-2.5 border-t flex items-center gap-2.5" style={{ borderColor: T.divider }}>
                              <span className="text-[16px] font-bold tabular-nums whitespace-nowrap" style={{ color: ins.severity === 'high' ? T.errorDark : T.textHeading }}>{cleanMetric}</span>
                              <div className="flex-1 min-w-0">
                                <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: T.divider }}>
                                  <div className="h-full rounded-full" style={{ width: `${ins.bar_width}%`, backgroundColor: ins.severity === 'high' ? T.error : T.primary }} />
                                </div>
                                <div className="text-[12px] mt-0.5 font-medium truncate" style={{ color: T.textMuted }}>{cleanMetricLbl}</div>
                              </div>
                            </div>
                          </div>
                        )
                      })}
                    </div>

                    {/* NBO Card (Full Drivers + Loyalty Perks) + 5-Step RM Care Roadmap */}
                    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
                      {/* NBO Decision Card (7 cols) */}
                      <div
                        className="lg:col-span-7 bg-white rounded-xl border p-5 space-y-4"
                        style={{ borderColor: T.cardBorder, borderTopWidth: isSuppressed ? 3 : 1, borderTopColor: isSuppressed ? T.error : T.cardBorder }}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="w-7 h-7 rounded-lg flex items-center justify-center" style={{ backgroundColor: isSuppressed ? T.errorBg : T.primaryLight, color: isSuppressed ? T.error : T.primaryDark }}>
                              {isSuppressed ? <ShieldAlert className="w-4 h-4" /> : <Sparkles className="w-4 h-4" />}
                            </span>
                            <span className="text-[15px] font-bold" style={{ color: T.textHeading }}>
                              {isSuppressed ? 'Tạm dừng chào bán (Có sự cố đang mở)' : 'Gợi ý sản phẩm phù hợp (NBO)'}
                            </span>
                          </div>
                          <span className="text-[12px] font-semibold px-2.5 py-0.5 rounded-md" style={{ backgroundColor: isSuppressed ? T.errorBg : T.warmBg, color: isSuppressed ? T.errorDark : T.textSecondary }}>
                            {isSuppressed ? 'Đang tạm chặn' : 'Đề xuất NBO'}
                          </span>
                        </div>

                        <div className="flex items-start gap-4">
                          <div className="flex-1 min-w-0 space-y-2.5">
                            <div className="text-[15px] font-bold" style={{ color: isSuppressed ? T.errorDark : T.textHeading }}>
                              {isSuppressed ? 'Tạm dừng chào bán sản phẩm' : p.next_best_offer}
                            </div>
                            <p className="text-[13.5px] leading-relaxed" style={{ color: T.textBody }}>{p.rm_action_guidance}</p>

                            <div className="pt-1">
                              <div className="text-[13px] font-bold mb-2" style={{ color: T.textHeading }}>Căn cứ đề xuất</div>
                              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[13px]" style={{ color: T.textBody }}>
                                {(customerDetail.nbo_drivers || []).map((d, i) => (
                                  <div key={i} className="flex items-start gap-1.5 leading-snug">
                                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0 mt-1" style={{ color: isSuppressed ? T.error : T.success }} />
                                    <span>{String(d || '').replace(/Điều\s+11/g, 'Điều\u00A011')}</span>
                                  </div>
                                ))}
                              </div>
                            </div>
                          </div>

                          {!isSuppressed && (
                            <AiMatchRing
                              score={p.propensity_score || 0}
                              color={T.primaryDark}
                              trackColor={T.primaryLight}
                              label="PHÙ HỢP"
                            />
                          )}
                        </div>

                        {/* Ưu đãi đi kèm */}
                        <div className="pt-3 border-t" style={{ borderColor: T.divider }}>
                          <div className="text-[13px] font-bold mb-2" style={{ color: T.textHeading }}>
                            Ưu đãi đi kèm
                          </div>
                          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                            {(customerDetail.loyalty_perks || []).map((lk, i) => (
                              <div key={i} className="p-3 rounded-lg text-[13px]" style={{ backgroundColor: T.warmBg }}>
                                <div className="font-semibold" style={{ color: T.textHeading }}>{lk.title}</div>
                                <div className="text-[12.5px] mt-0.5 leading-snug" style={{ color: T.textSecondary }}>{lk.desc}</div>
                              </div>
                            ))}
                          </div>
                        </div>

                        {!isSuppressed ? (
                          <div className="flex flex-wrap items-center gap-2">
                            {canCreateLead && (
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
                            )}
                            {canCreateSmartNote && (
                              <>
                                <button
                                  type="button"
                                  onClick={() =>
                                    setFeedbackTarget({
                                      cif: p.cif,
                                      full_name: p.full_name,
                                      product_code: p.next_best_offer_code,
                                      product_name: p.next_best_offer,
                                      initialMode: 'FOLLOW_UP',
                                    })
                                  }
                                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-bold bg-white hover:bg-[#f5f8fd] cursor-pointer"
                                  style={{ borderColor: T.cardBorder, color: T.primary }}
                                >
                                  <CalendarClock className="w-3.5 h-3.5" /> Hẹn follow-up
                                </button>
                                <button
                                  type="button"
                                  onClick={() =>
                                    setFeedbackTarget({
                                      cif: p.cif,
                                      full_name: p.full_name,
                                      product_code: p.next_best_offer_code,
                                      product_name: p.next_best_offer,
                                      initialMode: 'REJECTED',
                                    })
                                  }
                                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-bold bg-white hover:bg-[#fdecec] cursor-pointer"
                                  style={{ borderColor: T.cardBorder, color: T.errorDark }}
                                >
                                  <ThumbsDown className="w-3.5 h-3.5" /> Từ chối
                                </button>
                              </>
                            )}
                          </div>
                        ) : (
                          <div className="flex items-center justify-between gap-2 flex-wrap">
                            <div className="inline-flex items-center gap-1.5 text-xs font-bold" style={{ color: T.errorDark }}>
                              <Lock className="w-3.5 h-3.5" /> Khóa tạo Lead · Sự cố {p.open_ticket_id}
                            </div>
                            {canCloseIncident && (
                              <button
                                type="button"
                                onClick={() => setShowCloseIncident(true)}
                                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold text-white cursor-pointer hover:opacity-95"
                                style={{ backgroundColor: T.success }}
                              >
                                <CheckCircle2 className="w-3.5 h-3.5" /> Đóng phiếu sự cố
                              </button>
                            )}
                          </div>
                        )}
                      </div>

                      {/* Hành động cho RM — Lộ trình 5 bước (5 cols) */}
                      <div className="lg:col-span-5 bg-white rounded-2xl border p-4.5 flex flex-col justify-between" style={{ borderColor: T.cardBorder }}>
                        <div>
                          <div className="flex items-center justify-between gap-2 mb-3">
                            <div>
                              <div className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>Hành động cho RM</div>
                            </div>
                            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}>
                              5 bước
                            </span>
                          </div>

                          <div className="space-y-2.5">
                            {(customerDetail.care_steps || []).map((st, idx) => (
                              <div key={idx} className="flex items-start gap-2.5 text-xs">
                                <span
                                  className="w-5.5 h-5.5 rounded-full flex items-center justify-center text-xs font-extrabold text-white shrink-0 mt-0.5"
                                  style={{ backgroundColor: st.tone === 'urgent' ? T.error : st.tone === 'primary' ? T.primary : T.textMuted }}
                                >
                                  {idx + 1}
                                </span>
                                <div className="min-w-0 flex-1">
                                  <div className="font-semibold leading-snug" style={{ color: T.textBody }}>{st.title}</div>
                                  <span
                                    className="inline-block mt-1 px-2 py-0.5 rounded-full text-xs font-bold"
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

                        {canCreateSmartNote && (
                          <button
                            type="button"
                            disabled={creatingPlan || Boolean(savedPlanCifs[String(p.cif)])}
                            onClick={handleCreateCarePlan}
                            className="mt-4 w-full py-2.5 rounded-xl text-xs font-bold text-white flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-60"
                            style={{
                              backgroundColor: savedPlanCifs[String(p.cif)]
                                ? T.success
                                : isSuppressed
                                ? T.error
                                : T.primary,
                            }}
                          >
                            {savedPlanCifs[String(p.cif)] ? (
                              <>
                                <CheckCircle2 className="w-3.5 h-3.5" /> Đã lưu vào Lịch sử
                              </>
                            ) : (
                              <>
                                <Calendar className="w-3.5 h-3.5" />
                                {creatingPlan
                                  ? 'Đang lưu kế hoạch...'
                                  : isSuppressed
                                  ? 'Tạo kế hoạch khôi phục sự cố'
                                  : 'Tạo kế hoạch chăm sóc'}
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* ================= TAB 3: SPENDING, RISK & RELATIONSHIPS ================= */}
              {c360Tab === 'risk' && (
                <div className="space-y-4">
                  {/* Spending Analysis (3 Cards) */}
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <SectionCard title="Chi tiêu theo danh mục" bodyClassName="px-4 pb-4 pt-1">
                      <div className="flex flex-col items-center gap-3">
                        <SvgDonut
                          data={spending.categories.map((c, i) => ({ name: c.name, value: c.percent, color: seriesColor(i) }))}
                          centerLabel="Tổng 6 tháng"
                          centerValue={fmtVnd(spending.total_6m)}
                          size={140}
                          strokeWidth={16}
                        />
                        <div className="w-full space-y-1.5 text-[13px]">
                          {spending.categories.map((c, i) => (
                            <div key={c.name} className="flex items-center justify-between gap-2">
                              <span className="flex items-center gap-1.5 truncate">
                                <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: seriesColor(i) }} />
                                <span className="truncate" style={{ color: T.textBody }}>{c.name}</span>
                              </span>
                              <span className="font-semibold tabular-nums shrink-0" style={{ color: T.textHeading }}>{c.percent}%</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    </SectionCard>

                    <SectionCard title="Xu hướng chi tiêu" bodyClassName="px-3 pb-3 pt-1">
                      <div className="h-[205px]">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart data={spending.monthly_trend}>
                            <CartesianGrid strokeDasharray="3 3" stroke={T.divider} vertical={false} />
                            <XAxis dataKey="month" tick={{ fontSize: 10, fill: T.textMuted }} axisLine={false} tickLine={false} />
                            <YAxis tick={{ fontSize: 10, fill: T.textMuted }} axisLine={false} tickLine={false} width={30} />
                            <Tooltip formatter={(v) => [`${v} tr VND`, 'Chi tiêu']} contentStyle={{ borderRadius: 10, fontSize: 11 }} />
                            <Bar dataKey="value" fill={T.primary} radius={[5, 5, 0, 0]} maxBarSize={24} isAnimationActive={false} />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    </SectionCard>

                    <SectionCard title="Top nhà cung cấp" bodyClassName="px-3.5 pb-3.5 pt-1 space-y-2">
                      {spending.top_merchants.map((m) => (
                        <div key={m.name} className="flex items-center gap-2 py-1 border-b last:border-b-0 text-xs" style={{ borderColor: T.divider }}>
                          <span
                            className="w-6 h-6 rounded-full flex items-center justify-center text-xs font-extrabold shrink-0"
                            style={{ backgroundColor: T.grayBg, color: T.grayText }}
                          >
                            {m.initials}
                          </span>
                          <span className="flex-1 truncate font-semibold" style={{ color: T.textHeading }}>{m.name}</span>
                          <span className="font-bold tabular-nums text-xs" style={{ color: T.textBody }}>{fmtVnd(m.amount)}</span>
                        </div>
                      ))}
                    </SectionCard>
                  </div>

                  {/* Risk & Relationships */}
                  <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                    <SectionCard className="lg:col-span-4" title="Mối quan hệ liên kết" bodyClassName="px-4 pb-4 pt-1 space-y-3 text-xs">
                      <div className="flex items-center gap-4 px-3 py-2 rounded-xl" style={{ backgroundColor: T.warmBg }}>
                        <div>
                          <span style={{ color: T.textMuted }}>Doanh nghiệp: </span>
                          <strong style={{ color: T.warning }}>{rel.companies.length}</strong>
                        </div>
                        <span className="w-px h-4" style={{ backgroundColor: T.cardBorder }} />
                        <div>
                          <span style={{ color: T.textMuted }}>Cá nhân: </span>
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
                              <div className="text-xs" style={{ color: T.textMuted }}>{c.role} · MST: {c.tax_code}</div>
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
                              <div className="text-xs" style={{ color: T.textMuted }}>{ind.relation}</div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </SectionCard>

                    <SectionCard className="lg:col-span-8" title="Đánh giá rủi ro (CIC · AML · Gian lận)" bodyClassName="px-5 pb-5 pt-2">
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-[13px]">
                        <div className="p-3.5 rounded-xl space-y-2.5" style={{ backgroundColor: T.warmBg }}>
                          <div className="font-bold flex items-center gap-1.5" style={{ color: T.textHeading }}>
                            <ShieldCheck className="w-4 h-4" style={{ color: T.success }} /> Điểm tín dụng (CIC)
                          </div>
                          <div>
                            <div className="text-[12px] font-medium" style={{ color: T.textMuted }}>Điểm xếp hạng</div>
                            <div className="text-[24px] font-bold tabular-nums leading-tight mt-0.5" style={{ color: T.success }}>
                              {risk.cic?.score || 720}
                            </div>
                            <div className="text-[12.5px] font-semibold mt-0.5" style={{ color: T.successDark }}>{risk.cic?.group}</div>
                          </div>
                          <div className="pt-2 border-t" style={{ borderColor: T.divider }}>
                            <div className="text-[12px]" style={{ color: T.textMuted }}>Dư nợ TCTD khác</div>
                            <div className="font-bold tabular-nums mt-0.5" style={{ color: T.textHeading }}>{fmtVnd(risk.cic?.other_bank_debt)}</div>
                          </div>
                        </div>

                        <div className="p-3.5 rounded-xl space-y-2" style={{ backgroundColor: T.warmBg }}>
                          <div className="font-bold flex items-center gap-1.5" style={{ color: T.textHeading }}>
                            <ShieldCheck className="w-4 h-4" style={{ color: T.blue }} /> Phòng chống rửa tiền (AML)
                          </div>
                          <div className="divide-y" style={{ borderColor: T.divider }}>
                            {(risk.aml || []).map((r, i) => (
                              <div key={i} className="py-2 first:pt-1 last:pb-0">
                                <div className="text-[12px]" style={{ color: T.textMuted }}>{r.key}</div>
                                <div className="font-semibold mt-0.5" style={{ color: r.tone === 'success' ? T.successDark : T.textHeading }}>
                                  {humanizeBankingText(r.val)}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>

                        <div className="p-3.5 rounded-xl space-y-2" style={{ backgroundColor: T.warmBg }}>
                          <div className="font-bold flex items-center gap-1.5" style={{ color: T.textHeading }}>
                            <ShieldAlert className="w-4 h-4" style={{ color: isSuppressed ? T.error : T.success }} /> Gian lận & Bảo mật
                          </div>
                          <div className="divide-y" style={{ borderColor: T.divider }}>
                            {(risk.fraud || []).map((r, i) => (
                              <div key={i} className="py-2 first:pt-1 last:pb-0">
                                <div className="text-[12px]" style={{ color: T.textMuted }}>{r.key}</div>
                                <div
                                  className="font-semibold mt-0.5"
                                  style={{
                                    color: r.tone === 'error' ? T.errorDark : r.tone === 'warning' ? T.warning : T.successDark,
                                  }}
                                >
                                  {r.val}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      </div>
                    </SectionCard>
                  </div>
                </div>
              )}

              {/* ================= TAB 4: CUSTOMER TIMELINE ================= */}
              {c360Tab === 'timeline' && (
                <SectionCard
                  title={`Lịch sử tương tác (${filteredTimeline.length})`}
                  action={
                    <div className="flex items-center gap-2">
                      <VabSelect
                        value={timelineType}
                        onChange={(val) => {
                          setTimelineType(val)
                          setTimelinePage(1)
                        }}
                        align="right"
                        menuMinWidth={200}
                        options={[
                          { value: 'all', label: 'Tất cả loại sự kiện' },
                          { value: 'Sự cố / CSKH', label: 'Sự cố / CSKH' },
                          { value: 'Smart Note AI', label: 'Smart Note AI' },
                          { value: 'Tương tác RM', label: 'Tương tác RM' },
                          { value: 'Đề xuất NBO', label: 'Đề xuất NBO' },
                          { value: 'Lead CRM', label: 'Lead CRM' },
                        ]}
                      />
                      <button
                        type="button"
                        aria-label="Làm mới lịch sử tương tác"
                        title="Làm mới lịch sử tương tác"
                        onClick={() => onRefreshCustomer?.()}
                        className="p-2 rounded-lg border bg-white hover:bg-[#f5f8fd] cursor-pointer"
                        style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                      >
                        <RefreshCw className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  }
                  bodyClassName="px-5 pb-5 pt-2"
                >
                  <div className="space-y-3">
                    {pagedTimeline.map((ev, idx) => {
                      const isLast = idx === pagedTimeline.length - 1
                      const isErr = ev.type === 'Sự cố / CSKH' || ev.status.includes('Điều 11')
                      const parsed = parseInteractionNote(ev.desc)
                      const iconBg = isErr ? T.errorBg : T.warmBg
                      const iconFg = isErr ? T.errorDark : T.textSecondary
                      return (
                        <div key={ev.id} className="flex gap-4">
                          {/* Date Column */}
                          <div className="w-16 shrink-0 text-center pt-1">
                            <div className="text-[20px] font-extrabold leading-none tabular-nums" style={{ color: T.textHeading }}>
                              {ev.day}
                            </div>
                            <div className="text-xs font-bold uppercase mt-1" style={{ color: T.textMuted }}>
                              Th{ev.month}/{String(ev.year).slice(2)}
                            </div>
                            <div className="text-xs font-mono mt-0.5" style={{ color: T.textLight }}>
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
                                <span className="px-2 py-0.5 rounded-md text-xs font-bold" style={{ backgroundColor: iconBg, color: iconFg }}>
                                  {ev.type}
                                </span>
                                <span className="font-extrabold" style={{ color: T.textHeading }}>
                                  {ev.title}
                                </span>
                              </div>
                              <span
                                className="px-2 py-0.5 rounded-full text-xs font-bold bg-white border"
                                style={{ borderColor: T.cardBorder, color: isErr ? T.errorDark : T.successDark }}
                              >
                                {ev.status} · {ev.channel}
                              </span>
                            </div>
                            {parsed.badges.length > 0 && (
                              <div className="flex flex-wrap gap-1 mb-1.5">
                                {parsed.badges.map((b, bi) => (
                                  <span key={bi} className="px-2 py-0.5 rounded-full text-xs font-bold bg-white border" style={{ borderColor: T.cardBorder, color: b.tone === 'error' ? T.errorDark : T.textSecondary }}>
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
                  {filteredTimeline.length > 0 && (
                    <PaginationBar
                      page={safeTimelinePage}
                      pageSize={timelinePageSize}
                      total={filteredTimeline.length}
                      onPageChange={setTimelinePage}
                      onPageSizeChange={setTimelinePageSize}
                      pageSizeOptions={[8, 15, 30]}
                      itemLabel="sự kiện"
                      className="px-0 pt-3 pb-0 mt-3"
                    />
                  )}
                </SectionCard>
              )}
            </>
          )
        })()}

      <RecommendationFeedbackModal
        target={feedbackTarget}
        username={username}
        onClose={() => setFeedbackTarget(null)}
        onSaved={() => onRefreshCustomer?.()}
        showToast={showToast}
      />

      <Modal
        open={showCloseIncident}
        onClose={closeIncidentDialog}
        title={`Đóng phiếu sự cố ${customerDetail?.profile?.open_ticket_id || ''}`}
        maxWidthClass="max-w-md"
        contentClassName="px-5 pb-5 space-y-3.5"
      >
        <div className="space-y-3 text-[13px]">
          <div>
            <label htmlFor="incident-result" className="block mb-1.5 text-[12.5px] font-semibold" style={{ color: T.textHeading }}>
              Kết quả xử lý *
            </label>
            <textarea
              id="incident-result"
              data-autofocus
              rows={3}
              value={resolutionNote}
              onChange={(e) => setResolutionNote(e.target.value)}
              placeholder="VD: Đã hoàn tiền giao dịch và cấp lại thẻ ATM mới, khách hàng xác nhận hài lòng..."
              className="w-full p-3 rounded-xl border bg-white focus:outline-none"
              style={{ borderColor: T.cardBorder, color: T.textBody }}
            />
          </div>
          {!skipCooling && (
            <p style={{ color: T.textSecondary }}>Khách hàng được tư vấn trở lại sau 48 giờ kể từ khi đóng phiếu.</p>
          )}
          <label className="flex items-center gap-2 cursor-pointer" style={{ color: T.textBody }}>
            <input type="checkbox" checked={skipCooling} onChange={(e) => setSkipCooling(e.target.checked)} />
            Bỏ qua 48 giờ chờ, mở lại tư vấn ngay
          </label>
          {skipCooling && (
            <div className="rounded-xl border p-3 space-y-2" style={{ backgroundColor: T.errorBg, borderColor: T.error }}>
              <label htmlFor="incident-skip-reason" className="block text-[12.5px] font-semibold" style={{ color: T.errorDark }}>
                Lý do bỏ qua quy định 48 giờ *
              </label>
              <input
                id="incident-skip-reason"
                value={skipCoolingReason}
                onChange={(e) => setSkipCoolingReason(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border focus:outline-none"
                style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textBody }}
              />
              <p className="text-xs" style={{ color: T.errorDark }}>Lý do này được ghi vào nhật ký kiểm toán.</p>
            </div>
          )}
        </div>
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={closeIncidentDialog}
            className="px-3.5 py-2 text-[13px] font-semibold rounded-xl border cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.textSecondary }}
          >
            Hủy
          </button>
          <button
            type="button"
            disabled={closingIncident || !resolutionNote.trim() || (skipCooling && !skipCoolingReason.trim())}
            onClick={handleCloseIncident}
            className="px-4 py-2 text-[13px] font-bold rounded-xl text-white cursor-pointer disabled:opacity-40"
            style={{ backgroundColor: skipCooling ? T.error : T.primary }}
          >
            {closingIncident ? 'Đang đóng...' : skipCooling ? 'Đóng phiếu và mở tư vấn ngay' : 'Đóng phiếu'}
          </button>
        </div>
      </Modal>
    </div>
  )
}
