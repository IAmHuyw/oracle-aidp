import React, { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  ArrowUpRight,
  BookOpen,
  Briefcase,
  CheckCircle2,
  Clock,
  CreditCard,
  Database,
  FileCheck2,
  FileText,
  Gauge,
  Landmark,
  Lock,
  PlusCircle,
  RefreshCw,
  Search,
  Send,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  TrendingUp,
  UserCheck,
  Users,
  Wallet,
  X,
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
import { api } from './api'

/* ================= DESIGN TOKENS (Template Warm Executive System) ================= */
const T = {
  primary: '#f2a024',
  primaryDark: '#bd7d10',
  primaryLight: '#fbeccd',
  sidebarBg: '#1a1410',
  sidebarBorder: 'rgba(255,255,255,0.09)',
  pageBg: '#f5f1ea',
  cardBg: '#ffffff',
  cardBorder: '#ece5d9',
  cardHover: '#faf7f1',
  divider: '#f3eee4',
  warmBg: '#faf7f1',
  deepWarmBg: '#faf8f3',
  textHeading: '#2a241e',
  textBody: '#3a342c',
  textSecondary: '#6a6052',
  textMuted: '#8a8175',
  textLight: '#a89e8d',
  success: '#1f9d6b',
  successDark: '#1a6e4a',
  successBg: '#e3f3ea',
  error: '#d0563f',
  errorDark: '#c0492f',
  errorBg: '#fbe7e1',
  warning: '#a9740e',
  warningBg: '#fbeccd',
  blue: '#3b6fc4',
  blueBg: '#e6eefb',
  purple: '#7c4dc4',
  purpleBg: '#f0e8fa',
  teal: '#0d9488',
  tealBg: '#d9f1ee',
  gold: '#9a7d13',
  goldBg: '#f6efce',
}

const PALETTE = ['#1f9d6b', '#0d9488', '#f2a024', '#3b6fc4', '#7c4dc4', '#d0563f']

const NBA_LABELS = {
  SERVICE_RECOVERY: 'Xử lý sự cố (Dừng bán)',
  POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO: 'Hỏi thăm sau 48h & Mở lại NBO',
  PROACTIVE_RETENTION_CALL: 'Gọi giữ chân đáo hạn',
  STANDARD_SALES_OUTREACH: 'Tư vấn bán chéo',
}

const shortNboLabel = (name = '') => {
  if (name.includes('Visa Platinum')) return 'Visa Platinum'
  if (name.includes('Visa Classic')) return 'Visa Classic'
  if (name.includes('Tiết kiệm Trực tuyến')) return 'Tiết kiệm Online'
  if (name.includes('Tái tục')) return 'Tái tục TK Priority'
  if (name.includes('Nâng hạn mức')) return 'Nâng hạn mức thẻ'
  if (name.includes('TẠM DỪNG') || name.includes('SUPPRESSED')) return 'Chặn bán (Sự cố)'
  return name
}

const fmtVnd = (n) => {
  const num = Number(n || 0)
  if (Math.abs(num) >= 1e9) return `${(num / 1e9).toFixed(2)} tỷ`
  if (Math.abs(num) >= 1e6) return `${(num / 1e6).toFixed(1)} tr`
  return `${num.toLocaleString('vi-VN')} đ`
}

const getInitials = (name = '') => {
  const cleaned = name
    .replace(/Nguyễn|Trần|Lê|Phạm|Hoàng|Đỗ|Vũ|Võ|Phan|Bùi|Đặng|Dương|Ngô|Lý/g, '')
    .trim()
  const parts = (cleaned || name).split(/\s+/).filter(Boolean)
  if (parts.length >= 2) return (parts[parts.length - 2][0] + parts[parts.length - 1][0]).toUpperCase()
  return (parts[0] || 'VB').slice(0, 2).toUpperCase()
}

const avatarColor = (seed = '') => {
  const colors = ['#f2a024', '#3b6fc4', '#1f9d6b', '#9a7d13', '#d0563f', '#7c4dc4']
  let sum = 0
  for (let i = 0; i < seed.length; i++) sum += seed.charCodeAt(i)
  return colors[sum % colors.length]
}

/* ================= REUSABLE TEMPLATE PRIMITIVES ================= */
function SectionCard({ title, subtitle, action, accent = true, children, className = '', bodyClassName = 'p-4 pt-1' }) {
  return (
    <div
      className={`bg-white rounded-2xl border overflow-hidden ${className}`}
      style={{ borderColor: T.cardBorder }}
    >
      {(title || action) && (
        <div className="px-4.5 pt-4 pb-2.5 flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2 min-w-0">
              {accent && (
                <span
                  className="w-1 h-4.5 rounded-xs shrink-0"
                  style={{ backgroundColor: T.primary }}
                />
              )}
              {title && (
                <h3
                  className="text-[15px] font-extrabold tracking-tight truncate"
                  style={{ color: T.textHeading }}
                >
                  {title}
                </h3>
              )}
            </div>
            {subtitle && (
              <p
                className="text-xs mt-0.5 truncate"
                style={{ color: T.textMuted, paddingLeft: accent ? 12 : 0 }}
              >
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

function KpiCard({ label, value, unit, pill, pillTone = 'success', topColor, iconBg, iconColor, icon: Icon, onClick }) {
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
      className={`bg-white rounded-[14px] border p-3.5 transition ${
        onClick ? 'cursor-pointer hover:shadow-sm' : ''
      }`}
      style={{
        borderColor: T.cardBorder,
        borderTopWidth: 3,
        borderTopColor: topColor,
      }}
    >
      <div className="flex items-start justify-between gap-2 mb-2">
        <span className="lbl leading-snug line-clamp-1">{label}</span>
        <span
          className="w-7.5 h-7.5 rounded-lg flex items-center justify-center shrink-0"
          style={{ backgroundColor: iconBg, color: iconColor }}
        >
          <Icon className="w-4 h-4" />
        </span>
      </div>
      <div className="flex items-baseline gap-1.5 flex-wrap">
        <span className="text-[24px] font-extrabold tabular-nums leading-tight" style={{ color: T.textHeading }}>
          {value}
        </span>
        {unit && (
          <span className="text-xs font-medium" style={{ color: T.textMuted }}>
            {unit}
          </span>
        )}
      </div>
      {pill && (
        <div className="mt-2.5 flex items-center gap-1.5">
          <span
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-bold"
            style={{ backgroundColor: tone.bg, color: tone.fg }}
          >
            {pill}
          </span>
        </div>
      )}
    </div>
  )
}

function SegmentPill({ segment }) {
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

function SvgDonut({ data, centerLabel = 'TỔNG SỐ', size = 148, strokeWidth = 22 }) {
  const total = data.reduce((acc, d) => acc + Number(d.value || 0), 0)
  const radius = (size - strokeWidth) / 2
  const circumference = 2 * Math.PI * radius
  let cumulative = 0

  return (
    <div className="relative flex items-center justify-center shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={T.divider}
          strokeWidth={strokeWidth}
        />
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
        <span className="text-[10px] font-bold uppercase tracking-wider" style={{ color: T.textMuted }}>
          {centerLabel}
        </span>
        <span className="text-[22px] font-extrabold tabular-nums leading-tight mt-0.5" style={{ color: T.textHeading }}>
          {total.toLocaleString('vi-VN')}
        </span>
      </div>
    </div>
  )
}

function AiMatchRing({ score, color, trackColor, label = 'AI MATCH' }) {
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

function MarkdownText({ text }) {
  if (!text) return null
  return (
    <div className="space-y-1.5 text-[12.5px] leading-relaxed" style={{ color: T.textBody }}>
      {text.split('\n').map((line, i) => {
        if (!line.trim()) return <div key={i} className="h-1" />
        const html = line
          .replace(/\*\*(.+?)\*\*/g, '<strong style="color:#2a241e">$1</strong>')
          .replace(/\*(.+?)\*/g, '<em style="color:#6a6052">$1</em>')
          .replace(
            /`([^`]+)`/g,
            '<code style="padding:1px 5px;border-radius:4px;background:#efece6;font-size:11.5px;color:#2a241e;font-weight:600">$1</code>'
          )
        return <p key={i} dangerouslySetInnerHTML={{ __html: html }} />
      })}
    </div>
  )
}

/* ================= MAIN APP ================= */
export default function App() {
  const [tab, setTab] = useState('dashboard') // dashboard | list | c360 | governance
  const [c360SubTab, setC360SubTab] = useState('assets') // assets | timeline
  const [users, setUsers] = useState([])
  const [username, setUsername] = useState('admin_vietabank')
  const [status, setStatus] = useState(null)
  const [dashboard, setDashboard] = useState(null)
  const [customers, setCustomers] = useState([])
  const [selectedCif, setSelectedCif] = useState('200001')
  const [customerDetail, setCustomerDetail] = useState(null)
  const [detailError, setDetailError] = useState(null)
  const [leads, setLeads] = useState([])
  const [policies, setPolicies] = useState([])
  const [policySearch, setPolicySearch] = useState('')

  const [search, setSearch] = useState('')
  const [segmentFilter, setSegmentFilter] = useState('ALL')
  const [suppressedOnly, setSuppressedOnly] = useState(false)

  const [chatHistory, setChatHistory] = useState([])
  const [question, setQuestion] = useState('')
  const [chatLoading, setChatLoading] = useState(false)

  const [showShareModal, setShowShareModal] = useState(false)
  const [shareText, setShareText] = useState('')
  const [shareName, setShareName] = useState('user01_vietabank_nbo_share')
  const [shareMsg, setShareMsg] = useState(null)

  const [leadModal, setLeadModal] = useState(null)
  const [leadSaving, setLeadSaving] = useState(false)
  const [toast, setToast] = useState(null)

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3500)
  }

  const loadMeta = async () => {
    const [st, us, pol] = await Promise.all([api.getStatus(), api.getUsers(), api.getPolicies()])
    setStatus(st)
    setUsers(us.users || [])
    setPolicies(pol.articles || [])
  }

  const loadWorkspaceData = async (u = username) => {
    const [dash, custs, lds] = await Promise.all([
      api.getDashboard(u),
      api.listCustomers({
        username: u,
        search,
        segment: segmentFilter,
        suppressed_only: suppressedOnly,
      }),
      api.listLeads(u),
    ])
    setDashboard(dash)
    setCustomers(custs.customers || [])
    setLeads(lds.leads || [])
  }

  const loadCustomer = async (cif, u = username) => {
    setSelectedCif(String(cif))
    setDetailError(null)
    setChatHistory([])
    try {
      const d = await api.getCustomer(cif, u)
      setCustomerDetail(d)
    } catch (err) {
      setCustomerDetail(null)
      setDetailError(err.message)
    }
  }

  useEffect(() => {
    loadMeta()
  }, [])

  useEffect(() => {
    loadWorkspaceData(username)
    loadCustomer(selectedCif, username)
  }, [username])

  useEffect(() => {
    const t = setTimeout(() => {
      api
        .listCustomers({
          username,
          search,
          segment: segmentFilter,
          suppressed_only: suppressedOnly,
        })
        .then((res) => setCustomers(res.customers || []))
    }, 180)
    return () => clearTimeout(t)
  }, [search, segmentFilter, suppressedOnly])

  const currentUser = users.find((u) => u.username === username) || {
    username,
    role_name: 'HO_ADMIN',
    branch_id: 'ALL',
    can_view_pii: 1,
  }

  const handleAskAi = async (qText) => {
    const q = (qText ?? question).trim()
    if (!q || !selectedCif) return
    setQuestion('')
    setChatHistory((prev) => [...prev, { role: 'user', content: q }])
    setChatLoading(true)
    try {
      const res = await api.chatAi(selectedCif, q, username)
      setChatHistory((prev) => [...prev, { role: 'assistant', ...res }])
    } catch (err) {
      setChatHistory((prev) => [...prev, { role: 'error', content: err.message }])
    } finally {
      setChatLoading(false)
    }
  }

  const handleConfirmLead = async () => {
    if (!leadModal) return
    setLeadSaving(true)
    try {
      const res = await api.createLead({
        cif: String(leadModal.cif),
        username,
        product_code: leadModal.product_code || '',
        product_name: leadModal.product_name || '',
        notes: leadModal.notes || '',
      })
      showToast(`Đã tạo Lead ${res.lead.lead_id} cho ${leadModal.full_name}`)
      setLeadModal(null)
      await loadWorkspaceData(username)
    } catch (err) {
      showToast(err.message, 'error')
    } finally {
      setLeadSaving(false)
    }
  }

  const handleDeleteLead = async (leadId) => {
    await api.deleteLead(leadId)
    showToast(`Đã xóa Lead ${leadId}`)
    await loadWorkspaceData(username)
  }

  const handleConnectAidp = async () => {
    setShareMsg(null)
    try {
      const st = await api.connectAidp(shareText, shareName)
      setStatus((prev) => ({ ...prev, ...st }))
      setShareMsg({ ok: st.mode === 'LIVE_AIDP_DELTA_SHARING', text: st.message })
      await loadWorkspaceData(username)
      await loadCustomer(selectedCif, username)
    } catch (err) {
      setShareMsg({ ok: false, text: err.message })
    }
  }

  const openCustomerIn360 = (cif) => {
    setTab('c360')
    loadCustomer(cif, username)
  }

  const filteredPolicies = useMemo(() => {
    const q = policySearch.trim().toLowerCase()
    if (!q) return policies
    return policies.filter(
      (p) => p.title.toLowerCase().includes(q) || p.content.toLowerCase().includes(q)
    )
  }, [policies, policySearch])

  const branchSorted = useMemo(() => {
    if (!dashboard?.branch_summary) return []
    return [...dashboard.branch_summary].sort(
      (a, b) => Number(b.total_assets_billion_vnd || 0) - Number(a.total_assets_billion_vnd || 0)
    )
  }, [dashboard])

  const maxBranchAssets = useMemo(
    () => Math.max(...branchSorted.map((b) => Number(b.total_assets_billion_vnd || 0)), 1),
    [branchSorted]
  )

  const navItems = [
    { key: 'dashboard', label: 'Executive Dashboard', icon: Gauge },
    { key: 'list', label: 'Customer List', icon: Users },
    { key: 'c360', label: 'Customer 360', icon: UserCheck },
    { key: 'governance', label: 'Leads & Governance', icon: Briefcase },
  ]

  const pageTitles = {
    dashboard: 'Executive Dashboard',
    list: 'Customer List',
    c360: 'Customer 360',
    governance: 'Leads & Governance',
  }

  return (
    <div className="h-screen w-screen overflow-hidden flex" style={{ backgroundColor: T.pageBg }}>
      {/* ================= LEFT OBSIDIAN SIDEBAR (248px) ================= */}
      <aside
        className="w-[248px] shrink-0 h-full flex flex-col select-none"
        style={{ backgroundColor: T.sidebarBg }}
      >
        {/* Brand Logo */}
        <div className="px-5 pt-5 pb-6 flex items-center gap-2.5">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center font-extrabold text-sm tracking-tight shadow-xs"
            style={{ backgroundColor: T.primary, color: '#1a1410' }}
          >
            VA
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-1.5">
              <span className="text-[17px] font-extrabold tracking-tight" style={{ color: T.primary }}>
                VietABank
              </span>
              <span className="text-[9.5px] font-bold px-1.5 py-0.5 rounded bg-white/10 text-amber-200/90">
                AIDP
              </span>
            </div>
            <div className="text-[10.5px] text-white/45 leading-tight">Customer 360 · AI Platform</div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 flex flex-col gap-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon
            const active = tab === item.key
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => setTab(item.key)}
                className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-[13.5px] transition text-left"
                style={{
                  backgroundColor: active ? 'rgba(242,160,36,0.12)' : 'transparent',
                  color: active ? '#ffffff' : 'rgba(255,255,255,0.74)',
                  fontWeight: active ? 600 : 500,
                  borderLeft: active ? `2px solid ${T.primary}` : '2px solid transparent',
                }}
              >
                <Icon
                  className="w-4 h-4 shrink-0"
                  style={{ color: active ? T.primary : 'rgba(255,255,255,0.68)' }}
                />
                <span className="truncate">{item.label}</span>
                {item.key === 'governance' && leads.length > 0 && (
                  <span
                    className="ml-auto text-[10px] font-bold px-1.5 py-0.5 rounded-full"
                    style={{ backgroundColor: 'rgba(242,160,36,0.2)', color: T.primary }}
                  >
                    {leads.length}
                  </span>
                )}
              </button>
            )
          })}

          {/* Quick Demo Personas */}
          <div className="mt-5 pt-4 px-2" style={{ borderTop: `1px solid ${T.sidebarBorder}` }}>
            <div className="text-[10px] font-bold uppercase tracking-wider text-white/40 mb-2 px-1.5">
              Golden Demo Cases
            </div>
            <div className="space-y-1">
              {[
                { cif: '200001', label: 'Nguyễn Minh Quân', tag: 'Chặn bán', dot: T.error },
                { cif: '200002', label: 'Trần Ngọc Lan Anh', tag: 'Đáo hạn', dot: T.primary },
                { cif: '200003', label: 'Phạm Đức Hải', tag: 'Sau 48h', dot: T.success },
              ].map((p) => (
                <button
                  key={p.cif}
                  type="button"
                  onClick={() => openCustomerIn360(p.cif)}
                  className="w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-left hover:bg-white/5 transition"
                >
                  <span className="w-1.5 h-1.5 rounded-full shrink-0" style={{ backgroundColor: p.dot }} />
                  <span className="text-[12px] text-white/80 truncate flex-1">{p.label}</span>
                  <span className="text-[10px] font-mono text-white/40">{p.cif}</span>
                </button>
              ))}
            </div>
          </div>
        </nav>

        {/* Bottom User Profile & RLS/Masking Switcher */}
        <div className="p-3.5 space-y-2.5" style={{ borderTop: `1px solid ${T.sidebarBorder}` }}>
          <div className="flex items-center gap-2.5">
            <div
              className="w-9 h-9 rounded-full flex items-center justify-center font-bold text-xs text-white shrink-0"
              style={{ backgroundColor: T.primary }}
            >
              {currentUser.username.slice(0, 2).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-[13px] font-semibold text-white truncate">{currentUser.username}</div>
              <div className="text-[11px] text-white/50 truncate">
                {currentUser.role_name} · {currentUser.branch_id}
                {currentUser.can_view_pii ? '' : ' · Che PII'}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-1.5 bg-white/8 border border-white/10 rounded-lg px-2.5 py-1.5">
            <Shield className="w-3.5 h-3.5 shrink-0" style={{ color: T.primary }} />
            <select
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full bg-transparent text-[11.5px] font-medium text-white/90 focus:outline-none cursor-pointer"
            >
              {users.map((u) => (
                <option key={u.username} value={u.username} className="text-slate-900">
                  {u.username} ({u.branch_id}{u.can_view_pii ? '' : ' · Che PII'})
                </option>
              ))}
            </select>
          </div>
        </div>
      </aside>

      {/* ================= MAIN WORKSPACE ================= */}
      <div className="flex-1 min-w-0 h-full flex flex-col overflow-hidden">
        {/* Top Header Bar */}
        <header
          className="shrink-0 px-7 pt-4 pb-3 flex items-center justify-between gap-4"
          style={{ backgroundColor: T.pageBg }}
        >
          <div className="min-w-0 flex items-center gap-3">
            {tab === 'c360' ? (
              <button
                type="button"
                onClick={() => setTab('list')}
                className="inline-flex items-center gap-1.5 text-[13px] font-medium transition hover:opacity-80"
                style={{ color: T.textSecondary }}
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                Quay lại trang Customer List
              </button>
            ) : (
              <h1
                className="text-[22px] font-extrabold tracking-tight truncate"
                style={{ color: T.textHeading }}
              >
                {pageTitles[tab]}
              </h1>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {/* Live OCI GenAI Pill */}
            <div
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11.5px] font-semibold border bg-white"
              style={{
                borderColor: status?.ai_mode === 'OCI_GENAI_LIVE' ? '#b8e4cf' : T.cardBorder,
                color: status?.ai_mode === 'OCI_GENAI_LIVE' ? T.successDark : T.textSecondary,
              }}
              title={status?.ai_model || 'Local RAG'}
            >
              <span
                className="w-1.5 h-1.5 rounded-full"
                style={{
                  backgroundColor: status?.ai_mode === 'OCI_GENAI_LIVE' ? T.success : T.primary,
                }}
              />
              {status?.ai_mode === 'OCI_GENAI_LIVE' ? 'OCI GenAI Live' : 'Local Policy RAG'}
            </div>

            {/* Live AIDP Delta Sharing Pill */}
            <button
              type="button"
              onClick={() => setShowShareModal(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11.5px] font-semibold border transition hover:shadow-xs"
              style={{
                backgroundColor:
                  status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? T.successBg : T.warningBg,
                borderColor:
                  status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? '#b8e4cf' : '#f0d296',
                color:
                  status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? T.successDark : T.warning,
              }}
            >
              <span
                className="w-1.5 h-1.5 rounded-full"
                style={{
                  backgroundColor:
                    status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? T.success : T.primary,
                }}
              />
              {status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? 'AIDP Live' : 'Nối AIDP (.share)'}
            </button>

            <button
              type="button"
              onClick={() => {
                loadMeta()
                loadWorkspaceData(username)
                if (tab === 'c360') loadCustomer(selectedCif, username)
                showToast('Đã đồng bộ dữ liệu mới nhất')
              }}
              className="p-2 rounded-lg bg-white border hover:bg-[#faf7f1] transition"
              style={{ borderColor: T.cardBorder, color: T.textSecondary }}
              title="Làm mới dữ liệu"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>
        </header>

        {/* Toast Notification */}
        {toast && (
          <div
            className="fixed bottom-5 right-5 z-50 px-4 py-2.5 rounded-xl shadow-lg text-xs font-semibold flex items-center gap-2 text-white fade-up"
            style={{ backgroundColor: toast.type === 'error' ? T.error : T.success }}
          >
            {toast.type === 'error' ? (
              <AlertTriangle className="w-4 h-4" />
            ) : (
              <CheckCircle2 className="w-4 h-4" />
            )}
            {toast.msg}
          </div>
        )}

        {/* Scrollable Content Canvas */}
        <main className="flex-1 overflow-y-auto px-7 pb-7">
          {/* ================= VIEW 1: EXECUTIVE DASHBOARD ================= */}
          {tab === 'dashboard' && dashboard && (
            <div className="space-y-4 fade-up">
              {/* Row 1: 6 Executive KPI Cards */}
              <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
                <KpiCard
                  label="TỔNG TÀI SẢN"
                  value={dashboard.kpis.total_assets_billion_vnd.toLocaleString('vi-VN')}
                  unit="tỷ VND"
                  pill={`Phạm vi ${currentUser.branch_id}`}
                  pillTone="success"
                  topColor={T.success}
                  iconBg={T.successBg}
                  iconColor={T.success}
                  icon={Wallet}
                />
                <KpiCard
                  label="KHÁCH HÀNG"
                  value={dashboard.kpis.total_customers}
                  unit="hồ sơ"
                  pill="100% hợp nhất CIF"
                  pillTone="success"
                  topColor={T.teal}
                  iconBg={T.tealBg}
                  iconColor={T.teal}
                  icon={Users}
                  onClick={() => setTab('list')}
                />
                <KpiCard
                  label="VISA PLATINUM"
                  value={dashboard.kpis.visa_platinum_eligible}
                  unit="KH đủ ĐK"
                  pill="Ưu tiên bán chéo"
                  pillTone="purple"
                  topColor={T.purple}
                  iconBg={T.purpleBg}
                  iconColor={T.purple}
                  icon={CreditCard}
                  onClick={() => {
                    setSegmentFilter('ALL')
                    setSuppressedOnly(false)
                    setTab('list')
                  }}
                />
                <KpiCard
                  label="ĐÁO HẠN ≤ 15D"
                  value={dashboard.kpis.maturing_15d_customers}
                  unit="sổ tiết kiệm"
                  pill="Gọi giữ chân ngay"
                  pillTone="warning"
                  topColor={T.primary}
                  iconBg={T.warningBg}
                  iconColor={T.warning}
                  icon={Clock}
                  onClick={() => openCustomerIn360('200002')}
                />
                <KpiCard
                  label="CHẶN BÁN"
                  value={dashboard.kpis.suppressed_customers}
                  unit="KH có sự cố"
                  pill="Khóa theo Điều 11"
                  pillTone="error"
                  topColor={T.error}
                  iconBg={T.errorBg}
                  iconColor={T.error}
                  icon={ShieldAlert}
                  onClick={() => {
                    setSuppressedOnly(true)
                    setTab('list')
                  }}
                />
                <KpiCard
                  label="LỆCH CORE–CRM"
                  value={dashboard.kpis.reconciliation_issues}
                  unit="ca bất thường"
                  pill="Kiểm soát Silver"
                  pillTone="blue"
                  topColor={T.blue}
                  iconBg={T.blueBg}
                  iconColor={T.blue}
                  icon={Database}
                  onClick={() => setTab('governance')}
                />
              </div>

              {/* Row 2: Branch Chart + NBO Business Opportunities Donut */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                <SectionCard
                  className="lg:col-span-7"
                  title="Tài sản & Khách hàng theo Chi nhánh"
                  subtitle="Dữ liệu tổng hợp trực tiếp từ bảng Gold trên Oracle AIDP"
                  action={
                    <span
                      className="text-[11px] font-semibold px-2.5 py-1 rounded-lg border"
                      style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
                    >
                      {dashboard.branch_summary.length} chi nhánh
                    </span>
                  }
                  bodyClassName="px-4 pb-4 pt-1"
                >
                  <div className="flex items-center gap-4 text-[11.5px] font-semibold mb-2 px-1" style={{ color: T.textSecondary }}>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: T.primary }} />
                      Tổng tài sản (tỷ)
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: T.success }} />
                      Số khách hàng
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: T.error }} />
                      Chặn bán
                    </span>
                  </div>
                  <div className="h-[222px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={dashboard.branch_summary} barGap={6}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#efe8dc" vertical={false} />
                        <XAxis
                          dataKey="branch_id"
                          tick={{ fontSize: 11.5, fill: T.textMuted, fontWeight: 600 }}
                          axisLine={{ stroke: T.cardBorder }}
                          tickLine={false}
                        />
                        <YAxis
                          tick={{ fontSize: 11, fill: T.textMuted }}
                          axisLine={false}
                          tickLine={false}
                        />
                        <Tooltip
                          contentStyle={{
                            borderRadius: 12,
                            border: `1px solid ${T.cardBorder}`,
                            fontSize: 12,
                            boxShadow: '0 8px 20px rgba(42,36,30,0.08)',
                          }}
                        />
                        <Bar
                          dataKey="total_assets_billion_vnd"
                          name="Tổng tài sản (tỷ)"
                          fill={T.primary}
                          radius={[6, 6, 0, 0]}
                          maxBarSize={28}
                          isAnimationActive={false}
                        />
                        <Bar
                          dataKey="total_customers"
                          name="Số khách hàng"
                          fill={T.success}
                          radius={[6, 6, 0, 0]}
                          maxBarSize={28}
                          isAnimationActive={false}
                        />
                        <Bar
                          dataKey="suppressed_customers"
                          name="Chặn bán"
                          fill={T.error}
                          radius={[6, 6, 0, 0]}
                          maxBarSize={22}
                          isAnimationActive={false}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </SectionCard>

                <SectionCard
                  className="lg:col-span-5"
                  title="Cơ hội kinh doanh (Phân bố NBO)"
                  subtitle="Đề xuất sản phẩm tối ưu trên toàn danh mục"
                  action={
                    <span
                      className="text-[11px] font-semibold px-2.5 py-1 rounded-lg border"
                      style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
                    >
                      Tổng số
                    </span>
                  }
                  bodyClassName="px-4 pb-4 pt-2 flex flex-col justify-between"
                >
                  <div className="flex items-center gap-5 py-2">
                    <SvgDonut
                      data={dashboard.nbo_dist.map((item, i) => ({
                        ...item,
                        color: PALETTE[i % PALETTE.length],
                      }))}
                      centerLabel="TỔNG KH"
                      size={152}
                      strokeWidth={22}
                    />
                    <div className="flex-1 min-w-0 space-y-2">
                      {dashboard.nbo_dist.map((item, i) => {
                        const pct = dashboard.kpis.total_customers
                          ? ((item.value / dashboard.kpis.total_customers) * 100).toFixed(1)
                          : '0.0'
                        return (
                          <div key={item.name} className="flex items-center gap-2 text-xs">
                            <span
                              className="w-2.5 h-2.5 rounded-full shrink-0"
                              style={{ backgroundColor: PALETTE[i % PALETTE.length] }}
                            />
                            <span className="truncate flex-1 font-medium" style={{ color: T.textBody }} title={item.name}>
                              {shortNboLabel(item.name)}
                            </span>
                            <span className="font-bold tabular-nums shrink-0" style={{ color: T.textHeading }}>
                              {item.value}
                            </span>
                            <span className="text-[11px] tabular-nums w-10 text-right shrink-0" style={{ color: T.textMuted }}>
                              ({pct}%)
                            </span>
                          </div>
                        )
                      })}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setTab('list')}
                    className="mt-2 pt-2.5 text-xs font-bold flex items-center justify-center gap-1 hover:opacity-80 transition"
                    style={{ borderTop: `1px solid ${T.divider}`, color: T.primaryDark }}
                  >
                    Xem danh sách chi tiết khách hàng <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                </SectionCard>
              </div>

              {/* Row 3: Segment Donut + Regional/Branch Horizontal Bars + AI Insights & Alerts LIVE */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                {/* Segment Distribution */}
                <SectionCard
                  className="lg:col-span-3"
                  title="Phân khúc khách hàng"
                  subtitle="Cơ cấu danh mục hiện tại"
                  bodyClassName="px-4 pb-4 pt-2 flex flex-col items-center"
                >
                  <SvgDonut
                    data={dashboard.segment_dist.map((s, i) => ({
                      ...s,
                      color: [T.blue, T.success, T.primary, T.purple][i % 4],
                    }))}
                    centerLabel="TỔNG"
                    size={134}
                    strokeWidth={20}
                  />
                  <div className="w-full mt-4 space-y-2">
                    {dashboard.segment_dist.map((s, i) => {
                      const pct = dashboard.kpis.total_customers
                        ? ((s.value / dashboard.kpis.total_customers) * 100).toFixed(1)
                        : '0'
                      const col = [T.blue, T.success, T.primary, T.purple][i % 4]
                      return (
                        <div key={s.name} className="flex items-center justify-between text-xs">
                          <div className="flex items-center gap-2">
                            <span className="w-2.5 h-2.5 rounded-xs" style={{ backgroundColor: col }} />
                            <span className="font-semibold" style={{ color: T.textHeading }}>
                              {s.name}
                            </span>
                          </div>
                          <div className="flex items-center gap-2 tabular-nums">
                            <span className="font-bold" style={{ color: T.textBody }}>
                              {s.value}
                            </span>
                            <span className="font-bold w-11 text-right" style={{ color: col }}>
                              {pct}%
                            </span>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </SectionCard>

                {/* Branch Horizontal Bars */}
                <SectionCard
                  className="lg:col-span-4"
                  title="Phân bố tài sản theo Chi nhánh"
                  subtitle="Xếp hạng theo tổng tài sản quản lý (tỷ VND)"
                  bodyClassName="px-4 pb-4 pt-2 space-y-3"
                >
                  {branchSorted.map((b, idx) => {
                    const widthPct = Math.max(
                      12,
                      Math.round((Number(b.total_assets_billion_vnd || 0) / maxBranchAssets) * 100)
                    )
                    const barColor = [T.primary, T.success, T.blue, T.teal, T.purple, '#9a7d13'][idx % 6]
                    return (
                      <div key={b.branch_id} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <div className="flex items-center gap-1.5 min-w-0">
                            <span className="font-bold truncate" style={{ color: T.textHeading }}>
                              {b.branch_name}
                            </span>
                            {idx === 0 && (
                              <span
                                className="text-[9.5px] font-extrabold px-1.5 py-0.5 rounded uppercase"
                                style={{ backgroundColor: T.warningBg, color: T.warning }}
                              >
                                TOP
                              </span>
                            )}
                          </div>
                          <div className="flex items-center gap-2 shrink-0 tabular-nums">
                            <span className="font-extrabold" style={{ color: T.textHeading }}>
                              {b.total_assets_billion_vnd} tỷ
                            </span>
                            <span className="text-[11px]" style={{ color: T.textMuted }}>
                              · {b.total_customers} KH
                            </span>
                          </div>
                        </div>
                        <div
                          className="h-5 rounded-md overflow-hidden flex items-center"
                          style={{ backgroundColor: T.divider }}
                        >
                          <div
                            className="h-full rounded-md flex items-center justify-end pr-2 text-[10.5px] font-bold text-white tabular-nums transition-all"
                            style={{ width: `${widthPct}%`, backgroundColor: barColor }}
                          >
                            {Math.round(
                              (Number(b.total_assets_billion_vnd || 0) /
                                Math.max(dashboard.kpis.total_assets_billion_vnd, 1)) *
                                100
                            )}
                            %
                          </div>
                        </div>
                      </div>
                    )
                  })}
                </SectionCard>

                {/* AI Insights & Alerts LIVE */}
                <SectionCard
                  className="lg:col-span-5"
                  title="AI Insights & Alerts"
                  subtitle="Cảnh báo & cơ hội trọng yếu theo thời gian thực"
                  action={
                    <span
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10.5px] font-extrabold"
                      style={{ backgroundColor: T.successBg, color: T.successDark }}
                    >
                      <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: T.success }} />
                      LIVE
                    </span>
                  }
                  bodyClassName="px-4 pb-4 pt-1 space-y-2.5"
                >
                  {[
                    {
                      badge: 'CHẶN BÁN · ĐIỀU 11',
                      tone: { bg: T.errorBg, fg: T.errorDark, iconBg: T.errorBg, iconFg: T.error },
                      icon: ShieldAlert,
                      title: 'CIF 200001 — Nguyễn Minh Quân (Affluent · HN01)',
                      desc: 'Đang có sự cố nuốt thẻ ATM (TS-20261125-001 · OPEN). Cấm chào bán, ưu tiên gọi xin lỗi & cấp lại thẻ.',
                      onClick: () => openCustomerIn360('200001'),
                    },
                    {
                      badge: 'CƠ HỘI PRIORITY',
                      tone: { bg: T.warningBg, fg: T.warning, iconBg: T.warningBg, iconFg: T.primaryDark },
                      icon: Sparkles,
                      title: 'CIF 200002 — Trần Ngọc Lan Anh (Priority · HCM01)',
                      desc: 'Sổ tiết kiệm 2,5 tỷ sắp đáo hạn sau 10 ngày. Gọi giữ chân + mời mở VietABank Visa Platinum.',
                      onClick: () => openCustomerIn360('200002'),
                    },
                    {
                      badge: 'MỞ LẠI TƯ VẤN · 48H',
                      tone: { bg: T.successBg, fg: T.successDark, iconBg: T.successBg, iconFg: T.success },
                      icon: TrendingUp,
                      title: 'CIF 200003 — Phạm Đức Hải (Affluent · HN01)',
                      desc: 'Sự cố thẻ đã đóng và qua 48 giờ hạ nhiệt theo Điều 12. Đủ điều kiện hỏi thăm & nối lại NBO.',
                      onClick: () => openCustomerIn360('200003'),
                    },
                  ].map((item) => {
                    const Icon = item.icon
                    return (
                      <button
                        key={item.title}
                        type="button"
                        onClick={item.onClick}
                        className="w-full text-left p-3 rounded-xl border transition hover:shadow-xs flex items-start gap-3"
                        style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
                      >
                        <span
                          className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 mt-0.5"
                          style={{ backgroundColor: item.tone.iconBg, color: item.tone.iconFg }}
                        >
                          <Icon className="w-4 h-4" />
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-2">
                            <span
                              className="text-[10px] font-extrabold uppercase tracking-wide"
                              style={{ color: item.tone.fg }}
                            >
                              {item.badge}
                            </span>
                            <ArrowUpRight className="w-3.5 h-3.5 shrink-0" style={{ color: T.textLight }} />
                          </div>
                          <div className="text-[13px] font-bold mt-0.5 truncate" style={{ color: T.textHeading }}>
                            {item.title}
                          </div>
                          <p className="text-[11.5px] leading-snug mt-0.5" style={{ color: T.textMuted }}>
                            {item.desc}
                          </p>
                        </div>
                      </button>
                    )
                  })}
                </SectionCard>
              </div>
            </div>
          )}

          {/* ================= VIEW 2: CUSTOMER LIST ================= */}
          {tab === 'list' && (
            <div className="space-y-4 fade-up">
              <SectionCard bodyClassName="p-0">
                {/* Filter Bar */}
                <div
                  className="p-4 flex flex-wrap items-center gap-3 justify-between"
                  style={{ borderBottom: `1px solid ${T.divider}` }}
                >
                  <div className="flex flex-wrap items-center gap-2.5 flex-1 min-w-[260px]">
                    <div className="relative flex-1 max-w-xs">
                      <Search
                        className="w-4 h-4 absolute left-3 top-2.5"
                        style={{ color: T.textLight }}
                      />
                      <input
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        placeholder="Tìm theo CIF, tên khách hàng..."
                        className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border bg-[#faf7f1] focus:bg-white focus:outline-none transition"
                        style={{ borderColor: T.cardBorder, color: T.textHeading }}
                      />
                    </div>

                    <div className="flex items-center gap-1 bg-[#faf7f1] p-1 rounded-xl border" style={{ borderColor: T.cardBorder }}>
                      {['ALL', 'Priority', 'Affluent', 'Mass', 'SME'].map((seg) => (
                        <button
                          key={seg}
                          type="button"
                          onClick={() => setSegmentFilter(seg)}
                          className="px-2.5 py-1 rounded-lg text-xs font-semibold transition"
                          style={{
                            backgroundColor: segmentFilter === seg ? '#ffffff' : 'transparent',
                            color: segmentFilter === seg ? T.textHeading : T.textMuted,
                            boxShadow: segmentFilter === seg ? '0 1px 2px rgba(0,0,0,0.06)' : 'none',
                          }}
                        >
                          {seg === 'ALL' ? 'Tất cả' : seg}
                        </button>
                      ))}
                    </div>

                    <label
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-semibold cursor-pointer select-none"
                      style={{
                        backgroundColor: suppressedOnly ? T.errorBg : '#ffffff',
                        borderColor: suppressedOnly ? '#eab7aa' : T.cardBorder,
                        color: suppressedOnly ? T.errorDark : T.textSecondary,
                      }}
                    >
                      <input
                        type="checkbox"
                        checked={suppressedOnly}
                        onChange={(e) => setSuppressedOnly(e.target.checked)}
                        className="accent-[#d0563f]"
                      />
                      Chỉ KH chặn bán
                    </label>
                  </div>

                  <div className="text-xs font-semibold" style={{ color: T.textMuted }}>
                    Hiển thị <span style={{ color: T.textHeading }}>{customers.length}</span> khách hàng
                  </div>
                </div>

                {/* Executive Data Table */}
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                        <th className="py-3 px-4 lbl">Khách hàng</th>
                        <th className="py-3 px-3 lbl">Phân khúc</th>
                        <th className="py-3 px-3 lbl">Chi nhánh · RM</th>
                        <th className="py-3 px-3 lbl text-right">Tổng tài sản</th>
                        <th className="py-3 px-3 lbl">Trạng thái</th>
                        <th className="py-3 px-3 lbl">Next Best Offer (NBO)</th>
                        <th className="py-3 px-4 lbl">Next Best Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {customers.map((c) => {
                        const isSuppressed = c.sales_suppressed === 1
                        const isMaturing =
                          c.days_to_next_maturity !== null &&
                          c.days_to_next_maturity >= 0 &&
                          c.days_to_next_maturity <= 15
                        return (
                          <tr
                            key={c.cif}
                            onClick={() => openCustomerIn360(c.cif)}
                            className="cursor-pointer transition hover:bg-[#faf7f1]"
                            style={{ borderBottom: `1px solid ${T.divider}` }}
                          >
                            <td className="py-3 px-4">
                              <div className="flex items-center gap-3">
                                <div
                                  className="w-9 h-9 rounded-full flex items-center justify-center text-xs font-bold text-white shrink-0"
                                  style={{ backgroundColor: avatarColor(c.full_name) }}
                                >
                                  {getInitials(c.full_name)}
                                </div>
                                <div className="min-w-0">
                                  <div className="text-[13px] font-bold truncate" style={{ color: T.textHeading }}>
                                    {c.full_name}
                                  </div>
                                  <div className="text-[11px] font-mono" style={{ color: T.textMuted }}>
                                    CIF {c.cif} · Hạng {c.credit_rating}
                                  </div>
                                </div>
                              </div>
                            </td>
                            <td className="py-3 px-3">
                              <SegmentPill segment={c.segment} />
                            </td>
                            <td className="py-3 px-3 text-xs">
                              <div className="font-semibold" style={{ color: T.textBody }}>
                                {c.branch_id}
                              </div>
                              <div className="text-[11px]" style={{ color: T.textMuted }}>
                                {c.rm_name}
                              </div>
                            </td>
                            <td className="py-3 px-3 text-right text-[13px] font-bold tabular-nums" style={{ color: T.textHeading }}>
                              {fmtVnd(c.total_assets)}
                            </td>
                            <td className="py-3 px-3">
                              {isSuppressed ? (
                                <span
                                  className="inline-flex items-center gap-1.5 text-xs font-bold"
                                  style={{ color: T.error }}
                                >
                                  <span
                                    className="w-2 h-2 rounded-full"
                                    style={{ backgroundColor: T.error, boxShadow: '0 0 0 3px rgba(208,86,63,0.18)' }}
                                  />
                                  Chặn bán
                                </span>
                              ) : isMaturing ? (
                                <span
                                  className="inline-flex items-center gap-1.5 text-xs font-bold"
                                  style={{ color: T.warning }}
                                >
                                  <span
                                    className="w-2 h-2 rounded-full"
                                    style={{ backgroundColor: T.primary, boxShadow: '0 0 0 3px rgba(242,160,36,0.22)' }}
                                  />
                                  Đáo hạn {c.days_to_next_maturity}d
                                </span>
                              ) : (
                                <span
                                  className="inline-flex items-center gap-1.5 text-xs font-semibold"
                                  style={{ color: T.successDark }}
                                >
                                  <span
                                    className="w-2 h-2 rounded-full"
                                    style={{ backgroundColor: T.success, boxShadow: '0 0 0 3px rgba(31,157,107,0.18)' }}
                                  />
                                  Sẵn sàng
                                </span>
                              )}
                            </td>
                            <td className="py-3 px-3">
                              <span
                                className="inline-flex items-center px-2.5 py-1 rounded-lg text-[11.5px] font-semibold max-w-[210px] truncate"
                                style={{
                                  backgroundColor: isSuppressed ? T.errorBg : T.warmBg,
                                  color: isSuppressed ? T.errorDark : T.textHeading,
                                  border: `1px solid ${isSuppressed ? '#efc2b7' : T.cardBorder}`,
                                }}
                                title={c.next_best_offer}
                              >
                                {isSuppressed ? 'Tạm dừng chào bán' : c.next_best_offer}
                              </span>
                            </td>
                            <td className="py-3 px-4 text-xs font-medium" style={{ color: T.textSecondary }}>
                              {NBA_LABELS[c.next_best_action] || c.next_best_action}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </SectionCard>
            </div>
          )}

          {/* ================= VIEW 3: CUSTOMER 360 + RM COPILOT ================= */}
          {tab === 'c360' && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start fade-up">
              {/* Left Main Dossier (7 cols) */}
              <div className="lg:col-span-7 space-y-4">
                {/* Quick CIF Switcher Strip */}
                <div className="flex flex-wrap items-center gap-2">
                  {[
                    { cif: '200001', label: '200001 · Anh Quân (Chặn bán)' },
                    { cif: '200002', label: '200002 · Chị Lan Anh (Priority)' },
                    { cif: '200003', label: '200003 · Anh Hải (Sau 48h)' },
                  ].map((item) => {
                    const active = String(selectedCif) === item.cif
                    return (
                      <button
                        key={item.cif}
                        type="button"
                        onClick={() => loadCustomer(item.cif, username)}
                        className="px-3 py-1.5 rounded-xl text-xs font-semibold border transition"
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
                      403 · Bị chặn bởi Row-Level Security (Phân quyền chi nhánh)
                    </div>
                    <p className="text-xs leading-relaxed" style={{ color: T.errorDark }}>
                      {detailError}
                    </p>
                    <p className="text-[11px]" style={{ color: T.textSecondary }}>
                      Đổi tài khoản ở góc dưới bên trái sidebar sang <strong>admin_vietabank</strong> hoặc đúng chi nhánh của khách hàng để xem hồ sơ.
                    </p>
                  </div>
                )}

                {customerDetail &&
                  (() => {
                    const p = customerDetail.profile
                    const isSuppressed = p.sales_suppressed === 1
                    const aiScore = isSuppressed
                      ? 0
                      : p.days_to_next_maturity !== null && p.days_to_next_maturity <= 15
                      ? 94
                      : p.post_incident_ready > 0
                      ? 84
                      : 88
                    return (
                      <>
                        {/* Customer Identity Hero Card */}
                        <div
                          className="bg-white rounded-2xl border p-5"
                          style={{ borderColor: T.cardBorder }}
                        >
                          <div className="flex items-start justify-between gap-4 flex-wrap">
                            <div className="flex items-center gap-3.5 min-w-0">
                              <div
                                className="w-12 h-12 rounded-full flex items-center justify-center text-base font-extrabold text-white shrink-0"
                                style={{ backgroundColor: avatarColor(p.full_name) }}
                              >
                                {getInitials(p.full_name)}
                              </div>
                              <div className="min-w-0">
                                <div className="flex items-center gap-2 flex-wrap">
                                  <h2
                                    className="text-[18px] font-extrabold tracking-tight"
                                    style={{ color: T.textHeading }}
                                  >
                                    {p.full_name}
                                  </h2>
                                  <span
                                    className="text-[11px] font-mono font-bold px-2 py-0.5 rounded-md"
                                    style={{ backgroundColor: T.warmBg, color: T.textSecondary, border: `1px solid ${T.cardBorder}` }}
                                  >
                                    CIF {p.cif}
                                  </span>
                                  <SegmentPill segment={p.segment} />
                                  <span
                                    className="text-[11px] font-bold px-2 py-0.5 rounded-full"
                                    style={{ backgroundColor: T.goldBg, color: T.gold }}
                                  >
                                    Hạng {p.credit_rating}
                                  </span>
                                </div>
                                <div
                                  className="text-xs mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1"
                                  style={{ color: T.textMuted }}
                                >
                                  <span>
                                    {p.branch_name} · RM <strong style={{ color: T.textBody }}>{p.rm_name}</strong>
                                  </span>
                                  <span className="font-mono" style={{ color: T.textBody }}>
                                    CCCD: {p.id_card}
                                  </span>
                                  <span className="font-mono" style={{ color: T.textBody }}>
                                    SĐT: {p.phone}
                                  </span>
                                  {p.pii_masked && (
                                    <span
                                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-bold"
                                      style={{ backgroundColor: T.warningBg, color: T.warning }}
                                    >
                                      <Lock className="w-3 h-3" /> Đã che PII
                                    </span>
                                  )}
                                </div>
                              </div>
                            </div>

                            <div className="text-right shrink-0">
                              <div className="lbl">TỔNG TÀI SẢN</div>
                              <div
                                className="text-[22px] font-extrabold tabular-nums mt-0.5"
                                style={{ color: T.textHeading }}
                              >
                                {fmtVnd(p.total_assets)}
                              </div>
                              <div className="text-[11px] font-medium" style={{ color: T.textMuted }}>
                                {p.data_origin === 'ORACLE_AIDP_LIVE' ? 'Nguồn: AIDP Gold Live' : 'Nguồn: Local Sync'}
                              </div>
                            </div>
                          </div>
                        </div>

                        {/* NBO & NBA Executive Decision Card */}
                        <div
                          className="bg-white rounded-2xl border p-5 relative overflow-hidden"
                          style={{
                            borderColor: T.cardBorder,
                            borderTopWidth: 3,
                            borderTopColor: isSuppressed ? T.error : T.primary,
                          }}
                        >
                          <div className="flex items-center justify-between gap-2 mb-4">
                            <div className="flex items-center gap-2.5">
                              <span
                                className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0"
                                style={{
                                  backgroundColor: isSuppressed ? T.errorBg : T.warningBg,
                                  color: isSuppressed ? T.error : T.primaryDark,
                                }}
                              >
                                {isSuppressed ? (
                                  <ShieldAlert className="w-4 h-4" />
                                ) : (
                                  <Sparkles className="w-4 h-4" />
                                )}
                              </span>
                              <span className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>
                                {isSuppressed
                                  ? 'Cảnh báo Chặn bán hàng (Sales Suppression)'
                                  : 'Gợi ý sản phẩm & Hành động phù hợp'}
                              </span>
                            </div>

                            <span
                              className="text-[11px] font-bold px-2.5 py-1 rounded-full border"
                              style={{
                                backgroundColor: isSuppressed ? T.errorBg : T.warmBg,
                                borderColor: isSuppressed ? '#efc2b7' : T.cardBorder,
                                color: isSuppressed ? T.errorDark : T.textSecondary,
                              }}
                            >
                              {isSuppressed ? 'Điều 11 · Suppressed' : 'Next Best Offer'}
                            </span>
                          </div>

                          <div className="flex items-start gap-5 flex-wrap sm:flex-nowrap">
                            <div className="flex-1 min-w-0 space-y-3">
                              <div>
                                <div className="lbl mb-1">NEXT BEST OFFER (NBO)</div>
                                <div
                                  className="text-[16px] font-extrabold"
                                  style={{ color: isSuppressed ? T.errorDark : T.textHeading }}
                                >
                                  {isSuppressed ? 'TẠM DỪNG CHÀO BÁN SẢN PHẨM' : p.next_best_offer}
                                </div>
                                {!isSuppressed && p.secondary_offer && (
                                  <div className="text-xs mt-1 font-medium" style={{ color: T.primaryDark }}>
                                    Ưu đãi đi kèm: <strong>{p.secondary_offer}</strong>
                                  </div>
                                )}
                              </div>

                              <div
                                className="rounded-xl p-3 border"
                                style={{
                                  backgroundColor: isSuppressed ? T.errorBg : T.warmBg,
                                  borderColor: isSuppressed ? '#efc2b7' : T.cardBorder,
                                }}
                              >
                                <div className="flex items-center justify-between gap-2 mb-1">
                                  <span className="lbl" style={{ color: isSuppressed ? T.errorDark : T.textMuted }}>
                                    NEXT BEST ACTION (NBA)
                                  </span>
                                  <span
                                    className="text-[11px] font-bold"
                                    style={{ color: isSuppressed ? T.errorDark : T.successDark }}
                                  >
                                    {NBA_LABELS[p.next_best_action] || p.next_best_action}
                                  </span>
                                </div>
                                <p className="text-xs leading-relaxed" style={{ color: T.textBody }}>
                                  {p.rm_action_guidance}
                                </p>
                              </div>

                              {!isSuppressed ? (
                                <div className="pt-1 flex items-center gap-2.5">
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setLeadModal({
                                        cif: p.cif,
                                        full_name: p.full_name,
                                        product_code: p.next_best_offer_code,
                                        product_name: p.next_best_offer,
                                        notes: p.rm_action_guidance,
                                      })
                                    }
                                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white shadow-xs transition hover:opacity-95 cursor-pointer"
                                    style={{ backgroundColor: T.primary }}
                                  >
                                    <PlusCircle className="w-4 h-4" />
                                    Tạo Lead (RM xác nhận)
                                  </button>
                                  <span className="text-[11px]" style={{ color: T.textMuted }}>
                                    Human-in-the-Loop · Điều 14
                                  </span>
                                </div>
                              ) : (
                                <div
                                  className="inline-flex items-center gap-1.5 text-xs font-bold pt-1"
                                  style={{ color: T.errorDark }}
                                >
                                  <Lock className="w-3.5 h-3.5" />
                                  Nút Tạo Lead đã bị khóa cứng cho đến khi đóng sự cố {p.open_ticket_id} & qua 48h hạ nhiệt
                                </div>
                              )}
                            </div>

                            <AiMatchRing
                              score={aiScore}
                              color={isSuppressed ? T.error : T.primaryDark}
                              trackColor={isSuppressed ? T.errorBg : T.warningBg}
                              label={isSuppressed ? 'BLOCKED' : 'AI MATCH'}
                            />
                          </div>
                        </div>

                        {/* Warm Gold-Underlined Sub-tabs */}
                        <div
                          className="bg-white rounded-2xl border overflow-hidden"
                          style={{ borderColor: T.cardBorder }}
                        >
                          <div
                            className="px-5 flex items-center gap-6"
                            style={{ borderBottom: `1px solid ${T.cardBorder}` }}
                          >
                            {[
                              {
                                id: 'assets',
                                label: `Tài sản & Thẻ (${customerDetail.deposits.length + customerDetail.cards.length})`,
                              },
                              {
                                id: 'timeline',
                                label: `Lịch sử tương tác (${customerDetail.interactions.length})`,
                              },
                            ].map((st) => {
                              const active = c360SubTab === st.id
                              return (
                                <button
                                  key={st.id}
                                  type="button"
                                  onClick={() => setC360SubTab(st.id)}
                                  className="py-3 text-[13.5px] relative transition"
                                  style={{
                                    fontWeight: active ? 800 : 600,
                                    color: active ? T.textHeading : T.textSecondary,
                                  }}
                                >
                                  {st.label}
                                  {active && (
                                    <span
                                      className="absolute left-0 right-0 bottom-0 h-[3px] rounded-t"
                                      style={{ backgroundColor: T.primary }}
                                    />
                                  )}
                                </button>
                              )
                            })}
                          </div>

                          <div className="p-4">
                            {c360SubTab === 'assets' ? (
                              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                                <div className="space-y-2">
                                  <div className="lbl flex items-center gap-1.5">
                                    <Landmark className="w-3.5 h-3.5" style={{ color: T.success }} />
                                    Tiền gửi & Tiết kiệm ({customerDetail.deposits.length})
                                  </div>
                                  {customerDetail.deposits.length === 0 ? (
                                    <div className="text-xs py-3 text-center rounded-xl" style={{ backgroundColor: T.warmBg, color: T.textMuted }}>
                                      Chưa có tài khoản tiền gửi
                                    </div>
                                  ) : (
                                    customerDetail.deposits.map((d) => (
                                      <div
                                        key={d.account_id}
                                        className="p-3 rounded-xl border text-xs"
                                        style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
                                      >
                                        <div className="flex items-center justify-between gap-2">
                                          <span className="font-bold" style={{ color: T.textHeading }}>
                                            {d.account_type}
                                          </span>
                                          <span className="font-extrabold tabular-nums" style={{ color: T.successDark }}>
                                            {fmtVnd(d.balance)}
                                          </span>
                                        </div>
                                        <div className="flex items-center justify-between mt-1 text-[11px]" style={{ color: T.textMuted }}>
                                          <span className="font-mono">{d.account_id}</span>
                                          <span>
                                            {d.maturity_date ? `Đáo hạn: ${d.maturity_date}` : 'Không kỳ hạn'}
                                          </span>
                                        </div>
                                      </div>
                                    ))
                                  )}
                                </div>

                                <div className="space-y-2">
                                  <div className="lbl flex items-center gap-1.5">
                                    <CreditCard className="w-3.5 h-3.5" style={{ color: T.primaryDark }} />
                                    Thẻ đang sở hữu ({customerDetail.cards.length})
                                  </div>
                                  {customerDetail.cards.length === 0 ? (
                                    <div className="text-xs py-3 text-center rounded-xl" style={{ backgroundColor: T.warmBg, color: T.textMuted }}>
                                      Chưa sở hữu thẻ — cơ hội mở thẻ mới
                                    </div>
                                  ) : (
                                    customerDetail.cards.map((c) => {
                                      const bad = String(c.status || '').toUpperCase() !== 'ACTIVE'
                                      return (
                                        <div
                                          key={c.card_id}
                                          className="p-3 rounded-xl border text-xs"
                                          style={{
                                            backgroundColor: bad ? T.errorBg : T.warmBg,
                                            borderColor: bad ? '#efc2b7' : T.cardBorder,
                                          }}
                                        >
                                          <div className="flex items-center justify-between gap-2">
                                            <span className="font-bold" style={{ color: T.textHeading }}>
                                              {c.card_type}
                                            </span>
                                            <span
                                              className="text-[10.5px] font-bold px-2 py-0.5 rounded-full"
                                              style={{
                                                backgroundColor: bad ? '#ffffff' : T.successBg,
                                                color: bad ? T.errorDark : T.successDark,
                                              }}
                                            >
                                              {c.status}
                                            </span>
                                          </div>
                                          <div className="flex items-center justify-between mt-1 text-[11px]" style={{ color: T.textMuted }}>
                                            <span className="font-mono">{c.card_id}</span>
                                            <span>Hạn mức: {fmtVnd(c.credit_limit)}</span>
                                          </div>
                                        </div>
                                      )
                                    })
                                  )}
                                </div>
                              </div>
                            ) : (
                              <div className="space-y-2.5">
                                {customerDetail.interactions.map((it) => {
                                  const isOpen = String(it.notes || '').includes('STATUS:OPEN')
                                  return (
                                    <div
                                      key={it.interaction_id}
                                      className="p-3 rounded-xl border text-xs"
                                      style={{
                                        backgroundColor: isOpen ? T.errorBg : T.warmBg,
                                        borderColor: isOpen ? '#efc2b7' : T.cardBorder,
                                      }}
                                    >
                                      <div className="flex items-center justify-between gap-2">
                                        <span
                                          className="font-bold"
                                          style={{ color: isOpen ? T.errorDark : T.textHeading }}
                                        >
                                          {it.purpose}
                                        </span>
                                        <span className="text-[11px] font-mono" style={{ color: T.textMuted }}>
                                          {it.interaction_date} · {it.channel}
                                        </span>
                                      </div>
                                      <p className="mt-1 leading-relaxed" style={{ color: T.textBody }}>
                                        {it.notes}
                                      </p>
                                    </div>
                                  )
                                })}
                              </div>
                            )}
                          </div>
                        </div>
                      </>
                    )
                  })()}
              </div>

              {/* Right Sticky Panel: RM Copilot (5 cols — matches template fk()) */}
              <div
                className="lg:col-span-5 bg-white rounded-2xl border flex flex-col overflow-hidden sticky top-0"
                style={{ borderColor: T.cardBorder, height: 'calc(100vh - 96px)' }}
              >
                {/* Copilot Warm Header */}
                <div
                  className="px-4.5 py-3.5 flex items-center gap-3 shrink-0"
                  style={{
                    backgroundColor: T.deepWarmBg,
                    borderBottom: `1px solid ${T.cardBorder}`,
                  }}
                >
                  <span
                    className="w-9 h-9 rounded-[10px] flex items-center justify-center text-white shrink-0"
                    style={{ backgroundColor: T.primary }}
                  >
                    <Sparkles className="w-4.5 h-4.5" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="text-[14.5px] font-extrabold leading-tight" style={{ color: T.textHeading }}>
                      RM Copilot · CIF {selectedCif}
                    </div>
                    <div className="text-[11px] mt-0.5 flex items-center gap-1.5" style={{ color: T.textMuted }}>
                      <span
                        className="w-1.5 h-1.5 rounded-full"
                        style={{
                          backgroundColor: status?.ai_mode === 'OCI_GENAI_LIVE' ? T.success : T.primary,
                        }}
                      />
                      <span className="truncate">
                        {status?.ai_mode === 'OCI_GENAI_LIVE'
                          ? `OCI GenAI Live · ${status.ai_model}`
                          : 'Policy PDF RAG Copilot'}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Quick Prompt Pills */}
                <div
                  className="px-4 py-2.5 flex flex-wrap gap-1.5 shrink-0"
                  style={{ backgroundColor: '#ffffff', borderBottom: `1px solid ${T.divider}` }}
                >
                  {[
                    { label: 'Gọi bán được không?', q: 'Hôm nay tôi gọi bán sản phẩm cho khách này được không?' },
                    { label: 'Gợi ý NBO & NBA', q: 'Nên tư vấn sản phẩm gì (NBO) và hành động gì (NBA)?' },
                    { label: 'Thủ tục & biểu phí', q: 'Thủ tục & biểu phí mở thẻ Visa Platinum là gì?' },
                    { label: 'Viết lời mở đầu', q: 'Viết 1 lời mở đầu ngắn gọn, lịch sự cho RM gọi khách hàng này.' },
                  ].map((item) => (
                    <button
                      key={item.label}
                      type="button"
                      disabled={!!detailError || chatLoading}
                      onClick={() => handleAskAi(item.q)}
                      className="text-[11.5px] font-semibold px-2.5 py-1 rounded-full border transition hover:bg-[#fbeccd] hover:border-[#f2a024] disabled:opacity-40 cursor-pointer"
                      style={{
                        backgroundColor: T.warmBg,
                        borderColor: T.cardBorder,
                        color: T.textSecondary,
                      }}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>

                {/* Chat Messages */}
                <div className="flex-1 overflow-y-auto p-4 space-y-3">
                  {chatHistory.length === 0 && (
                    <div className="h-full flex flex-col items-center justify-center text-center px-6">
                      <div
                        className="w-11 h-11 rounded-2xl flex items-center justify-center mb-3"
                        style={{ backgroundColor: T.warningBg, color: T.primaryDark }}
                      >
                        <Sparkles className="w-5 h-5" />
                      </div>
                      <div className="text-sm font-bold" style={{ color: T.textHeading }}>
                        Hỏi RM Copilot về CIF {selectedCif}
                      </div>
                      <p className="text-xs mt-1 leading-relaxed" style={{ color: T.textMuted }}>
                        AI kết hợp dữ liệu Gold trực tiếp từ Oracle AIDP và 14 điều khoản Quy định VietABank để tư vấn có trích dẫn.
                      </p>
                    </div>
                  )}

                  {chatHistory.map((m, idx) => (
                    <div key={idx} className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}>
                      {m.role === 'user' ? (
                        <div
                          className="max-w-[86%] rounded-2xl rounded-br-sm px-3.5 py-2 text-xs font-medium text-white"
                          style={{ backgroundColor: T.sidebarBg }}
                        >
                          {m.content}
                        </div>
                      ) : m.role === 'error' ? (
                        <div
                          className="w-full rounded-xl px-3.5 py-2.5 text-xs border"
                          style={{ backgroundColor: T.errorBg, borderColor: '#efc2b7', color: T.errorDark }}
                        >
                          {m.content}
                        </div>
                      ) : (
                        <div
                          className="w-full rounded-2xl border p-3.5 space-y-2.5"
                          style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
                        >
                          <MarkdownText text={m.answer} />

                          {m.can_create_lead && m.suggested_lead && (
                            <button
                              type="button"
                              onClick={() => setLeadModal(m.suggested_lead)}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold text-white transition hover:opacity-95 cursor-pointer"
                              style={{ backgroundColor: T.success }}
                            >
                              <PlusCircle className="w-3.5 h-3.5" />
                              Tạo Lead ngay
                            </button>
                          )}

                          {m.citations?.length > 0 && (
                            <div className="pt-2 space-y-1.5" style={{ borderTop: `1px solid ${T.cardBorder}` }}>
                              {m.citations.map((cit, ci) => (
                                <details
                                  key={ci}
                                  className="text-[11px] bg-white border rounded-lg px-2.5 py-1.5"
                                  style={{ borderColor: T.cardBorder }}
                                >
                                  <summary
                                    className="cursor-pointer font-bold flex items-center gap-1.5"
                                    style={{ color: T.primaryDark }}
                                  >
                                    <BookOpen className="w-3 h-3 shrink-0" />
                                    <span className="truncate">{cit.title}</span>
                                    <span className="ml-auto shrink-0 font-normal" style={{ color: T.textLight }}>
                                      Tr.{cit.page}
                                    </span>
                                  </summary>
                                  <p
                                    className="mt-1.5 pt-1.5 leading-relaxed"
                                    style={{ borderTop: `1px solid ${T.divider}`, color: T.textSecondary }}
                                  >
                                    {cit.excerpt}
                                  </p>
                                </details>
                              ))}
                            </div>
                          )}

                          {m.engine && (
                            <div className="text-[10px] text-right font-medium" style={{ color: T.textLight }}>
                              {m.engine}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  ))}

                  {chatLoading && (
                    <div
                      className="inline-flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-medium animate-pulse"
                      style={{ backgroundColor: T.warningBg, color: T.warning }}
                    >
                      <Sparkles className="w-3.5 h-3.5" />
                      OCI Generative AI đang phân tích hồ sơ & PDF...
                    </div>
                  )}
                </div>

                {/* Chat Input */}
                <form
                  onSubmit={(e) => {
                    e.preventDefault()
                    handleAskAi()
                  }}
                  className="p-3 flex gap-2 shrink-0"
                  style={{ borderTop: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}
                >
                  <input
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    disabled={!!detailError || chatLoading}
                    placeholder={`Nhập câu hỏi tự do về CIF ${selectedCif}...`}
                    className="flex-1 text-xs bg-white border rounded-xl px-3.5 py-2 focus:outline-none focus:border-[#f2a024]"
                    style={{ borderColor: T.cardBorder, color: T.textHeading }}
                  />
                  <button
                    type="submit"
                    disabled={!!detailError || chatLoading || !question.trim()}
                    className="px-3.5 py-2 rounded-xl text-white transition hover:opacity-95 disabled:opacity-40 cursor-pointer"
                    style={{ backgroundColor: T.primary }}
                  >
                    <Send className="w-4 h-4" />
                  </button>
                </form>
              </div>
            </div>
          )}

          {/* ================= VIEW 4: LEADS & GOVERNANCE ================= */}
          {tab === 'governance' && (
            <div className="space-y-4 fade-up">
              {/* Leads Table */}
              <SectionCard
                title={`Leads đã xác nhận (${leads.length})`}
                subtitle="Quy trình Human-in-the-Loop — chỉ lưu sau khi RM duyệt theo Điều 14"
                action={
                  <button
                    type="button"
                    onClick={() => loadWorkspaceData(username)}
                    className="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-lg border"
                    style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
                  >
                    <RefreshCw className="w-3.5 h-3.5" /> Tải lại
                  </button>
                }
                bodyClassName="px-4 pb-4 pt-1"
              >
                {leads.length === 0 ? (
                  <div
                    className="text-xs py-6 text-center rounded-xl border border-dashed"
                    style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textMuted }}
                  >
                    Chưa có Lead nào. Mở <strong>CIF 200002</strong> tại tab <strong>Customer 360</strong> để thử tạo Lead.
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left border-collapse">
                      <thead>
                        <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                          <th className="py-2.5 px-3 lbl">Mã Lead</th>
                          <th className="py-2.5 px-3 lbl">Khách hàng</th>
                          <th className="py-2.5 px-3 lbl">Sản phẩm tư vấn</th>
                          <th className="py-2.5 px-3 lbl">Trạng thái</th>
                          <th className="py-2.5 px-3 lbl">Người duyệt</th>
                          <th className="py-2.5 px-3 text-right" />
                        </tr>
                      </thead>
                      <tbody>
                        {leads.map((l) => (
                          <tr
                            key={l.lead_id}
                            className="hover:bg-[#faf7f1] transition"
                            style={{ borderBottom: `1px solid ${T.divider}` }}
                          >
                            <td className="py-2.5 px-3 font-mono font-bold" style={{ color: T.primaryDark }}>
                              {l.lead_id}
                            </td>
                            <td className="py-2.5 px-3 font-semibold" style={{ color: T.textHeading }}>
                              {l.full_name} <span className="font-mono font-normal text-[#8a8175]">({l.cif})</span>
                            </td>
                            <td className="py-2.5 px-3" style={{ color: T.textBody }}>
                              {l.product_name}
                            </td>
                            <td className="py-2.5 px-3">
                              <span
                                className="px-2.5 py-0.5 rounded-full text-[10.5px] font-bold"
                                style={{ backgroundColor: T.successBg, color: T.successDark }}
                              >
                                {l.status}
                              </span>
                            </td>
                            <td className="py-2.5 px-3" style={{ color: T.textMuted }}>
                              {l.created_by}
                            </td>
                            <td className="py-2.5 px-3 text-right">
                              <button
                                type="button"
                                onClick={() => handleDeleteLead(l.lead_id)}
                                className="p-1 rounded-md hover:bg-[#fbe7e1] transition"
                                style={{ color: T.error }}
                                title="Xóa Lead"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </SectionCard>

              {/* Core vs CRM Reconciliation */}
              {dashboard && (
                <SectionCard
                  title={`Đối soát chất lượng dữ liệu Core – CRM (${dashboard.reconciliation_list.length})`}
                  subtitle="Tự động phát hiện sai lệch số dư & thiếu bản ghi tại tầng Silver"
                  bodyClassName="px-4 pb-4 pt-1"
                >
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left border-collapse">
                      <thead>
                        <tr style={{ borderBottom: `1px solid ${T.cardBorder}` }}>
                          <th className="py-2.5 px-3 lbl">CIF</th>
                          <th className="py-2.5 px-3 lbl">Họ tên</th>
                          <th className="py-2.5 px-3 lbl">Loại sai lệch</th>
                          <th className="py-2.5 px-3 lbl text-right">Số dư Core</th>
                          <th className="py-2.5 px-3 lbl text-right">Số dư CRM</th>
                          <th className="py-2.5 px-3 lbl text-right">Chênh lệch</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dashboard.reconciliation_list.map((r) => (
                          <tr
                            key={r.cif}
                            onClick={() => openCustomerIn360(r.cif)}
                            className="cursor-pointer hover:bg-[#faf7f1] transition"
                            style={{ borderBottom: `1px solid ${T.divider}` }}
                          >
                            <td className="py-2.5 px-3 font-mono font-bold" style={{ color: T.textHeading }}>
                              {r.cif}
                            </td>
                            <td className="py-2.5 px-3 font-semibold" style={{ color: T.textBody }}>
                              {r.full_name}
                            </td>
                            <td className="py-2.5 px-3">
                              <span
                                className="px-2.5 py-0.5 rounded-full text-[10.5px] font-bold"
                                style={{ backgroundColor: T.warningBg, color: T.warning }}
                              >
                                {r.recon_status}
                              </span>
                            </td>
                            <td className="py-2.5 px-3 text-right tabular-nums" style={{ color: T.textBody }}>
                              {r.core_balance != null ? fmtVnd(r.core_balance) : '—'}
                            </td>
                            <td className="py-2.5 px-3 text-right tabular-nums" style={{ color: T.textBody }}>
                              {fmtVnd(r.crm_balance)}
                            </td>
                            <td className="py-2.5 px-3 text-right tabular-nums font-bold" style={{ color: T.error }}>
                              {fmtVnd(r.balance_diff)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </SectionCard>
              )}

              {/* Policy PDF Knowledge Base */}
              <SectionCard
                title={`Kho Quy định Sản phẩm & CSKH VietABank (${policies.length} Điều)`}
                subtitle="Nguồn trích dẫn RAG chống AI bịa đặt — Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"
                action={
                  <div className="relative w-52">
                    <Search className="w-3.5 h-3.5 absolute left-2.5 top-2" style={{ color: T.textLight }} />
                    <input
                      value={policySearch}
                      onChange={(e) => setPolicySearch(e.target.value)}
                      placeholder="Tìm điều khoản..."
                      className="w-full pl-8 pr-2.5 py-1.5 text-xs rounded-lg border bg-[#faf7f1] focus:bg-white focus:outline-none"
                      style={{ borderColor: T.cardBorder }}
                    />
                  </div>
                }
                bodyClassName="px-4 pb-4 pt-1 space-y-2"
              >
                {filteredPolicies.map((art, i) => (
                  <details
                    key={i}
                    className="rounded-xl border px-3.5 py-2.5 text-xs"
                    style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
                  >
                    <summary
                      className="cursor-pointer font-bold flex items-center justify-between gap-2"
                      style={{ color: T.textHeading }}
                    >
                      <span className="flex items-center gap-2">
                        <FileText className="w-3.5 h-3.5 shrink-0" style={{ color: T.primaryDark }} />
                        {art.title}
                      </span>
                      <span className="text-[11px] font-medium shrink-0" style={{ color: T.textMuted }}>
                        Trang {art.page}
                      </span>
                    </summary>
                    <p
                      className="mt-2.5 pt-2.5 whitespace-pre-line leading-relaxed"
                      style={{ borderTop: `1px solid ${T.cardBorder}`, color: T.textSecondary }}
                    >
                      {art.content}
                    </p>
                  </details>
                ))}
              </SectionCard>
            </div>
          )}
        </main>
      </div>

      {/* ================= MODAL: AIDP DELTA SHARING ================= */}
      {showShareModal && (
        <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4">
          <div
            className="bg-white rounded-2xl max-w-lg w-full p-5 shadow-2xl space-y-3.5 border fade-up"
            style={{ borderColor: T.cardBorder }}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="w-1 h-4.5 rounded-xs" style={{ backgroundColor: T.primary }} />
                <h3 className="font-extrabold text-[15px]" style={{ color: T.textHeading }}>
                  Kết nối Oracle AIDP (Delta Sharing)
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setShowShareModal(false)}
                className="p-1 rounded-lg hover:bg-[#faf7f1]"
                style={{ color: T.textMuted }}
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div
              className="text-xs rounded-xl p-3 border leading-relaxed"
              style={{
                backgroundColor: status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? T.successBg : T.warmBg,
                borderColor: status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? '#b8e4cf' : T.cardBorder,
                color: status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? T.successDark : T.textBody,
              }}
            >
              {status?.message}
            </div>

            <div className="space-y-2.5">
              <input
                value={shareName}
                onChange={(e) => setShareName(e.target.value)}
                placeholder="Tên Share trên AIDP"
                className="w-full text-xs border rounded-xl px-3.5 py-2 font-mono focus:outline-none focus:border-[#f2a024]"
                style={{ borderColor: T.cardBorder }}
              />
              <textarea
                rows={5}
                value={shareText}
                onChange={(e) => setShareText(e.target.value)}
                placeholder="Dán JSON từ file .share (endpoint & bearerToken)..."
                className="w-full text-xs border rounded-xl p-3 font-mono focus:outline-none focus:border-[#f2a024]"
                style={{ borderColor: T.cardBorder }}
              />
            </div>

            {shareMsg && (
              <div
                className="text-xs p-2.5 rounded-xl font-medium"
                style={{
                  backgroundColor: shareMsg.ok ? T.successBg : T.errorBg,
                  color: shareMsg.ok ? T.successDark : T.errorDark,
                }}
              >
                {shareMsg.text}
              </div>
            )}

            <div className="flex justify-end gap-2 pt-1">
              <button
                type="button"
                onClick={() => setShowShareModal(false)}
                className="px-3.5 py-2 text-xs font-semibold rounded-xl border"
                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
              >
                Đóng
              </button>
              <button
                type="button"
                onClick={handleConnectAidp}
                disabled={!shareText.trim()}
                className="px-4 py-2 text-xs font-bold rounded-xl text-white disabled:opacity-40 cursor-pointer"
                style={{ backgroundColor: T.primary }}
              >
                Kết nối Live
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ================= MODAL: LEAD CONFIRMATION ================= */}
      {leadModal && (
        <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4">
          <div
            className="bg-white rounded-2xl max-w-md w-full p-5 shadow-2xl space-y-3.5 border fade-up"
            style={{ borderColor: T.cardBorder }}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="w-1 h-4.5 rounded-xs" style={{ backgroundColor: T.primary }} />
                <h3 className="font-extrabold text-[15px]" style={{ color: T.textHeading }}>
                  Xác nhận tạo Lead (Human-in-the-Loop)
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setLeadModal(null)}
                className="p-1 rounded-lg hover:bg-[#faf7f1]"
                style={{ color: T.textMuted }}
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-2.5 text-xs">
              <div>
                <div className="lbl mb-1">Khách hàng</div>
                <input
                  disabled
                  value={`${leadModal.full_name} (CIF ${leadModal.cif})`}
                  className="w-full px-3.5 py-2 rounded-xl border font-semibold"
                  style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textHeading }}
                />
              </div>
              <div>
                <div className="lbl mb-1">Sản phẩm đề xuất (NBO)</div>
                <input
                  value={leadModal.product_name}
                  onChange={(e) => setLeadModal({ ...leadModal, product_name: e.target.value })}
                  className="w-full px-3.5 py-2 rounded-xl border focus:outline-none focus:border-[#f2a024]"
                  style={{ borderColor: T.cardBorder, color: T.textHeading }}
                />
              </div>
              <div>
                <div className="lbl mb-1">Ghi chú kế hoạch tư vấn cho RM</div>
                <textarea
                  rows={3}
                  value={leadModal.notes}
                  onChange={(e) => setLeadModal({ ...leadModal, notes: e.target.value })}
                  className="w-full px-3.5 py-2 rounded-xl border focus:outline-none focus:border-[#f2a024]"
                  style={{ borderColor: T.cardBorder, color: T.textBody }}
                />
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-1">
              <button
                type="button"
                onClick={() => setLeadModal(null)}
                className="px-3.5 py-2 text-xs font-semibold rounded-xl border"
                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={handleConfirmLead}
                disabled={leadSaving}
                className="px-4 py-2 text-xs font-bold rounded-xl text-white disabled:opacity-40 cursor-pointer"
                style={{ backgroundColor: T.primary }}
              >
                {leadSaving ? 'Đang lưu...' : 'Xác nhận lưu Lead'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
