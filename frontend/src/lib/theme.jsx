import React, { createContext, useContext, useEffect, useState } from 'react'
import { Modal } from '../components/OverlayPrimitives'
import { fmtBn as fmtBnUnified, fmtVnd as fmtVndUnified } from './format'

/* ================= THEME CONTEXT (Light / Dark persistence) ================= */
const THEME_STORAGE_KEY = 'vab_theme_mode'

const ThemeContext = createContext({
  theme: 'light',
  isDark: false,
  toggleTheme: () => {},
  setTheme: () => {},
})

export function ThemeProvider({ children }) {
  const [theme, setThemeState] = useState(() => {
    try {
      const saved = window.localStorage.getItem(THEME_STORAGE_KEY)
      return saved === 'dark' ? 'dark' : 'light'
    } catch {
      return 'light'
    }
  })

  useEffect(() => {
    const root = document.documentElement
    root.classList.toggle('dark', theme === 'dark')
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme)
    } catch {
      // ignore storage errors
    }
  }, [theme])

  const setTheme = (next) => setThemeState(next === 'dark' ? 'dark' : 'light')
  const toggleTheme = () => setThemeState((t) => (t === 'dark' ? 'light' : 'dark'))

  return (
    <ThemeContext.Provider value={{ theme, isDark: theme === 'dark', toggleTheme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  )
}

export const useTheme = () => useContext(ThemeContext)

/* ================= DESIGN TOKENS (CSS Variable-backed for seamless Light / Dark mode) ================= */
export const T = {
  primary: 'var(--vab-primary)',
  primaryDark: 'var(--vab-primary-dark)',
  primaryLight: 'var(--vab-primary-light)',
  accent: 'var(--vab-accent)',
  accentDark: 'var(--vab-accent-dark)',
  accentBg: 'var(--vab-accent-bg)',
  sidebarBg: 'var(--vab-sidebar-bg)',
  sidebarBorder: 'var(--vab-sidebar-border)',
  pageBg: 'var(--vab-page-bg)',
  cardBg: 'var(--vab-card-bg)',
  cardBorder: 'var(--vab-card-border)',
  cardHover: 'var(--vab-card-hover)',
  divider: 'var(--vab-divider)',
  warmBg: 'var(--vab-warm-bg)',
  deepWarmBg: 'var(--vab-deep-warm-bg)',
  textHeading: 'var(--vab-text-heading)',
  textBody: 'var(--vab-text-body)',
  textSecondary: 'var(--vab-text-secondary)',
  textMuted: 'var(--vab-text-muted)',
  textLight: 'var(--vab-text-light)',
  success: 'var(--vab-success)',
  successDark: 'var(--vab-success-dark)',
  successBg: 'var(--vab-success-bg)',
  error: 'var(--vab-error)',
  errorDark: 'var(--vab-error-dark)',
  errorBg: 'var(--vab-error-bg)',
  warning: 'var(--vab-warning)',
  warningBg: 'var(--vab-warning-bg)',
  blue: 'var(--vab-blue)',
  blueBg: 'var(--vab-blue-bg)',
  purple: 'var(--vab-purple)',
  purpleBg: 'var(--vab-purple-bg)',
  teal: 'var(--vab-teal)',
  tealBg: 'var(--vab-teal-bg)',
  gold: 'var(--vab-gold)',
  goldBg: 'var(--vab-gold-bg)',
  /* Aliases & additional semantic surface tokens used across pages */
  subtleBg: 'var(--vab-warm-bg)',
  inputBg: 'var(--vab-input-bg)',
  text: 'var(--vab-text-body)',
  warningDark: 'var(--vab-warning)',
  amberBorder: 'var(--vab-amber-border)',
  grayBg: 'var(--vab-gray-bg)',
  grayText: 'var(--vab-gray-text)',
}

export const PALETTE = Array.from({ length: 6 }, (_, i) => 'var(--vab-series-' + (i + 1) + ')')
export const seriesColor = (index) => PALETTE[index % PALETTE.length]

export const NBA_LABELS = {
  FOLLOW_EXISTING_LEAD: 'Theo dõi Lead hiện có',
  SERVICE_RECOVERY: 'Xử lý sự cố (Dừng bán)',
  POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO: 'Hỏi thăm sau sự cố',
  VERIFY_POLICY: 'Xác minh quy định KBM',
  PROACTIVE_RETENTION_CALL: 'Gọi giữ chân đáo hạn',
  STANDARD_SALES_OUTREACH: 'Tư vấn bán chéo',
  DISCOVERY_CONSULTATION: 'Tìm hiểu nhu cầu (Chưa kèm ưu đãi)',
  COLLECT_INFORMATION: 'Bổ sung thông tin hồ sơ',
  CUSTOMER_CARE: 'Chăm sóc & đối soát hồ sơ',
  RESPECT_CONTACT_POLICY: 'Tạm ngừng tiếp thị (Contact Policy)',
  NO_ACTION: 'Chưa cần hành động chủ động',
}

export const CARD_STATUS_LABELS = {
  ACTIVE: 'Đang hoạt động',
  LOCKED_ATM_RETAINED: 'Tạm khóa (Nuốt thẻ ATM)',
  RETURNED: 'Đã trả thẻ',
  REISSUED: 'Đã cấp lại thẻ',
  LOCKED: 'Đã khóa',
  BLOCKED: 'Đã khóa',
  CLOSED: 'Đã đóng',
}

export const RECON_LABELS = {
  MISSING_IN_CORE: 'Thiếu bản ghi Core',
  BALANCE_MISMATCH: 'Lệch số dư Core–CRM',
  OK: 'Khớp',
}

export const LEAD_STATUS_LABELS = {
  GENERATED: 'Đề xuất mới',
  RM_ACCEPTED: 'RM tiếp nhận',
  NEW: 'Mới tạo',
  CONFIRMED_BY_RM: 'RM đã xác nhận',
  CONTACTED: 'Đã liên hệ',
  INTERESTED: 'KH quan tâm',
  SUBMITTED: 'Đã nộp hồ sơ',
  CONVERTED: 'Đã chốt',
  CLOSED: 'Đã đóng',
  REVERSED: 'Đã đảo kết quả',
}

export function ConfirmModal({ open, title, message, confirmLabel = 'Xác nhận', danger = false, onCancel, onConfirm }) {
  return (
    <Modal open={open} onClose={onCancel} title={title} maxWidthClass="max-w-sm" showCloseButton={false}>
      <div className="px-5 pb-4">
        <p className="text-xs leading-relaxed" style={{ color: T.textSecondary }}>
          {message}
        </p>
      </div>
      <div
        className="px-5 py-3 flex items-center justify-end gap-2"
        style={{ backgroundColor: T.deepWarmBg, borderTop: `1px solid ${T.cardBorder}` }}
      >
        <button
          type="button"
          onClick={onCancel}
          className="px-3.5 py-1.5 rounded-xl border text-xs font-bold cursor-pointer"
          style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
        >
          Hủy
        </button>
        <button
          type="button"
          onClick={onConfirm}
          className="px-3.5 py-1.5 rounded-xl text-xs font-bold text-white cursor-pointer hover:opacity-95"
          style={{ backgroundColor: danger ? T.error : T.primary }}
        >
          {confirmLabel}
        </button>
      </div>
    </Modal>
  )
}

export const ROLE_LABELS = {
  HO_ADMIN: 'Quản trị Hội sở',
  BRANCH_MANAGER: 'Quản lý Chi nhánh',
  BRANCH_RM: 'Chuyên viên QHKH',
  DATA_ANALYST: 'Chuyên viên Phân tích',
}

export const parseInteractionNote = (raw = '') => {
  const badges = []
  const match = String(raw).match(/^\s*\[([^\]]+)\]\s*(.*)$/s)
  let cleanText = String(raw)
  if (match) {
    const tagStr = match[1]
    cleanText = match[2] || ''
    for (const part of tagStr.split('|')) {
      const [kRaw, ...vParts] = part.trim().split(':')
      const k = (kRaw || '').trim().toUpperCase()
      const v = vParts.join(':').trim()
      if (k === 'TICKET' && v) badges.push({ label: `Phiếu ${v}`, tone: 'neutral' })
      else if (k === 'STATUS') {
        if (v === 'OPEN') badges.push({ label: 'Đang xử lý', tone: 'error' })
        else if (v === 'CLOSED' || v === 'RESOLVED') badges.push({ label: 'Đã xử lý xong', tone: 'success' })
      } else if (k === 'SEVERITY' && v === 'HIGH') badges.push({ label: 'Mức độ cao', tone: 'error' })
      else if (k === 'COOLING_OFF_PASSED' && v === 'TRUE') badges.push({ label: 'Đã qua thời gian hạ nhiệt', tone: 'success' })
      else if (k === 'COOLING_OFF_UNTIL' && v) badges.push({ label: `Chờ đến ${v}`, tone: 'warning' })
      else if (k === 'STAGE') {
        if (v === 'IN_PROGRESS') badges.push({ label: 'Đang tư vấn', tone: 'warning' })
        else if (v === 'PAUSED') badges.push({ label: 'Tạm dừng', tone: 'neutral' })
      }
    }
  }
  cleanText = cleanText.replace(/\(\s*SUPPRESS\s+NBO\s*\)/gi, '(Tạm dừng chào bán)').trim()
  return { badges, text: cleanText }
}

export const shortNboLabel = (name = '') => {
  if (name.includes('Visa Platinum')) return 'Visa Platinum'
  if (name.includes('Visa Classic')) return 'Visa Classic'
  if (name.includes('Tiết kiệm Trực tuyến')) return 'Tiết kiệm Online'
  if (name.includes('Tái tục')) return 'Tái tục TK Priority'
  if (name.includes('Nâng hạn mức')) return 'Nâng hạn mức thẻ'
  if (name.includes('TẠM DỪNG') || name.includes('SUPPRESSED')) return 'Chặn bán (Sự cố)'
  return name
}

export const fmtVnd = fmtVndUnified

export const fmtBn = fmtBnUnified

export const getInitials = (name = '') => {
  const cleaned = name
    .replace(/Nguyễn|Trần|Lê|Phạm|Hoàng|Đỗ|Vũ|Võ|Phan|Bùi|Đặng|Dương|Ngô|Lý/g, '')
    .trim()
  const parts = (cleaned || name).split(/\s+/).filter(Boolean)
  if (parts.length >= 2) return (parts[parts.length - 2][0] + parts[parts.length - 1][0]).toUpperCase()
  return (parts[0] || 'VB').slice(0, 2).toUpperCase()
}

export const avatarColor = (seed = '') => {
  const colors = ['#254774', '#435c7b', '#365b82', '#52657b']
  let sum = 0
  for (let i = 0; i < seed.length; i++) sum += seed.charCodeAt(i)
  return colors[sum % colors.length]
}

/* ================= REUSABLE PRIMITIVES ================= */
export function PageTabs({ tabs = [], activeKey, onChange, right = null, className = '' }) {
  return (
    <div className={`flex flex-wrap items-center justify-between gap-3 border-b ${className}`} style={{ borderColor: T.cardBorder }}>
      <div className="vab-page-tabs border-b-0">
        {tabs.map((t) => {
          const Icon = t.icon
          const active = activeKey === t.key
          return (
            <button
              key={t.key}
              type="button"
              aria-pressed={active}
              onClick={() => onChange?.(t.key)}
              className={`vab-page-tab ${active ? 'is-active' : ''}`}
            >
              {Icon && <Icon className="w-4 h-4 shrink-0" />}
              <span>{t.label}</span>
              {t.count !== undefined && t.count !== null && (
                <span className="vab-page-tab-cnt">{t.count}</span>
              )}
            </button>
          )
        })}
      </div>
      {right && <div className="flex items-center gap-2 flex-wrap pb-2">{right}</div>}
    </div>
  )
}

export function SectionCard({ title, subtitle, action, accent = true, children, className = '', bodyClassName = 'px-5 pb-5 pt-2' }) {
  return (
    <div
      className={`bg-white rounded-xl border overflow-hidden ${className}`}
      style={{ borderColor: T.cardBorder }}
    >
      {(title || action) && (
        <div className="px-5 pt-4 pb-2.5 flex flex-wrap items-center justify-between gap-2.5 sm:gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2 min-w-0">
              {accent && (
                <span className="w-1 h-4 rounded-xs shrink-0" style={{ backgroundColor: T.primary }} />
              )}
              {title && (
                <h3 className="text-[15px] font-bold tracking-tight truncate" style={{ color: T.textHeading }}>
                  {title}
                </h3>
              )}
            </div>
            {subtitle && (
              <p className="text-[12.5px] mt-0.5 truncate" style={{ color: T.textMuted, paddingLeft: accent ? 12 : 0 }}>
                {subtitle}
              </p>
            )}
          </div>
          {action && <div className="shrink-0 max-w-full">{action}</div>}
        </div>
      )}
      <div className={bodyClassName}>{children}</div>
    </div>
  )
}

export function KpiCard({ label, value, unit, delta, compare, pill, pillTone = 'success', icon: Icon, urgent = false, compact = false, onClick }) {
  const rawDelta = String(delta || '').trim()
  const cleanDelta = rawDelta.replace(/^[↗↘]\s*/, '')
  const isNeg = cleanDelta.startsWith('-') || pillTone === 'error'
  const isAlertPill = pillTone === 'error' || pillTone === 'warning'
  const showArrow = !isAlertPill && (cleanDelta.startsWith('+') || cleanDelta.startsWith('-'))
  const tones = {
    success: { bg: T.successBg, fg: T.successDark },
    error: { bg: T.errorBg, fg: T.errorDark },
    warning: { bg: T.warningBg, fg: T.warning },
    purple: { bg: T.purpleBg, fg: T.purple },
    blue: { bg: T.blueBg, fg: T.blue },
  }
  const tone = tones[pillTone] || tones.success
  return (
    <div
      onClick={onClick}
      role={onClick ? 'button' : undefined}
      tabIndex={onClick ? 0 : undefined}
      onKeyDown={onClick ? (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onClick() } } : undefined}
      className={`bg-white rounded-xl border transition min-w-0 flex flex-col justify-between ${compact ? 'px-3.5 py-3' : 'px-4 py-3.5'} ${onClick ? 'cursor-pointer hover:border-[#1e4485]/40' : ''}`}
      style={{
        borderColor: T.cardBorder,
      }}
    >
      <div className="flex items-center justify-between gap-2 mb-2 min-h-[20px]">
        <span className="text-[12.5px] font-semibold leading-snug truncate" title={label} style={{ color: T.textSecondary }}>
          {label}
        </span>
        {Icon && (
          <span
            className="w-6 h-6 rounded-md flex items-center justify-center shrink-0"
            style={{ color: urgent || isAlertPill ? tone.fg : T.textMuted }}
          >
            <Icon className="w-3.5 h-3.5" />
          </span>
        )}
      </div>
      <div className="flex items-baseline gap-1 flex-wrap">
        <span className={`${compact ? 'text-[22px]' : 'text-[24px]'} font-bold tabular-nums tracking-tight leading-none`} style={{ color: T.textHeading }}>
          {value}
        </span>
        {unit && (
          <span className="text-[12.5px] font-medium" style={{ color: T.textMuted }}>
            {unit}
          </span>
        )}
      </div>
      {(cleanDelta || compare || pill) && (
        <div className="mt-2 flex items-center gap-1.5 min-w-0 flex-nowrap">
          {cleanDelta && (
            <span
              className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md text-[12px] font-semibold shrink-0 whitespace-nowrap tabular-nums"
              style={{
                backgroundColor: isAlertPill ? tone.bg : undefined,
                color: isAlertPill ? tone.fg : isNeg ? T.errorDark : T.successDark,
              }}
            >
              {showArrow ? `${cleanDelta.startsWith('-') ? '↓' : '↑'} ${cleanDelta}` : cleanDelta}
            </span>
          )}
          {compare && (
            <span className="text-[12px] truncate min-w-0" title={compare} style={{ color: T.textMuted }}>
              {compare}
            </span>
          )}
          {!cleanDelta && pill && (
            <span
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[12px] font-semibold shrink-0 whitespace-nowrap"
              style={{ backgroundColor: tone.bg, color: tone.fg }}
            >
              {pill}
            </span>
          )}
        </div>
      )}
    </div>
  )
}

export function SegmentPill({ segment }) {
  return (
    <span className="inline-flex px-2 py-0.5 rounded-md text-[12px] font-semibold whitespace-nowrap"
      style={{ backgroundColor: T.grayBg, color: T.grayText }}>
      {segment}
    </span>
  )
}

export function SvgDonut({ data, centerLabel = 'Tổng', centerValue = null, centerUnit = '', size = 148, strokeWidth = 18 }) {
  const total = data.reduce((acc, d) => acc + Number(d.value || 0), 0)
  const radius = (size - strokeWidth) / 2
  const circumference = 2 * Math.PI * radius
  let cumulative = 0
  const displayVal = centerValue !== null ? String(centerValue) : total.toLocaleString('vi-VN')
  const innerDiameter = Math.max(48, size - strokeWidth * 2 - 12)
  const valFontSize =
    displayVal.length >= 8 ? Math.min(14, Math.floor(innerDiameter / 5.4))
    : displayVal.length >= 6 ? Math.min(16, Math.floor(innerDiameter / 4.8))
    : Math.min(20, Math.floor(innerDiameter / 4))

  return (
    <div className="relative flex items-center justify-center shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke={T.divider} strokeWidth={strokeWidth} />
        {total > 0 &&
          data.map((d, i) => {
            const pct = Number(d.value || 0) / total
            const dash = pct * circumference
            const offset = -cumulative * circumference
            cumulative += pct
            return (
              <circle
                key={d.name || i}
                cx={size / 2}
                cy={size / 2}
                r={radius}
                fill="none"
                stroke={d.color || PALETTE[i % PALETTE.length]}
                strokeWidth={strokeWidth}
                strokeDasharray={`${Math.max(dash - 1.5, 0)} ${circumference}`}
                strokeDashoffset={offset}
                transform={`rotate(-90 ${size / 2} ${size / 2})`}
              />
            )
          })}
      </svg>
      <div
        className="absolute flex flex-col items-center justify-center text-center pointer-events-none px-1"
        style={{ maxWidth: innerDiameter }}
      >
        {centerLabel && (
          <span className="text-[11.5px] font-medium leading-tight truncate max-w-full" style={{ color: T.textMuted }}>
            {centerLabel}
          </span>
        )}
        <span
          className="font-bold tabular-nums leading-tight mt-0.5 whitespace-nowrap"
          style={{ color: T.textHeading, fontSize: `${valFontSize}px` }}
        >
          {displayVal}
        </span>
        {centerUnit && (
          <span className="text-[11.5px] font-medium leading-tight" style={{ color: T.textMuted }}>
            {centerUnit}
          </span>
        )}
      </div>
    </div>
  )
}

export function AiMatchRing({ score, color, trackColor, label = 'Điểm ưu tiên' }) {
  const r = 27
  const c = 2 * Math.PI * r
  const dash = (Math.max(0, Math.min(100, score)) / 100) * c
  return (
    <div className="text-center shrink-0">
      <div className="text-xs font-extrabold tracking-widest uppercase mb-1" style={{ color }}>
        {label}
      </div>
      <div className="relative w-[66px] h-[66px] flex items-center justify-center mx-auto">
        <svg width="66" height="66" viewBox="0 0 66 66">
          <circle cx="33" cy="33" r={r} stroke={trackColor} strokeWidth="6" fill="none" />
          <circle
            cx="33"
            cy="33"
            r={r}
            stroke={color}
            strokeWidth="6"
            fill="none"
            strokeDasharray={`${dash} ${c}`}
            strokeLinecap="round"
            transform="rotate(-90 33 33)"
          />
        </svg>
        <div className="absolute text-[15px] font-extrabold tabular-nums" style={{ color }}>
          {score}<span className="text-[10px]">/100</span>
        </div>
      </div>
    </div>
  )
}
