import React, { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  BookOpen,
  Bot,
  Briefcase,
  CheckCircle2,
  Cpu,
  FileEdit,
  Gauge,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  RefreshCw,
  Search,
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
import AgentBuilderPage from './pages/AgentBuilderPage'
import RmPortfolioView from './pages/RmPortfolioPage'
import SmartNoteWorkspace from './pages/SmartNotePage'
import KnowledgeBasePage from './pages/KnowledgeBasePage'
import KbmPortalPage from './pages/KbmPortalPage'
import AiPerformanceView from './pages/AiPerformancePage'
import GovernanceView from './pages/GovernancePage'
import AdminPage from './pages/AdminPage'
import SourceDocDrawer from './components/SourceDocDrawer'
import CustomerQuickDrawer from './components/CustomerQuickDrawer'
import AlertBellMenu from './components/AlertBellMenu'
import { AidpShareModal, LeadConfirmationModal } from './components/SharedModals'

const VALID_TABS = new Set(['dashboard', 'list', 'c360', 'agent', 'agents', 'portfolio', 'smart-note', 'kbm', 'kbm-portal', 'ai', 'leads', 'governance', 'admin'])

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

  const [period, setPeriod] = useState('12/2026')
  const [dashboardBranch, setDashboardBranch] = useState('ALL')
  const [globalQuery, setGlobalQuery] = useState('')
  const [globalOpen, setGlobalOpen] = useState(false)
  const globalInputRef = useRef(null)
  const isPopNavRef = useRef(false)
  const hasSyncedUrlRef = useRef(false)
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
  const [quickDrawerCif, setQuickDrawerCif] = useState(null)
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

  const loadWorkspaceData = async (u = username, p = period, br = dashboardBranch) => {
    if (!u) return null
    try {
      const [dash, custs, lds, logs] = await Promise.all([
        api.getDashboard(u, p, br),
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

  // Bootstrap authentication session via HttpOnly Cookie on mount
  useEffect(() => {
    api
      .getMe()
      .then((res) => setAuthUser(res.user))
      .catch(() => {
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

  // Sync clean URL path (/dashboard, /c360/200001, /agent...) & push onto browser history for Back (<) / Forward (>)
  useEffect(() => {
    if (typeof window === 'undefined' || authChecking) return
    const nextPath = !authUser
      ? '/login'
      : tab === 'c360' && selectedCif
        ? `/c360/${selectedCif}`
        : `/${tab}`
    if (window.location.pathname !== nextPath || window.location.hash) {
      if (!authUser || !hasSyncedUrlRef.current || isPopNavRef.current) {
        window.history.replaceState(null, '', nextPath)
      } else {
        window.history.pushState(null, '', nextPath)
      }
    }
    hasSyncedUrlRef.current = true
    isPopNavRef.current = false
  }, [tab, selectedCif, authUser, authChecking])

  useEffect(() => {
    if (typeof window === 'undefined') return
    const onPopState = () => {
      isPopNavRef.current = true
      const r = readInitialRoute()
      setTab(r.tab)
      if (r.cif) {
        setSelectedCif(r.cif)
        if (r.tab === 'c360' && authUser?.username) {
          loadCustomer(r.cif, authUser.username)
        }
      }
    }
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [authUser?.username])

  // Cmd+K / Ctrl+K shortcut for Global Customer Search
  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        globalInputRef.current?.focus()
        setGlobalOpen(true)
      } else if (e.key === 'Escape') {
        setGlobalOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => {
    if (!authUser) return
    loadMeta()
    loadWorkspaceData(authUser.username, period, dashboardBranch).then((custs) => {
      const list = custs?.customers || []
      const hasCurrent = list.some((c) => String(c.cif) === String(selectedCif))
      const targetCif = hasCurrent ? selectedCif : list[0]?.cif
      if (targetCif) loadCustomer(targetCif, authUser.username)
    })
  }, [authUser, period, dashboardBranch])

  useEffect(() => {
    if (!authUser) return
    const t = setTimeout(() => {
      loadCustomers(authUser.username)
    }, 180)
    return () => clearTimeout(t)
  }, [search, segmentFilter, branchFilter, rmFilter, careFilter, suppressedOnly, authUser])

  const handleLoginSuccess = (user) => {
    setSearch('')
    setDashboardBranch('ALL')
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
    setQuickDrawerCif(null)
    setTab('c360')
    setMobileMenuOpen(false)
    loadCustomer(cif, username)
  }

  const previewCustomer = (cif) => {
    if (!cif) return
    setQuickDrawerCif(String(cif))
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

  const perms = currentUser?.permissions
  const allowedTabs = new Set(
    perms?.tabs || ['dashboard', 'list', 'c360', 'portfolio', 'leads', 'agent', 'agents', 'smart-note', 'ai']
  )
  const caps = new Set(perms?.capabilities || [])
  const canAccessAdmin = allowedTabs.has('admin') || currentUser?.role_name === 'HO_ADMIN' || currentUser?.role_name === 'BRANCH_MANAGER'

  useEffect(() => {
    if (!authUser || !perms?.tabs?.length) return
    const normalized = tab === 'governance' ? 'leads' : tab === 'kbm-portal' ? 'kbm' : tab
    if (!allowedTabs.has(normalized)) {
      setTab(perms.default_tab || perms.tabs[0] || 'list')
    }
  }, [authUser?.username, tab])

  const allNavGroups = [
    {
      label: 'Business',
      items: [
        { key: 'dashboard', label: 'Executive View', icon: Gauge },
        { key: 'list', label: 'Customer List', icon: Users },
        { key: 'c360', label: 'Customer 360', icon: UserCheck },
        { key: 'portfolio', label: 'RM Portfolio', icon: Target },
        { key: 'leads', label: 'Leads', icon: Briefcase },
      ],
    },
    {
      label: 'AI Copilot',
      items: [
        { key: 'agent', label: 'AI Assistant', icon: Bot, badge: 'Live' },
        { key: 'agents', label: 'My Agents', icon: Cpu },
        { key: 'smart-note', label: 'Smart Note', icon: FileEdit, badge: 'AI' },
        { key: 'kbm', label: 'KBM', icon: BookOpen },
        { key: 'ai', label: 'AI Performance', icon: BarChart3 },
      ],
    },
    {
      label: 'Admin',
      items: [{ key: 'admin', label: 'System Admin', icon: Shield }],
    },
  ]

  const navGroups = allNavGroups
    .map((g) => ({
      ...g,
      items: g.items.filter((it) => allowedTabs.has(it.key)),
    }))
    .filter((g) => g.items.length > 0)

  const pageTitles = {
    dashboard: 'Executive View',
    list: 'Customer List',
    c360: 'Customer 360',
    agent: 'AI Assistant · C360 & Policy RAG',
    agents: 'My Agents',
    portfolio: 'RM Portfolio',
    'smart-note': 'Smart Note',
    kbm: 'Knowledge Base',
    ai: 'AI Performance',
    leads: 'Leads',
    governance: 'Leads',
    admin: 'System Admin',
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

  // Standalone KBM Platform Portal (Option A: dedicated workspace without VietABank C360 sidebar)
  if (tab === 'kbm-portal') {
    return (
      <>
        <KbmPortalPage
          currentUser={currentUser}
          canManageKb={caps.has('manage_kb')}
          isDark={isDark}
          toggleTheme={toggleTheme}
          onBackToC360={() => setTab('kbm')}
          onOpenSourceDoc={openSourceDoc}
          showToast={showToast}
        />
        <SourceDocDrawer
          docState={sourceDocState}
          policies={policies}
          onClose={() => setSourceDocState(null)}
        />
        {toast && (
          <div
            className="fixed bottom-5 right-5 z-[60] px-4 py-2.5 rounded-xl shadow-xl border text-[13px] font-semibold flex items-center gap-2 fade-up"
            style={{
              backgroundColor: toast.type === 'error' ? T.errorBg : T.cardBg,
              borderColor: toast.type === 'error' ? T.error : T.cardBorder,
              color: toast.type === 'error' ? T.errorDark : T.textHeading,
            }}
          >
            {toast.type === 'error' ? (
              <AlertTriangle className="w-4 h-4 shrink-0" />
            ) : (
              <CheckCircle2 className="w-4 h-4 shrink-0" style={{ color: T.success }} />
            )}
            {toast.msg}
          </div>
        )}
      </>
    )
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

        {/* Navigation grouped by domain: Kinh doanh · Trợ lý AI · Quản trị */}
        <nav className={`flex-1 pt-2 flex flex-col gap-3 overflow-y-auto ${sidebarCollapsed ? 'lg:px-2 px-3' : 'px-3'}`}>
          {navGroups.map((group) => (
            <div key={group.label} className="space-y-0.5">
              {!sidebarCollapsed && (
                <div className="px-3.5 pb-1 text-[10px] font-bold uppercase tracking-wider text-white/45">
                  {group.label}
                </div>
              )}
              {group.items.map((item) => {
                const Icon = item.icon
                const active = tab === item.key || (item.key === 'leads' && tab === 'governance')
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
                      sidebarCollapsed ? 'lg:justify-center lg:px-0 px-3.5 py-2.5' : 'px-3.5 py-2'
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
                    {item.key === 'leads' && leads.length > 0 && (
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
            </div>
          ))}
        </nav>

        {/* Bottom Authenticated User Profile & Logout */}
        <div
          className={`${sidebarCollapsed ? 'lg:px-2 lg:py-3 px-3.5 py-3' : 'px-3.5 py-3'}`}
          style={{ borderTop: `1px solid ${T.sidebarBorder}` }}
        >
          {(() => {
            const fullName = (currentUser.display_name || currentUser.username || '').trim()
            const parts = fullName.split(/\s+/).filter(Boolean)
            const initials =
              parts.length >= 2
                ? `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
                : fullName.slice(0, 2).toUpperCase()
            const roleMeta = `${ROLE_LABELS[currentUser.role_name] || currentUser.role_name} · ${
              currentUser.branch_id === 'ALL' ? 'Toàn hàng' : currentUser.branch_id
            }`
            return (
              <div
                className={`flex items-center ${
                  sidebarCollapsed ? 'lg:flex-col lg:gap-2.5 gap-2.5' : 'gap-2.5'
                }`}
              >
                <div
                  className="w-8 h-8 rounded-full flex items-center justify-center font-bold text-[11px] tracking-wide text-white shrink-0 bg-white/15"
                  title={`${fullName} (@${currentUser.username}) · ${roleMeta}`}
                >
                  {initials}
                </div>
                <div className={`min-w-0 flex-1 ${sidebarCollapsed ? 'lg:hidden' : ''}`}>
                  <div className="text-[12.5px] font-semibold text-white truncate leading-tight" title={fullName}>
                    {fullName}
                  </div>
                  <div className="text-[10.5px] text-white/60 truncate mt-0.5 leading-tight" title={`${roleMeta} (@${currentUser.username})`}>
                    {roleMeta}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="w-7 h-7 rounded-lg flex items-center justify-center text-white/60 hover:text-white hover:bg-white/10 transition shrink-0 cursor-pointer"
                  title={`Đăng xuất (${currentUser.username})`}
                  aria-label="Đăng xuất"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            )
          })()}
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
            {/* Global Customer Quick Search (Cmd+K) */}
            <div className="relative hidden md:block w-56 lg:w-64">
              <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 pointer-events-none" style={{ color: T.textLight }} />
              <input
                ref={globalInputRef}
                value={globalQuery}
                onFocus={() => setGlobalOpen(true)}
                onBlur={() => setTimeout(() => setGlobalOpen(false), 160)}
                onChange={(e) => {
                  setGlobalQuery(e.target.value)
                  setGlobalOpen(true)
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && globalQuery.trim()) {
                    const q = globalQuery.trim().toLowerCase()
                    const first = allVisibleCustomers.find(
                      (c) => String(c.cif).includes(q) || (c.full_name || '').toLowerCase().includes(q)
                    )
                    if (first) {
                      previewCustomer(first.cif)
                      setGlobalQuery('')
                      setGlobalOpen(false)
                    }
                  }
                }}
                placeholder="Tìm nhanh CIF / Tên KH... (⌘K)"
                className="w-full pl-8 pr-3 py-1.5 rounded-full text-xs border bg-white focus:outline-none transition"
                style={{ borderColor: T.cardBorder, color: T.textHeading }}
              />
              {globalOpen && globalQuery.trim().length > 0 && (
                <div
                  className="absolute right-0 mt-1.5 w-80 rounded-xl border shadow-xl overflow-hidden z-50 bg-white"
                  style={{ borderColor: T.cardBorder }}
                >
                  {(() => {
                    const q = globalQuery.trim().toLowerCase()
                    const hits = allVisibleCustomers
                      .filter((c) => String(c.cif).includes(q) || (c.full_name || '').toLowerCase().includes(q))
                      .slice(0, 6)
                    if (hits.length === 0) {
                      return (
                        <div className="px-3 py-3 text-xs text-center" style={{ color: T.textMuted }}>
                          Không tìm thấy khách hàng khớp "{globalQuery}"
                        </div>
                      )
                    }
                    return hits.map((c) => (
                      <button
                        key={c.cif}
                        type="button"
                        onMouseDown={(e) => {
                          e.preventDefault()
                          previewCustomer(c.cif)
                          setGlobalQuery('')
                          setGlobalOpen(false)
                        }}
                        className="w-full px-3 py-2 text-left flex items-center justify-between gap-2 hover:bg-[#f0f5fc] transition cursor-pointer"
                        style={{ borderBottom: `1px solid ${T.divider}` }}
                      >
                        <div className="min-w-0">
                          <div className="text-xs font-bold truncate" style={{ color: T.textHeading }}>
                            {c.full_name}
                          </div>
                          <div className="text-[10.5px]" style={{ color: T.textMuted }}>
                            CIF {c.cif} · {c.branch_id} · {c.segment}
                          </div>
                        </div>
                        {c.sales_suppressed ? (
                          <span className="text-[10px] font-bold shrink-0" style={{ color: T.errorDark }}>
                            Chặn bán
                          </span>
                        ) : (
                          <span className="text-[10px] font-semibold shrink-0" style={{ color: T.primary }}>
                            Xem 360 ›
                          </span>
                        )}
                      </button>
                    ))
                  })()}
                </div>
              )}
            </div>

            {/* Real-time RM Alert Bell */}
            <AlertBellMenu
              username={username}
              onPreviewCustomer={previewCustomer}
              showToast={showToast}
            />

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

            {/* Technical AI Engine & AIDP Pills — shown ONLY to HO_ADMIN to keep RM/Business topbar clean */}
            {currentUser?.role_name === 'HO_ADMIN' && (
              <>
                <div
                  className="hidden xl:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11.5px] font-semibold border bg-white"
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

                <button
                  type="button"
                  onClick={() => setShowShareModal(true)}
                  className="hidden xl:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11.5px] font-semibold border transition hover:shadow-xs cursor-pointer"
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
                  <span>{status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? 'AIDP Live' : 'Nối AIDP (.share)'}</span>
                </button>
              </>
            )}

            <button
              type="button"
              onClick={() => {
                loadMeta()
                loadWorkspaceData(username, period, dashboardBranch)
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
              branchId={dashboardBranch}
              onChangeBranch={setDashboardBranch}
              canFilterBranch={currentUser?.branch_id === 'ALL'}
              canOpenLeads={allowedTabs.has('leads')}
              onOpenSuppressedList={() => {
                setSuppressedOnly(true)
                setTab('list')
              }}
              onOpenCustomer={previewCustomer}
              onNavigate={setTab}
              onFilterRm={handleFilterRmFromDashboard}
            />
          )}

          {tab === 'list' && (
            <CustomerListView
              username={username}
              customerListData={customerListData}
              canCreateCustomer={caps.has('create_customer')}
              canCreateLead={caps.has('create_lead')}
              canCreateSmartNote={caps.has('create_smart_note')}
              canAssignRm={caps.has('manage_branch_users')}
              canFilterBranch={currentUser?.branch_id === 'ALL'}
              canExport={currentUser?.role_name !== 'BRANCH_TELESALES'}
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
              onOpenCustomer={previewCustomer}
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
              canCreateLead={caps.has('create_lead')}
              canCreateSmartNote={caps.has('create_smart_note')}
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
                setTab('leads')
              }}
              showToast={showToast}
            />
          )}

          {tab === 'agents' && (
            <AgentBuilderPage
              username={username}
              currentUser={currentUser}
              onRunAgent={(ag) => {
                setAgentLaunchPayload({
                  id: Date.now(),
                  agentId: ag.agent_id,
                  onlySelect: true,
                })
                setTab('agent')
                setMobileMenuOpen(false)
              }}
              showToast={showToast}
            />
          )}

          {tab === 'portfolio' && (
            <RmPortfolioView
              username={username}
              status={status}
              customers={allVisibleCustomers}
              onOpenCustomer={previewCustomer}
              onAskAiForCustomer={askAiForCustomer}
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

          {tab === 'kbm' && (
            <KnowledgeBasePage
              currentUser={currentUser}
              canManageKb={caps.has('manage_kb')}
              onOpenSourceDoc={openSourceDoc}
              showToast={showToast}
            />
          )}

          {tab === 'ai' && (
            <AiPerformanceView
              username={username}
              canFilterBranch={currentUser?.branch_id === 'ALL'}
              showToast={showToast}
            />
          )}

          {(tab === 'leads' || tab === 'governance') && allowedTabs.has('leads') && (
            <GovernanceView
              leads={leads}
              dashboard={dashboard}
              policies={policies}
              auditLogs={auditLogs}
              username={username}
              canDeleteLead={caps.has('delete_lead')}
              canUpdateLead={caps.has('create_lead')}
              canFilterBranch={currentUser?.branch_id === 'ALL'}
              onReload={() => loadWorkspaceData(username, period, dashboardBranch)}
              onDeleteLead={handleDeleteLead}
              onOpenCustomer={previewCustomer}
              onOpenPdfPage={openSourceDoc}
              showToast={showToast}
            />
          )}

          {tab === 'admin' && canAccessAdmin && (
            <AdminPage
              currentUser={currentUser}
              dashboard={dashboard}
              policies={policies}
              auditLogs={auditLogs}
              onReloadWorkspace={() => loadWorkspaceData(username, period)}
              onOpenCustomer={previewCustomer}
              onOpenPdfPage={openSourceDoc}
              showToast={showToast}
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

      <CustomerQuickDrawer
        cif={quickDrawerCif}
        username={username}
        onClose={() => setQuickDrawerCif(null)}
        onOpenFull360={(cif) => openCustomerIn360(cif)}
        onAskAboutCustomer={(cif, fullName) => {
          setQuickDrawerCif(null)
          askAiForCustomer({ cif, full_name: fullName })
        }}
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
