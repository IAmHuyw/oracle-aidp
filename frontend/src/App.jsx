import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  Bot,
  Briefcase,
  CheckCircle2,
  FileEdit,
  Gauge,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  RefreshCw,
  Shield,
  Sparkles,
  Sun,
  Target,
  UserCheck,
  Users,
  X,
} from 'lucide-react'
import { api, clearAuthToken, getAuthToken } from './lib/api'
import { ROLE_LABELS, T, useTheme } from './lib/theme'
import LoginPage from './pages/LoginPage'
import ExecutiveDashboardView from './pages/DashboardPage'
import CustomerListView from './pages/CustomerListPage'
import Customer360View from './pages/Customer360Page'
import AiAgentWorkspace from './pages/AiAgentPage'
import RmPortfolioView from './pages/RmPortfolioPage'
import SmartNoteWorkspace from './pages/SmartNotePage'
import AiPerformanceView from './pages/AiPerformancePage'
import GovernanceView from './pages/GovernancePage'
import SourceDocDrawer from './components/SourceDocDrawer'
import { AidpShareModal, LeadConfirmationModal } from './components/SharedModals'

const VALID_TABS = new Set(['dashboard', 'list', 'c360', 'agent', 'portfolio', 'smart-note', 'ai', 'governance'])

function readInitialRoute() {
  if (typeof window === 'undefined') return { tab: 'dashboard', cif: '200001' }
  const fromPath = window.location.pathname.replace(/^\/+|\/+$/g, '')
  const fromHash = window.location.hash.replace(/^#\/?/, '')
  const raw = fromPath || fromHash
  if (!raw || raw === 'login') return { tab: 'dashboard', cif: '200001' }
  const [t, c] = raw.split('/')
  return {
    tab: VALID_TABS.has(t) ? t : 'dashboard',
    cif: c && /^\d{6}$/.test(c) ? c : '200001',
  }
}

export default function App() {
  const { isDark, toggleTheme } = useTheme()
  const initialRoute = readInitialRoute()
  // Auth Session State
  const [authUser, setAuthUser] = useState(null)
  const [authChecking, setAuthChecking] = useState(true)

  // 6 Template Screens + AI Agent + Governance
  const [tab, setTab] = useState(initialRoute.tab)
  const [status, setStatus] = useState(null)

  const [period, setPeriod] = useState('06/2026')
  const [dashboard, setDashboard] = useState(null)
  const [customerListData, setCustomerListData] = useState(null)

  const [selectedCif, setSelectedCif] = useState(initialRoute.cif)
  const [customerDetail, setCustomerDetail] = useState(null)
  const [detailError, setDetailError] = useState(null)

  const [smartNoteTarget, setSmartNoteTarget] = useState(null)
  const [agentLaunchPayload, setAgentLaunchPayload] = useState(null)

  const [leads, setLeads] = useState([])
  const [policies, setPolicies] = useState([])
  const [auditLogs, setAuditLogs] = useState([])

  // Customer List filters
  const [search, setSearch] = useState('')
  const [segmentFilter, setSegmentFilter] = useState('ALL')
  const [branchFilter, setBranchFilter] = useState('ALL')
  const [rmFilter, setRmFilter] = useState('ALL')
  const [careFilter, setCareFilter] = useState('ALL')
  const [suppressedOnly, setSuppressedOnly] = useState(false)

  // Modals & Drawers
  const [showShareModal, setShowShareModal] = useState(false)
  const [shareText, setShareText] = useState('')
  const [shareName, setShareName] = useState('user01_vietabank_nbo_share')
  const [shareMsg, setShareMsg] = useState(null)

  const [leadModal, setLeadModal] = useState(null)
  const [leadSaving, setLeadSaving] = useState(false)
  const [sourceDocState, setSourceDocState] = useState(null)
  const [toast, setToast] = useState(null)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)

  const openSourceDoc = (pageOrCitation) => {
    if (pageOrCitation === null || pageOrCitation === undefined) {
      setSourceDocState(null)
      return
    }
    if (typeof pageOrCitation === 'number') {
      setSourceDocState({ page: pageOrCitation })
    } else {
      setSourceDocState(pageOrCitation)
    }
  }

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3500)
  }

  const username = authUser?.username || ''

  const loadMeta = async () => {
    try {
      const [st, pol] = await Promise.all([api.getStatus(), api.getPolicies()])
      setStatus(st)
      setPolicies(pol.articles || [])
    } catch (err) {
      showToast(err.message, 'error')
    }
  }

  const loadCustomers = async (u = username) => {
    if (!u) return
    try {
      const res = await api.listCustomers({
        username: u,
        search,
        segment: segmentFilter,
        branch_id: branchFilter,
        rm_name: rmFilter,
        care_status: careFilter,
        suppressed_only: suppressedOnly,
      })
      setCustomerListData(res)
    } catch (err) {
      showToast(err.message, 'error')
    }
  }

  const loadWorkspaceData = async (u = username, p = period) => {
    if (!u) return null
    try {
      const [dash, custs, lds, logs] = await Promise.all([
        api.getDashboard(u, p),
        api.listCustomers({
          username: u,
          search,
          segment: segmentFilter,
          branch_id: branchFilter,
          rm_name: rmFilter,
          care_status: careFilter,
          suppressed_only: suppressedOnly,
        }),
        api.listLeads(u),
        api.getAuditLogs(u),
      ])
      setDashboard(dash)
      setCustomerListData(custs)
      setLeads(lds.leads || [])
      setAuditLogs(logs.logs || [])
      return custs
    } catch (err) {
      showToast(err.message, 'error')
      return null
    }
  }

  const loadCustomer = async (cif, u = username) => {
    if (!u || !cif) return
    setSelectedCif(String(cif))
    setDetailError(null)
    try {
      const d = await api.getCustomer(cif, u)
      setCustomerDetail(d)
    } catch (err) {
      setCustomerDetail(null)
      setDetailError(err.message)
    }
  }

  // Bootstrap authentication session on mount
  useEffect(() => {
    const token = getAuthToken()
    if (!token) {
      setAuthChecking(false)
      return
    }
    api
      .getMe()
      .then((res) => setAuthUser(res.user))
      .catch(() => {
        clearAuthToken()
        setAuthUser(null)
      })
      .finally(() => setAuthChecking(false))
  }, [])

  // Listen for 401 unauthorized events from API client
  useEffect(() => {
    const onUnauth = () => {
      setAuthUser(null)
      setDashboard(null)
      setCustomerListData(null)
      setCustomerDetail(null)
    }
    window.addEventListener('vab:unauthorized', onUnauth)
    return () => window.removeEventListener('vab:unauthorized', onUnauth)
  }, [])

  // Sync clean URL path (/dashboard, /c360/200001, /agent...) & handle browser Back/Forward
  useEffect(() => {
    if (typeof window === 'undefined' || authChecking) return
    const nextPath = !authUser
      ? '/login'
      : tab === 'c360' && selectedCif
        ? `/c360/${selectedCif}`
        : `/${tab}`
    if (window.location.pathname !== nextPath || window.location.hash) {
      window.history.replaceState(null, '', nextPath)
    }
  }, [tab, selectedCif, authUser, authChecking])

  useEffect(() => {
    if (typeof window === 'undefined') return
    const onPopState = () => {
      const r = readInitialRoute()
      setTab(r.tab)
      if (r.cif) setSelectedCif(r.cif)
    }
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  useEffect(() => {
    if (!authUser) return
    loadMeta()
    loadWorkspaceData(authUser.username, period).then((custs) => {
      const list = custs?.customers || []
      const hasCurrent = list.some((c) => String(c.cif) === String(selectedCif))
      const targetCif = hasCurrent ? selectedCif : list[0]?.cif
      if (targetCif) loadCustomer(targetCif, authUser.username)
    })
  }, [authUser, period])

  useEffect(() => {
    if (!authUser) return
    const t = setTimeout(() => {
      loadCustomers(authUser.username)
    }, 180)
    return () => clearTimeout(t)
  }, [search, segmentFilter, branchFilter, rmFilter, careFilter, suppressedOnly, authUser])

  const handleLoginSuccess = (user) => {
    setSearch('')
    setSegmentFilter('ALL')
    setBranchFilter('ALL')
    setRmFilter('ALL')
    setCareFilter('ALL')
    setSuppressedOnly(false)
    setMobileMenuOpen(false)
    setAuthUser(user)
    showToast(`Chào mừng ${user.display_name || user.username} đăng nhập hệ thống`)
  }

  const handleLogout = async () => {
    try {
      await api.logout()
    } catch {
      // Ignore network errors on logout
    }
    clearAuthToken()
    setAuthUser(null)
    setDashboard(null)
    setCustomerListData(null)
    setCustomerDetail(null)
    setLeads([])
    setAuditLogs([])
    setMobileMenuOpen(false)
  }

  const currentUser = authUser || {
    username: '',
    display_name: '',
    role_name: '',
    branch_id: 'ALL',
    can_view_pii: 0,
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
      await loadWorkspaceData(username, period)
      await loadCustomer(selectedCif, username)
    } catch (err) {
      showToast(err.message, 'error')
    } finally {
      setLeadSaving(false)
    }
  }

  const handleDeleteLead = async (leadId) => {
    try {
      await api.deleteLead(leadId, username)
      showToast(`Đã xóa Lead ${leadId}`)
      await loadWorkspaceData(username, period)
    } catch (err) {
      showToast(err.message, 'error')
    }
  }

  const handleConnectAidp = async () => {
    setShareMsg(null)
    try {
      const st = await api.connectAidp(shareText, shareName)
      setStatus((prev) => ({ ...prev, ...st }))
      setShareMsg({ ok: st.mode === 'LIVE_AIDP_DELTA_SHARING', text: st.message })
      await loadWorkspaceData(username, period)
      await loadCustomer(selectedCif, username)
    } catch (err) {
      setShareMsg({ ok: false, text: err.message })
    }
  }

  const openCustomerIn360 = (cif) => {
    setTab('c360')
    setMobileMenuOpen(false)
    loadCustomer(cif, username)
  }

  const askAiForCustomer = (custOrCif) => {
    const cif = typeof custOrCif === 'object' ? String(custOrCif.cif) : String(custOrCif)
    const fullName = typeof custOrCif === 'object' ? custOrCif.full_name : ''
    setAgentLaunchPayload({
      id: Date.now(),
      cif,
      full_name: fullName,
    })
    setTab('agent')
    setMobileMenuOpen(false)
  }

  const openSmartNoteFor = (cust) => {
    setSmartNoteTarget(cust)
    setTab('smart-note')
    setMobileMenuOpen(false)
  }

  const handleFilterRmFromDashboard = (rmName) => {
    setRmFilter(rmName)
    setTab('list')
  }

  const navItems = [
    { key: 'dashboard', label: 'Tổng quan điều hành', icon: Gauge },
    { key: 'list', label: 'Danh sách khách hàng', icon: Users },
    { key: 'c360', label: 'Hồ sơ 360', icon: UserCheck },
    { key: 'agent', label: 'Trợ lý AI', icon: Bot, badge: 'Live' },
    { key: 'portfolio', label: 'Danh mục RM', icon: Target },
    { key: 'smart-note', label: 'Smart Note', icon: FileEdit, badge: 'AI' },
    { key: 'ai', label: 'Hiệu quả AI', icon: BarChart3 },
    { key: 'governance', label: 'Lead & Quản trị', icon: Briefcase },
  ]

  const pageTitles = {
    dashboard: 'Tổng quan điều hành',
    list: 'Danh sách khách hàng',
    c360: 'Hồ sơ 360',
    agent: 'Trợ lý AI · Hồ sơ 360 & Quy định',
    portfolio: 'Danh mục RM',
    'smart-note': 'Smart Note',
    ai: 'Hiệu quả AI',
    governance: 'Lead & Quản trị',
  }

  const allVisibleCustomers = customerListData?.customers || []

  if (authChecking) {
    return (
      <div className="h-screen w-screen flex flex-col items-center justify-center gap-3" style={{ backgroundColor: T.pageBg }}>
        <img src="/vietabank-logo.png" alt="VietABank" className="h-10 w-auto object-contain" />
        <div className="text-xs font-semibold animate-pulse" style={{ color: T.textMuted }}>
          Đang xác thực phiên đăng nhập...
        </div>
      </div>
    )
  }

  if (!authUser) {
    return <LoginPage onLoginSuccess={handleLoginSuccess} />
  }

  return (
    <div className="h-screen w-screen overflow-hidden flex relative" style={{ backgroundColor: T.pageBg }}>
      {/* Mobile / Tablet Drawer Backdrop */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/45 lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      {/* ================= LEFT VIETABANK NAVY SIDEBAR (228px / 72px collapsible · Drawer on < lg) ================= */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 shrink-0 h-full flex flex-col select-none transition-all duration-200 ease-out lg:static lg:translate-x-0 ${
          sidebarCollapsed ? 'w-[228px] lg:w-[72px]' : 'w-[228px]'
        } ${mobileMenuOpen ? 'translate-x-0 shadow-2xl' : '-translate-x-full'}`}
        style={{
          background: isDark
            ? 'linear-gradient(180deg, #0b1833 0%, #071021 100%)'
            : 'linear-gradient(180deg, #132d5e 0%, #0c1f44 100%)',
        }}
      >
        {/* Brand Logo + Collapse Toggle */}
        <div
          className={`pt-4 pb-3.5 flex items-center gap-2 mb-1 ${
            sidebarCollapsed ? 'lg:justify-center px-3' : 'justify-between px-4'
          }`}
          style={{ borderBottom: `1px solid ${T.sidebarBorder}` }}
        >
          {sidebarCollapsed ? (
            <button
              type="button"
              onClick={() => setSidebarCollapsed(false)}
              title="Mở rộng thanh điều hướng"
              className="hidden lg:flex w-9 h-9 rounded-lg items-center justify-center text-white/80 hover:text-white hover:bg-white/10 cursor-pointer"
            >
              <PanelLeftOpen className="w-4 h-4" />
            </button>
          ) : (
            <img
              src="/vietabank-logo-dark.png"
              alt="VietABank"
              className="h-9 w-auto object-contain block"
            />
          )}
          {!sidebarCollapsed && (
            <button
              type="button"
              onClick={() => setSidebarCollapsed(true)}
              title="Thu gọn thanh điều hướng"
              className="hidden lg:flex p-1.5 rounded-lg text-white/60 hover:text-white hover:bg-white/10 cursor-pointer transition"
            >
              <PanelLeftClose className="w-4 h-4" />
            </button>
          )}
          <button
            type="button"
            aria-label="Đóng menu"
            onClick={() => setMobileMenuOpen(false)}
            className="lg:hidden p-1.5 rounded-lg text-white/75 hover:text-white hover:bg-white/10 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Navigation (6 Template Screens + AI Agent + Governance) */}
        <nav className={`flex-1 pt-2 flex flex-col gap-1 overflow-y-auto ${sidebarCollapsed ? 'lg:px-2 px-3' : 'px-3'}`}>
          {navItems.map((item) => {
            const Icon = item.icon
            const active = tab === item.key
            return (
              <button
                key={item.key}
                type="button"
                title={sidebarCollapsed ? item.label : undefined}
                onClick={() => {
                  if (item.key === 'smart-note') setSmartNoteTarget(null)
                  setTab(item.key)
                  setMobileMenuOpen(false)
                }}
                className={`w-full flex items-center gap-3 rounded-lg text-[13.5px] transition text-left cursor-pointer hover:bg-white/6 ${
                  sidebarCollapsed ? 'lg:justify-center lg:px-0 px-3.5 py-2.5' : 'px-3.5 py-2.5'
                }`}
                style={{
                  backgroundColor: active ? 'rgba(255,255,255,0.12)' : 'transparent',
                  color: active ? '#ffffff' : 'rgba(255,255,255,0.78)',
                  fontWeight: active ? 700 : 500,
                  borderLeft: active ? `3px solid ${T.accent}` : '3px solid transparent',
                }}
              >
                <Icon
                  className="w-4 h-4 shrink-0"
                  style={{ color: active ? '#ffffff' : 'rgba(255,255,255,0.70)' }}
                />
                <span className={`truncate ${sidebarCollapsed ? 'lg:hidden' : ''}`}>{item.label}</span>
                {item.badge && (
                  <span
                    className={`ml-auto text-[9.5px] font-extrabold px-1.5 py-0.5 rounded-full text-white ${
                      sidebarCollapsed ? 'lg:hidden' : ''
                    }`}
                    style={{ backgroundColor: T.accent }}
                  >
                    {item.badge}
                  </span>
                )}
                {item.key === 'governance' && leads.length > 0 && (
                  <span
                    className={`ml-auto text-[10px] font-bold px-1.5 py-0.5 rounded-full text-white ${
                      sidebarCollapsed ? 'lg:hidden' : ''
                    }`}
                    style={{ backgroundColor: 'rgba(236,34,39,0.85)' }}
                  >
                    {leads.length}
                  </span>
                )}
              </button>
            )
          })}
        </nav>

        {/* Bottom Authenticated User Profile & Logout */}
        <div
          className={`space-y-2.5 ${sidebarCollapsed ? 'lg:p-2.5 p-3.5' : 'p-3.5'}`}
          style={{ borderTop: `1px solid ${T.sidebarBorder}` }}
        >
          <div className={`flex items-center gap-2.5 ${sidebarCollapsed ? 'lg:justify-center' : ''}`}>
            <div
              className="w-9 h-9 rounded-full flex items-center justify-center font-bold text-xs text-white shrink-0"
              style={{ backgroundColor: T.accent }}
              title={`${currentUser.display_name || currentUser.username} (${currentUser.username})`}
            >
              {(currentUser.display_name || currentUser.username).slice(0, 2).toUpperCase()}
            </div>
            <div className={`min-w-0 flex-1 ${sidebarCollapsed ? 'lg:hidden' : ''}`}>
              <div className="text-[13px] font-semibold text-white truncate">
                {currentUser.display_name || currentUser.username}
              </div>
              <div className="text-[11px] text-white/60 truncate">
                {ROLE_LABELS[currentUser.role_name] || currentUser.role_name} ·{' '}
                {currentUser.branch_id === 'ALL' ? 'Toàn hàng' : currentUser.branch_id}
                {currentUser.can_view_pii ? '' : ' · Che PII'}
              </div>
            </div>
          </div>

          <div
            className={`flex items-center gap-2 bg-white/8 border border-white/12 rounded-lg py-1.5 ${
              sidebarCollapsed ? 'lg:justify-center lg:px-1 px-2.5 justify-between' : 'justify-between px-2.5'
            }`}
          >
            <span className={`inline-flex items-center gap-1.5 text-[11px] text-white/75 font-mono truncate ${sidebarCollapsed ? 'lg:hidden' : ''}`}>
              <Shield className="w-3.5 h-3.5 shrink-0" style={{ color: '#93c5fd' }} />
              {currentUser.username}
            </span>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-bold text-white/90 hover:text-white hover:bg-white/15 transition shrink-0 cursor-pointer"
              title="Đăng xuất khỏi hệ thống"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span className={sidebarCollapsed ? 'lg:hidden' : ''}>Đăng xuất</span>
            </button>
          </div>
        </div>
      </aside>

      {/* ================= MAIN WORKSPACE ================= */}
      <div className="flex-1 min-w-0 h-full flex flex-col overflow-hidden">
        {/* Top Header Bar */}
        <header
          className="shrink-0 px-4 sm:px-6 lg:px-8 pt-4 lg:pt-5 pb-3.5 flex items-center justify-between gap-3 sm:gap-4"
          style={{ backgroundColor: T.pageBg }}
        >
          <div className="min-w-0 flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              aria-label="Mở menu điều hướng"
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden p-2 rounded-lg bg-white border hover:bg-[#f5f8fd] shrink-0 cursor-pointer"
              style={{ borderColor: T.cardBorder, color: T.textHeading }}
            >
              <Menu className="w-4 h-4" />
            </button>
            {tab === 'c360' ? (
              <button
                type="button"
                onClick={() => setTab('list')}
                className="inline-flex items-center gap-1.5 text-[13px] font-semibold transition hover:opacity-80 cursor-pointer truncate"
                style={{ color: T.textSecondary }}
              >
                <ArrowLeft className="w-3.5 h-3.5 shrink-0" />
                <span className="truncate">Quay lại Danh sách KH</span>
              </button>
            ) : (
              <div className="flex items-center gap-2 min-w-0">
                <h1
                  className="text-[17px] sm:text-[21px] lg:text-[22px] font-extrabold tracking-tight truncate"
                  style={{ color: T.textHeading }}
                >
                  {pageTitles[tab]}
                </h1>
                {tab === 'smart-note' && (
                  <span
                    className="hidden sm:inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold shrink-0"
                    style={{ backgroundColor: T.primaryLight, color: T.primary }}
                  >
                    <Sparkles className="w-3 h-3" />
                    Trích xuất AI
                  </span>
                )}
              </div>
            )}
          </div>

          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            {/* Light / Dark Mode Icon Button */}
            <button
              type="button"
              onClick={toggleTheme}
              title={isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
              aria-label={isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
              className="w-8 h-8 rounded-full inline-flex items-center justify-center border bg-white hover:bg-[#f5f8fd] transition cursor-pointer"
              style={{
                borderColor: T.cardBorder,
                color: T.textSecondary,
              }}
            >
              {isDark ? (
                <Sun className="w-4 h-4 text-amber-400" />
              ) : (
                <Moon className="w-4 h-4" style={{ color: T.primary }} />
              )}
            </button>

            {/* Live AI Engine Pill (Gemini Live / OCI GenAI Live / Local RAG) */}
            <div
              className="hidden md:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11.5px] font-semibold border bg-white"
              style={{
                borderColor:
                  status?.ai_mode === 'GEMINI_LIVE' || status?.ai_mode === 'OCI_GENAI_LIVE'
                    ? '#b8e4cf'
                    : T.cardBorder,
                color:
                  status?.ai_mode === 'GEMINI_LIVE' || status?.ai_mode === 'OCI_GENAI_LIVE'
                    ? T.successDark
                    : T.textSecondary,
              }}
              title={status?.ai_model || 'Local RAG'}
            >
              <span
                className="w-1.5 h-1.5 rounded-full"
                style={{
                  backgroundColor:
                    status?.ai_mode === 'GEMINI_LIVE' || status?.ai_mode === 'OCI_GENAI_LIVE'
                      ? T.success
                      : T.primary,
                }}
              />
              {status?.ai_mode === 'GEMINI_LIVE'
                ? 'Gemini Live'
                : status?.ai_mode === 'OCI_GENAI_LIVE'
                  ? 'OCI GenAI Live'
                  : 'Local Policy RAG'}
            </div>

            {/* Live AIDP Delta Sharing Pill */}
            <button
              type="button"
              onClick={() => setShowShareModal(true)}
              className="inline-flex items-center gap-1.5 px-2.5 sm:px-3 py-1.5 rounded-full text-[11px] sm:text-[11.5px] font-semibold border transition hover:shadow-xs cursor-pointer"
              style={{
                backgroundColor:
                  status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? T.successBg : T.primaryLight,
                borderColor:
                  status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? '#b8e4cf' : '#c3d6f5',
                color:
                  status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? T.successDark : T.primaryDark,
              }}
            >
              <span
                className="w-1.5 h-1.5 rounded-full shrink-0"
                style={{
                  backgroundColor:
                    status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? T.success : T.primary,
                }}
              />
              <span className="hidden sm:inline">
                {status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? 'AIDP Live' : 'Nối AIDP (.share)'}
              </span>
              <span className="sm:hidden">AIDP</span>
            </button>

            <button
              type="button"
              onClick={() => {
                loadMeta()
                loadWorkspaceData(username, period)
                if (tab === 'c360') loadCustomer(selectedCif, username)
                showToast('Đã đồng bộ dữ liệu mới nhất')
              }}
              className="p-2 rounded-lg bg-white border hover:bg-[#f5f8fd] transition cursor-pointer"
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
        <main className="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 pb-8 lg:pb-10">
          {tab === 'dashboard' && (
            <ExecutiveDashboardView
              dashboard={dashboard}
              username={username}
              period={period}
              onChangePeriod={setPeriod}
              onOpenCustomer={openCustomerIn360}
              onNavigate={setTab}
              onFilterRm={handleFilterRmFromDashboard}
            />
          )}

          {tab === 'list' && (
            <CustomerListView
              username={username}
              customerListData={customerListData}
              search={search}
              setSearch={setSearch}
              segmentFilter={segmentFilter}
              setSegmentFilter={setSegmentFilter}
              branchFilter={branchFilter}
              setBranchFilter={setBranchFilter}
              rmFilter={rmFilter}
              setRmFilter={setRmFilter}
              careFilter={careFilter}
              setCareFilter={setCareFilter}
              suppressedOnly={suppressedOnly}
              setSuppressedOnly={setSuppressedOnly}
              onOpenCustomer={openCustomerIn360}
              onOpenSmartNoteFor={openSmartNoteFor}
              onAskAiForCustomer={askAiForCustomer}
              onReload={() => loadWorkspaceData(username, period)}
              showToast={showToast}
            />
          )}

          {tab === 'c360' && (
            <Customer360View
              username={username}
              status={status}
              selectedCif={selectedCif}
              customerDetail={customerDetail}
              detailError={detailError}
              visibleCustomers={allVisibleCustomers}
              onSelectCif={(cif) => loadCustomer(cif, username)}
              onOpenLeadModal={setLeadModal}
              onOpenPdfPage={openSourceDoc}
              onAskAiForCustomer={askAiForCustomer}
              onRefreshCustomer={() => {
                loadCustomer(selectedCif, username)
                loadWorkspaceData(username, period)
              }}
              showToast={showToast}
            />
          )}

          {tab === 'agent' && (
            <AiAgentWorkspace
              username={username}
              currentUser={currentUser}
              launchPayload={agentLaunchPayload}
              onClearLaunch={() => setAgentLaunchPayload(null)}
              onOpenCitation={openSourceDoc}
              onOpenCustomer360={openCustomerIn360}
              onLeadCreated={() => {
                loadWorkspaceData(username, period)
                if (selectedCif) loadCustomer(selectedCif, username)
              }}
              onGoToLeads={() => {
                loadWorkspaceData(username, period)
                setTab('governance')
              }}
              showToast={showToast}
            />
          )}

          {tab === 'portfolio' && (
            <RmPortfolioView
              username={username}
              status={status}
              customers={allVisibleCustomers}
              onOpenCustomer={openCustomerIn360}
              onOpenLeadModal={setLeadModal}
              onOpenPdfPage={openSourceDoc}
              onDataChanged={() => loadWorkspaceData(username, period)}
              showToast={showToast}
            />
          )}

          {tab === 'smart-note' && (
            <SmartNoteWorkspace
              key={smartNoteTarget ? `sn-${smartNoteTarget.cif}` : `sn-standalone-${username}`}
              username={username}
              customers={allVisibleCustomers}
              lockedCustomer={smartNoteTarget}
              onSaved={() => {
                loadWorkspaceData(username, period)
                if (selectedCif) loadCustomer(selectedCif, username)
              }}
              showToast={showToast}
            />
          )}

          {tab === 'ai' && <AiPerformanceView username={username} showToast={showToast} />}

          {tab === 'governance' && (
            <GovernanceView
              leads={leads}
              dashboard={dashboard}
              policies={policies}
              auditLogs={auditLogs}
              onReload={() => loadWorkspaceData(username, period)}
              onDeleteLead={handleDeleteLead}
              onOpenCustomer={openCustomerIn360}
              onOpenPdfPage={openSourceDoc}
            />
          )}
        </main>
      </div>

      {/* ================= SHARED MODALS & SOURCE DOCUMENT DRAWER ================= */}
      <AidpShareModal
        open={showShareModal}
        onClose={() => setShowShareModal(false)}
        status={status}
        shareName={shareName}
        setShareName={setShareName}
        shareText={shareText}
        setShareText={setShareText}
        shareMsg={shareMsg}
        onConnect={handleConnectAidp}
      />

      <SourceDocDrawer
        docState={sourceDocState}
        policies={policies}
        onClose={() => setSourceDocState(null)}
      />

      <LeadConfirmationModal
        leadModal={leadModal}
        setLeadModal={setLeadModal}
        leadSaving={leadSaving}
        onConfirm={handleConfirmLead}
      />
    </div>
  )
}
