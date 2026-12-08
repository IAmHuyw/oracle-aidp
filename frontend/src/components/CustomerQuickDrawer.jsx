import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowUpRight,
  Building2,
  CheckCircle2,
  CreditCard,
  Landmark,
  Lock,
  Mail,
  MapPin,
  MessageSquare,
  Phone,
  ShieldAlert,
  Sparkles,
  User,
  Wallet,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
import { T } from '../lib/theme'

function fmtVnd(amount) {
  const val = Number(amount || 0)
  if (val >= 1e9) return `${(val / 1e9).toFixed(2)} tỷ`
  if (val >= 1e6) return `${(val / 1e6).toFixed(1)} tr`
  return `${val.toLocaleString('vi-VN')} đ`
}

const CARD_STATUS_VN = {
  ACTIVE: { label: 'Đang hoạt động', bg: 'var(--vab-success-bg)', color: 'var(--vab-success-dark)' },
  LOCKED_ATM_RETAINED: { label: 'Khóa · Nuốt thẻ ATM', bg: 'var(--vab-error-bg)', color: 'var(--vab-error-dark)' },
  LOCKED: { label: 'Tạm khóa', bg: 'var(--vab-warning-bg)', color: 'var(--vab-warning)' },
  BLOCKED: { label: 'Đã khóa', bg: 'var(--vab-error-bg)', color: 'var(--vab-error-dark)' },
  CLOSED: { label: 'Đã đóng', bg: 'var(--vab-warm-bg)', color: 'var(--vab-text-muted)' },
}

export default function CustomerQuickDrawer({
  cif,
  username,
  onClose,
  onOpenFull360,
  onAskAboutCustomer,
}) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [innerTab, setInnerTab] = useState('overview') // 'overview' | 'products' | 'interactions'

  useEffect(() => {
    if (!cif) return
    let alive = true
    setLoading(true)
    setError(null)
    setInnerTab('overview')
    api
      .getCustomer(String(cif), username)
      .then((res) => {
        if (alive) setData(res)
      })
      .catch((err) => {
        if (alive) {
          setData(null)
          setError(err.message || 'Không thể tải hồ sơ khách hàng')
        }
      })
      .finally(() => {
        if (alive) setLoading(false)
      })
    return () => {
      alive = false
    }
  }, [cif, username])

  useEffect(() => {
    if (!cif) return
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [cif, onClose])

  if (!cif) return null

  const p = data?.profile || null
  const deposits = data?.deposits || []
  const cards = data?.cards || []
  const loans = data?.loans || []
  const interactions = data?.interactions || []
  const smartNotes = data?.smart_notes || []
  const recon = data?.reconciliation || null
  const isSuppressed = Number(p?.sales_suppressed || 0) === 1
  const initials = (p?.full_name || 'KH')
    .split(/\s+/)
    .slice(-2)
    .map((w) => w[0])
    .join('')
    .toUpperCase()

  const segColors = {
    Priority: { bg: '#fef3c7', color: '#92400e', border: '#fcd34d' },
    Affluent: { bg: '#e8effa', color: '#1e4485', border: '#b8cce8' },
    Mass: { bg: 'var(--vab-warm-bg)', color: 'var(--vab-text-secondary)', border: 'var(--vab-card-border)' },
  }
  const segStyle = segColors[p?.segment] || segColors.Mass

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      {/* Subtle click-away backdrop */}
      <div
        className="fixed inset-0 bg-slate-900/30 backdrop-blur-[1.5px] transition-opacity"
        onClick={onClose}
      />

      {/* Right Side Drawer */}
      <aside
        className="relative z-10 w-full sm:w-[460px] lg:w-[500px] h-full flex flex-col border-l shadow-2xl overflow-hidden"
        style={{
          backgroundColor: T.cardBg,
          borderColor: T.cardBorder,
        }}
        role="dialog"
        aria-label={`Hồ sơ khách hàng CIF ${cif}`}
      >
        {/* Top Header */}
        <div
          className="px-5 py-4 flex items-start justify-between gap-3 shrink-0"
          style={{
            backgroundColor: T.deepWarmBg,
            borderBottom: `1px solid ${T.cardBorder}`,
          }}
        >
          <div className="flex items-center gap-3 min-w-0">
            <div
              className="w-11 h-11 rounded-2xl flex items-center justify-center font-extrabold text-sm text-white shrink-0 shadow-xs"
              style={{
                background: isSuppressed
                  ? 'linear-gradient(135deg, #c0392b, #e74c3c)'
                  : 'linear-gradient(135deg, #1e4485, #3a6bc5)',
              }}
            >
              {loading ? '…' : initials}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <h2 className="text-[15px] font-extrabold truncate" style={{ color: T.textHeading }}>
                  {p?.full_name || `Khách hàng CIF ${cif}`}
                </h2>
                {p?.segment && (
                  <span
                    className="text-[10px] font-extrabold px-2 py-0.5 rounded-full border shrink-0"
                    style={{
                      backgroundColor: segStyle.bg,
                      color: segStyle.color,
                      borderColor: segStyle.border,
                    }}
                  >
                    {p.segment}
                  </span>
                )}
              </div>
              <div className="text-[11.5px] mt-0.5 flex items-center gap-2 flex-wrap" style={{ color: T.textMuted }}>
                <span className="font-mono font-bold" style={{ color: T.primary }}>
                  CIF {cif}
                </span>
                {p?.branch_id && (
                  <>
                    <span>·</span>
                    <span className="inline-flex items-center gap-1">
                      <Building2 className="w-3 h-3" />
                      {p.branch_id}
                    </span>
                  </>
                )}
                {p?.rm_name && (
                  <>
                    <span>·</span>
                    <span className="truncate">RM: {p.rm_name}</span>
                  </>
                )}
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng hồ sơ"
            className="w-8 h-8 rounded-xl border flex items-center justify-center shrink-0 hover:opacity-80 transition cursor-pointer"
            style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4">
          {loading && (
            <div className="space-y-3 animate-pulse py-4">
              <div className="h-14 rounded-xl" style={{ backgroundColor: T.warmBg }} />
              <div className="grid grid-cols-3 gap-2.5">
                <div className="h-16 rounded-xl" style={{ backgroundColor: T.warmBg }} />
                <div className="h-16 rounded-xl" style={{ backgroundColor: T.warmBg }} />
                <div className="h-16 rounded-xl" style={{ backgroundColor: T.warmBg }} />
              </div>
              <div className="h-28 rounded-xl" style={{ backgroundColor: T.warmBg }} />
              <div className="h-36 rounded-xl" style={{ backgroundColor: T.warmBg }} />
            </div>
          )}

          {!loading && error && (
            <div
              className="rounded-2xl p-4 border space-y-2"
              style={{ backgroundColor: T.errorBg, borderColor: '#efc2b7' }}
            >
              <div className="flex items-center gap-2 text-xs font-extrabold" style={{ color: T.errorDark }}>
                <ShieldAlert className="w-4 h-4 shrink-0" />
                Không được phép truy cập hoặc không tìm thấy hồ sơ
              </div>
              <p className="text-xs leading-relaxed" style={{ color: T.errorDark }}>
                {error}
              </p>
            </div>
          )}

          {!loading && p && (
            <>
              {/* Compliance / Guardrail Banner */}
              {isSuppressed ? (
                <div
                  className="rounded-xl p-3 border flex items-start gap-2.5"
                  style={{ backgroundColor: T.errorBg, borderColor: '#efc2b7' }}
                >
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" style={{ color: T.errorDark }} />
                  <div className="text-[11.5px] leading-relaxed" style={{ color: T.errorDark }}>
                    <div className="font-extrabold">CHẶN BÁN HÀNG — ĐIỀU 11</div>
                    <div className="mt-0.5">
                      Đang có sự cố mở{' '}
                      <code className="font-mono font-bold px-1 rounded bg-white/60">
                        {p.open_ticket_id || 'INC-OPEN'}
                      </code>
                      {p.open_incident_purpose ? ` (${p.open_incident_purpose})` : ''}. Tuyệt đối không chào bán cho đến khi xử lý xong và qua 48h hạ nhiệt.
                    </div>
                  </div>
                </div>
              ) : Number(p.post_incident_ready || 0) > 0 ? (
                <div
                  className="rounded-xl px-3 py-2.5 border flex items-center gap-2 text-[11.5px] font-semibold"
                  style={{ backgroundColor: T.successBg, borderColor: '#b8e4cf', color: T.successDark }}
                >
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  Đã qua 48h hạ nhiệt sau sự cố · Đủ điều kiện hỏi thăm & mở lại tư vấn
                </div>
              ) : (
                <div
                  className="rounded-xl px-3 py-2 border flex items-center justify-between gap-2 text-[11.5px]"
                  style={{ backgroundColor: T.successBg, borderColor: '#b8e4cf', color: T.successDark }}
                >
                  <span className="inline-flex items-center gap-1.5 font-bold">
                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                    Hồ sơ sạch · Sẵn sàng tư vấn
                  </span>
                  {p.days_to_next_maturity !== null && p.days_to_next_maturity !== undefined && p.days_to_next_maturity >= 0 && p.days_to_next_maturity <= 15 && (
                    <span className="text-[10.5px] font-extrabold px-2 py-0.5 rounded-full bg-amber-100 text-amber-800">
                      Đáo hạn còn {p.days_to_next_maturity} ngày
                    </span>
                  )}
                </div>
              )}

              {/* 3 Financial KPI Cards */}
              <div className="grid grid-cols-3 gap-2.5">
                <div className="rounded-xl p-3 border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                  <div className="text-[10px] font-bold uppercase tracking-wider" style={{ color: T.textMuted }}>
                    Tổng tài sản
                  </div>
                  <div className="text-[14px] font-extrabold mt-1" style={{ color: T.textHeading }}>
                    {fmtVnd(p.total_assets)}
                  </div>
                  <div className="text-[10px] mt-0.5" style={{ color: T.textMuted }}>
                    AUM tổng hợp
                  </div>
                </div>

                <div className="rounded-xl p-3 border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                  <div className="text-[10px] font-bold uppercase tracking-wider" style={{ color: T.textMuted }}>
                    Tiền gửi
                  </div>
                  <div className="text-[14px] font-extrabold mt-1" style={{ color: T.primary }}>
                    {fmtVnd(p.deposit_balance)}
                  </div>
                  <div className="text-[10px] mt-0.5" style={{ color: T.textMuted }}>
                    {deposits.length} sổ · CASA {fmtVnd(p.casa_balance)}
                  </div>
                </div>

                <div className="rounded-xl p-3 border" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                  <div className="text-[10px] font-bold uppercase tracking-wider" style={{ color: T.textMuted }}>
                    Tín dụng
                  </div>
                  <div className="text-[14px] font-extrabold mt-1" style={{ color: T.textHeading }}>
                    Hạng {p.credit_rating || '—'}
                  </div>
                  <div className="text-[10px] mt-0.5" style={{ color: T.textMuted }}>
                    {cards.length} thẻ · {loans.length} khoản vay
                  </div>
                </div>
              </div>

              {/* NBO / NBA Highlight Card */}
              <div
                className="rounded-xl p-3.5 border space-y-1.5"
                style={{ backgroundColor: T.primaryLight, borderColor: '#b8cce8' }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider" style={{ color: T.primaryDark }}>
                    <Sparkles className="w-3.5 h-3.5" />
                    Khuyến nghị AI (NBO / NBA)
                  </span>
                  {!isSuppressed && p.propensity_score > 0 && (
                    <span
                      className="text-[10.5px] font-extrabold px-2 py-0.5 rounded-full"
                      style={{ backgroundColor: T.cardBg, color: T.primary }}
                    >
                      Match {p.propensity_score}%
                    </span>
                  )}
                </div>
                <div className="text-[13px] font-extrabold" style={{ color: T.textHeading }}>
                  {p.next_best_offer || 'Chăm sóc định kỳ'}
                </div>
                {p.rm_action_guidance && (
                  <p className="text-[11.5px] leading-relaxed" style={{ color: T.textSecondary }}>
                    {p.rm_action_guidance}
                  </p>
                )}
              </div>

              {/* Inner Sub-tabs */}
              <div
                className="flex items-center gap-1 p-1 rounded-xl border"
                style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
              >
                {[
                  { id: 'overview', label: 'Thông tin & PII' },
                  { id: 'products', label: `Sản phẩm (${deposits.length + cards.length + loans.length})` },
                  { id: 'interactions', label: `Tương tác (${interactions.length})` },
                ].map((tb) => {
                  const active = innerTab === tb.id
                  return (
                    <button
                      key={tb.id}
                      type="button"
                      onClick={() => setInnerTab(tb.id)}
                      className="flex-1 px-2.5 py-1.5 rounded-lg text-[11.5px] font-bold transition cursor-pointer"
                      style={{
                        backgroundColor: active ? T.cardBg : 'transparent',
                        color: active ? T.primary : T.textSecondary,
                        boxShadow: active ? '0 1px 3px rgba(15,23,42,0.08)' : 'none',
                      }}
                    >
                      {tb.label}
                    </button>
                  )
                })}
              </div>

              {/* Tab 1: Overview & Contact / PII */}
              {innerTab === 'overview' && (
                <div className="space-y-3">
                  <div className="rounded-xl border p-3.5 space-y-2.5 text-[12px]" style={{ borderColor: T.cardBorder }}>
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-extrabold uppercase tracking-wider" style={{ color: T.textMuted }}>
                        Thông tin định danh & Liên hệ
                      </span>
                      {p.pii_masked && (
                        <span
                          className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full"
                          style={{ backgroundColor: T.warningBg, color: T.warning }}
                        >
                          <Lock className="w-2.5 h-2.5" /> Đã che PII
                        </span>
                      )}
                    </div>
                    <div className="grid grid-cols-2 gap-2.5 text-[11.5px]">
                      <div className="flex items-center gap-2 min-w-0">
                        <User className="w-3.5 h-3.5 shrink-0" style={{ color: T.textMuted }} />
                        <span className="truncate" style={{ color: T.textBody }}>
                          CCCD: <strong className="font-mono">{p.id_card || '—'}</strong>
                        </span>
                      </div>
                      <div className="flex items-center gap-2 min-w-0">
                        <Phone className="w-3.5 h-3.5 shrink-0" style={{ color: T.textMuted }} />
                        <span className="truncate font-mono font-semibold" style={{ color: T.textBody }}>
                          {p.phone || '—'}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 col-span-2 min-w-0">
                        <Mail className="w-3.5 h-3.5 shrink-0" style={{ color: T.textMuted }} />
                        <span className="truncate" style={{ color: T.textBody }}>
                          {p.email || '—'}
                        </span>
                      </div>
                      <div className="flex items-start gap-2 col-span-2 min-w-0">
                        <MapPin className="w-3.5 h-3.5 shrink-0 mt-0.5" style={{ color: T.textMuted }} />
                        <span className="leading-snug" style={{ color: T.textSecondary }}>
                          {p.address || '—'} ({p.branch_name || p.branch_id})
                        </span>
                      </div>
                    </div>
                  </div>

                  {recon && (
                    <div className="rounded-xl border p-3.5 space-y-1.5 text-[11.5px]" style={{ borderColor: T.cardBorder, backgroundColor: T.warmBg }}>
                      <div className="flex items-center justify-between">
                        <span className="font-bold" style={{ color: T.textHeading }}>
                          Đối chiếu số dư Core – CRM
                        </span>
                        <span
                          className="text-[10px] font-extrabold px-2 py-0.5 rounded-full"
                          style={{
                            backgroundColor: recon.matched ? T.successBg : T.warningBg,
                            color: recon.matched ? T.successDark : T.warning,
                          }}
                        >
                          {recon.matched ? 'Khớp số dư' : `Lệch ${fmtVnd(Math.abs(recon.diff))}`}
                        </span>
                      </div>
                      <div className="flex items-center justify-between text-[11px]" style={{ color: T.textSecondary }}>
                        <span>Core: <strong>{fmtVnd(recon.core_balance)}</strong></span>
                        <span>CRM: <strong>{fmtVnd(recon.crm_balance)}</strong></span>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Tab 2: Products (Deposits, Cards, Loans) */}
              {innerTab === 'products' && (
                <div className="space-y-3">
                  {/* Deposits */}
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider" style={{ color: T.textMuted }}>
                      <Landmark className="w-3.5 h-3.5" /> Tiền gửi & Tiết kiệm ({deposits.length})
                    </div>
                    {deposits.length === 0 ? (
                      <div className="text-xs italic px-2 py-1" style={{ color: T.textMuted }}>Chưa có sổ tiết kiệm.</div>
                    ) : (
                      deposits.map((d) => (
                        <div
                          key={d.account_id}
                          className="rounded-xl border p-2.5 flex items-center justify-between gap-2 text-[11.5px]"
                          style={{ borderColor: T.cardBorder, backgroundColor: T.warmBg }}
                        >
                          <div className="min-w-0">
                            <div className="font-bold truncate" style={{ color: T.textHeading }}>
                              {d.product_name || 'Tiền gửi có kỳ hạn'}
                            </div>
                            <div className="text-[10.5px] font-mono" style={{ color: T.textMuted }}>
                              {d.account_id} · Đáo hạn: {d.maturity_date || 'KKH'} · LS {d.interest_rate}%
                            </div>
                          </div>
                          <div className="font-extrabold shrink-0" style={{ color: T.primary }}>
                            {fmtVnd(d.balance)}
                          </div>
                        </div>
                      ))
                    )}
                  </div>

                  {/* Cards */}
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider" style={{ color: T.textMuted }}>
                      <CreditCard className="w-3.5 h-3.5" /> Thẻ ({cards.length})
                    </div>
                    {cards.length === 0 ? (
                      <div className="text-xs italic px-2 py-1" style={{ color: T.textMuted }}>Chưa sở hữu thẻ VietABank.</div>
                    ) : (
                      cards.map((c) => {
                        const st = CARD_STATUS_VN[c.status] || { label: c.status, bg: T.warmBg, color: T.textSecondary }
                        return (
                          <div
                            key={c.card_id}
                            className="rounded-xl border p-2.5 flex items-center justify-between gap-2 text-[11.5px]"
                            style={{ borderColor: T.cardBorder, backgroundColor: T.warmBg }}
                          >
                            <div className="min-w-0">
                              <div className="font-bold truncate" style={{ color: T.textHeading }}>
                                {c.card_type}
                              </div>
                              <div className="text-[10.5px] font-mono" style={{ color: T.textMuted }}>
                                {c.card_number_masked || c.card_id} · HM {fmtVnd(c.credit_limit)}
                              </div>
                            </div>
                            <span
                              className="text-[10px] font-extrabold px-2 py-0.5 rounded-full shrink-0"
                              style={{ backgroundColor: st.bg, color: st.color }}
                            >
                              {st.label}
                            </span>
                          </div>
                        )
                      })
                    )}
                  </div>

                  {/* Loans */}
                  {loans.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider" style={{ color: T.textMuted }}>
                        <Wallet className="w-3.5 h-3.5" /> Khoản vay ({loans.length})
                      </div>
                      {loans.map((l) => (
                        <div
                          key={l.loan_id}
                          className="rounded-xl border p-2.5 flex items-center justify-between gap-2 text-[11.5px]"
                          style={{ borderColor: T.cardBorder, backgroundColor: T.warmBg }}
                        >
                          <div className="min-w-0">
                            <div className="font-bold truncate" style={{ color: T.textHeading }}>{l.loan_type}</div>
                            <div className="text-[10.5px] font-mono" style={{ color: T.textMuted }}>
                              {l.loan_id} · LS {l.interest_rate}%
                            </div>
                          </div>
                          <div className="font-extrabold shrink-0" style={{ color: T.textHeading }}>
                            {fmtVnd(l.remaining_balance)}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Tab 3: Interactions & Smart Notes */}
              {innerTab === 'interactions' && (
                <div className="space-y-2.5">
                  {interactions.length === 0 && smartNotes.length === 0 ? (
                    <div className="text-xs italic py-2" style={{ color: T.textMuted }}>
                      Chưa có lịch sử tương tác.
                    </div>
                  ) : (
                    <>
                      {interactions.slice(0, 6).map((it, idx) => {
                        const isOpen = String(it.notes || '').includes('STATUS:OPEN')
                        return (
                          <div
                            key={it.interaction_id || idx}
                            className="rounded-xl border p-3 space-y-1 text-[11.5px]"
                            style={{
                              borderColor: isOpen ? '#efc2b7' : T.cardBorder,
                              backgroundColor: isOpen ? T.errorBg : T.warmBg,
                            }}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold" style={{ color: isOpen ? T.errorDark : T.textHeading }}>
                                {it.purpose}
                              </span>
                              <span className="text-[10px] font-mono shrink-0" style={{ color: T.textMuted }}>
                                {it.interaction_date} · {it.channel}
                              </span>
                            </div>
                            <p className="text-[11px] leading-relaxed" style={{ color: isOpen ? T.errorDark : T.textSecondary }}>
                              {String(it.notes || '').replace(/^\s*\[[^\]]+\]\s*/, '')}
                            </p>
                          </div>
                        )
                      })}
                      {smartNotes.slice(0, 3).map((sn, idx) => (
                        <div
                          key={sn.note_id || idx}
                          className="rounded-xl border p-3 space-y-1 text-[11.5px]"
                          style={{ borderColor: '#b8cce8', backgroundColor: T.primaryLight }}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold" style={{ color: T.primaryDark }}>
                              Smart Note · {sn.sentiment || 'Ghi nhận'}
                            </span>
                            <span className="text-[10px] font-mono" style={{ color: T.textMuted }}>
                              {sn.interaction_date}
                            </span>
                          </div>
                          <p className="text-[11px] leading-relaxed" style={{ color: T.textBody }}>
                            {sn.ai_summary || sn.raw_content}
                          </p>
                        </div>
                      ))}
                    </>
                  )}
                </div>
              )}
            </>
          )}
        </div>

        {/* Sticky Footer Actions */}
        {p && (
          <div
            className="px-5 py-3 flex items-center gap-2.5 shrink-0"
            style={{
              backgroundColor: T.deepWarmBg,
              borderTop: `1px solid ${T.cardBorder}`,
            }}
          >
            <button
              type="button"
              onClick={() => {
                onAskAboutCustomer?.(p)
                onClose?.()
              }}
              className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold border transition hover:opacity-90 cursor-pointer"
              style={{
                backgroundColor: T.cardBg,
                borderColor: T.cardBorder,
                color: T.primary,
              }}
            >
              <MessageSquare className="w-3.5 h-3.5" />
              Hỏi tiếp về KH này
            </button>
            {onOpenFull360 && (
              <button
                type="button"
                onClick={() => {
                  onOpenFull360(String(cif))
                  onClose?.()
                }}
                className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold text-white transition hover:opacity-95 cursor-pointer"
                style={{ backgroundColor: T.primary }}
              >
                Mở Hồ sơ 360
                <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        )}
      </aside>
    </div>
  )
}
