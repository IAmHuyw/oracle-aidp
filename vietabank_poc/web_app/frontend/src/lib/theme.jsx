import React, { createContext, useContext, useEffect, useState } from 'react'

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
}

export const PALETTE = ['#1e4485', '#ec2227', '#0f9d68', '#0284c7', '#6d48c7', '#d97706']

export const NBA_LABELS = {
  SERVICE_RECOVERY: 'Xử lý sự cố (Dừng bán)',
  POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO: 'Hỏi thăm sau 48h & Mở lại NBO',
  PROACTIVE_RETENTION_CALL: 'Gọi giữ chân đáo hạn',
  STANDARD_SALES_OUTREACH: 'Tư vấn bán chéo',
}

export const CARD_STATUS_LABELS = {
  ACTIVE: 'Đang hoạt động',
  LOCKED_ATM_RETAINED: 'Tạm khóa (Nuốt thẻ ATM)',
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
  CONFIRMED_BY_RM: 'RM đã xác nhận',
  NEW: 'Mới tạo',
  CONTACTED: 'Đã liên hệ',
  CONVERTED: 'Đã chốt',
  CLOSED: 'Đã đóng',
}

export function ConfirmModal({ open, title, message, confirmLabel = 'Xác nhận', danger = false, onCancel, onConfirm }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-[2px]" onClick={onCancel} />
      <div
        className="relative z-10 w-full max-w-sm rounded-2xl border shadow-2xl overflow-hidden"
        style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
      >
        <div className="px-5 py-4 space-y-1.5">
          <h3 className="text-[14.5px] font-extrabold" style={{ color: T.textHeading }}>
            {title}
          </h3>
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
      </div>
    </div>
  )
}

export const ROLE_LABELS = {
  HO_ADMIN: 'Quản trị Hội sở',
  BRANCH_MANAGER: 'Quản lý Chi nhánh',
  BRANCH_RM: 'Chuyên viên QHKH',
  BRANCH_TELESALES: 'Telesales / CSKH',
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
      else if (k === 'COOLING_OFF_PASSED' && v === 'TRUE') badges.push({ label: 'Đã qua 48h hạ nhiệt', tone: 'success' })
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

export const fmtVnd = (n) => {
  const num = Number(n || 0)
  if (Math.abs(num) >= 1e9) return `${(num / 1e9).toFixed(2)} tỷ`
  if (Math.abs(num) >= 1e6) return `${(num / 1e6).toFixed(1)} tr`
  return `${num.toLocaleString('vi-VN')} đ`
}

export const fmtBn = (n) => `${(Number(n || 0) / 1e9).toFixed(2)}`

export const getInitials = (name = '') => {
  const cleaned = name
    .replace(/Nguyễn|Trần|Lê|Phạm|Hoàng|Đỗ|Vũ|Võ|Phan|Bùi|Đặng|Dương|Ngô|Lý/g, '')
    .trim()
  const parts = (cleaned || name).split(/\s+/).filter(Boolean)
  if (parts.length >= 2) return (parts[parts.length - 2][0] + parts[parts.length - 1][0]).toUpperCase()
  return (parts[0] || 'VB').slice(0, 2).toUpperCase()
}

export const avatarColor = (seed = '') => {
  const colors = ['#1e4485', '#ec2227', '#0f9d68', '#0284c7', '#6d48c7', '#153366']
  let sum = 0
  for (let i = 0; i < seed.length; i++) sum += seed.charCodeAt(i)
  return colors[sum % colors.length]
}

/* ================= REUSABLE PRIMITIVES ================= */
export function SectionCard({ title, subtitle, action, accent = true, children, className = '', bodyClassName = 'px-5 pb-5 pt-2' }) {
  return (
    <div
      className={`bg-white rounded-2xl border overflow-hidden ${className}`}
      style={{ borderColor: T.cardBorder }}
    >
      {(title || action) && (
        <div className="px-4 pt-3.5 pb-2.5 flex items-center justify-between gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2 min-w-0">
              {accent && (
                <span className="w-1 h-4 rounded-xs shrink-0" style={{ backgroundColor: T.primary }} />
              )}
              {title && (
                <h3 className="text-[14.5px] font-extrabold tracking-tight truncate" style={{ color: T.textHeading }}>
                  {title}
                </h3>
              )}
            </div>
            {subtitle && (
              <p className="text-xs mt-0.5 truncate" style={{ color: T.textMuted, paddingLeft: accent ? 12 : 0 }}>
                {subtitle}
              </p>
            )}
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </div>
      )}
      <div className={bodyClassName}>{children}</div>
    </div>
  )
}

export function KpiCard({ label, value, unit, delta, compare, pill, pillTone = 'success', topColor, iconBg, iconColor, icon: Icon, urgent = false, compact = false, onClick }) {
  const { isDark } = useTheme()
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
  const resolvedIconBg = isDark ? 'rgba(148, 163, 184, 0.14)' : iconBg
  const resolvedIconColor = isDark && (iconColor === '#1e4485' || iconColor === '#0e2248') ? '#60a5fa' : iconColor
  return (
    <div
      onClick={onClick}
      className={`bg-white rounded-xl border transition min-w-0 flex flex-col justify-between ${compact ? 'px-3 py-2.5' : 'px-3.5 py-3'} ${onClick ? 'cursor-pointer hover:shadow-sm' : ''}`}
      style={{
        borderColor: T.cardBorder,
        borderTopWidth: 3,
        borderTopColor: topColor,
        boxShadow: urgent ? '0 4px 12px rgba(208,86,63,0.08)' : undefined,
      }}
    >
      <div className="flex items-center justify-between gap-2 mb-1.5">
        <span className={`lbl leading-snug truncate ${compact ? 'text-[10.5px]' : 'text-[11px]'}`}>{label}</span>
        {Icon && (
          <span
            className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0"
            style={{ backgroundColor: resolvedIconBg, color: resolvedIconColor }}
          >
            <Icon className="w-3.5 h-3.5" />
          </span>
        )}
      </div>
      <div className="flex items-baseline gap-1 flex-wrap">
        <span className={`${compact ? 'text-[22px]' : 'text-[26px]'} font-extrabold tabular-nums tracking-tight leading-none`} style={{ color: T.textHeading }}>
          {value}
        </span>
        {unit && (
          <span className="text-xs font-semibold" style={{ color: T.textMuted }}>
            {unit}
          </span>
        )}
      </div>
      {(cleanDelta || compare || pill) && (
        <div className="mt-2 flex items-center gap-1.5 min-w-0">
          {cleanDelta && (
            <span
              className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md text-[11px] font-bold shrink-0 whitespace-nowrap"
              style={{
                backgroundColor: isAlertPill ? tone.bg : isNeg ? T.errorBg : T.successBg,
                color: isAlertPill ? tone.fg : isNeg ? T.errorDark : T.successDark,
              }}
            >
              {showArrow ? `${cleanDelta.startsWith('-') ? '↘' : '↗'} ${cleanDelta}` : cleanDelta}
            </span>
          )}
          {compare && (
            <span className="text-[11px] truncate min-w-0" title={compare} style={{ color: T.textMuted }}>
              {compare}
            </span>
          )}
          {!cleanDelta && pill && (
            <span
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-bold shrink-0 whitespace-nowrap"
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
  const styles = {
    Priority: { bg: T.warningBg, fg: T.warning, dot: T.warning, border: 'rgba(169,116,14,0.2)' },
    Affluent: { bg: T.successBg, fg: T.successDark, dot: T.success, border: 'rgba(31,157,107,0.2)' },
    SME: { bg: T.purpleBg, fg: T.purple, dot: T.purple, border: 'rgba(124,77,196,0.2)' },
    Mass: { bg: T.blueBg, fg: T.blue, dot: T.blue, border: 'rgba(59,111,196,0.2)' },
  }
  const s = styles[segment] || styles.Mass
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold whitespace-nowrap"
      style={{ backgroundColor: s.bg, color: s.fg, border: `1px solid ${s.border}` }}
    >
      <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: s.dot }} />
      {segment}
    </span>
  )
}

export function SvgDonut({ data, centerLabel = 'TỔNG SỐ', centerValue = null, centerUnit = '', size = 148, strokeWidth = 22 }) {
  const total = data.reduce((acc, d) => acc + Number(d.value || 0), 0)
  const radius = (size - strokeWidth) / 2
  const circumference = 2 * Math.PI * radius
  let cumulative = 0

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
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none">
        <span className="text-[9.5px] font-bold uppercase tracking-wider" style={{ color: T.textMuted }}>
          {centerLabel}
        </span>
        <span className="text-[20px] font-extrabold tabular-nums leading-tight mt-0.5" style={{ color: T.textHeading }}>
          {centerValue !== null ? centerValue : total.toLocaleString('vi-VN')}
        </span>
        {centerUnit && (
          <span className="text-[9.5px] font-semibold" style={{ color: T.textMuted }}>
            {centerUnit}
          </span>
        )}
      </div>
    </div>
  )
}

export function AiMatchRing({ score, color, trackColor, label = 'AI MATCH' }) {
  const r = 27
  const c = 2 * Math.PI * r
  const dash = (Math.max(0, Math.min(100, score)) / 100) * c
  return (
    <div className="text-center shrink-0">
      <div className="text-[9.5px] font-extrabold tracking-widest uppercase mb-1" style={{ color }}>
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
          {score}%
        </div>
      </div>
    </div>
  )
}

export function Sparkline({ color = T.primary, up = true, width = 76, height = 20 }) {
  const pts = up ? '0,16 14,13 28,11 42,12 56,7 76,3' : '0,3 14,6 28,5 42,10 56,11 76,16'
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} className="block opacity-85">
      <polyline points={pts} fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
