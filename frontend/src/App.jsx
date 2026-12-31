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
import { friendlyError } from './lib/format'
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
import { AiCopilotDrawer, CommandPaletteModal, SmartNoteDrawer } from './components/WorkspaceDrawers'

import {allNavGroups,pageTitles,VALID_TABS} from './navigation'
import { refreshPage } from './lib/refresh'
import ToolRegistryPage from './pages/ToolRegistryPage'
import AiGatewayPage from './pages/AiGatewayPage'
import DataIngestionPage from './pages/DataIngestionPage'
import KnowledgeAdminPage from './pages/KnowledgeAdminPage'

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

  // 1-to-1 RBAC navigation + true Back memory for Customer 360 detail view
  const [tab, setTab] = useState(() => (initialRoute.tab === 'governance' ? 'leads' : initialRoute.tab))
  const [prevTab, setPrevTab] = useState('list')
  const [status, setStatus] = useState(null)

  const [period, setPeriod] = useState('12/2026')
  const [dashboardBranch, setDashboardBranch] = useState('ALL')
  const [dashboardRegion, setDashboardRegion] = useState('ALL')
  const [cmdPaletteOpen, setCmdPaletteOpen] = useState(false)
  const isPopNavRef = useRef(false)
  const hasSyncedUrlRef = useRef(false)
  const [dashboard, setDashboard] = useState(null)
  const [dashboardError, setDashboardError] = useState(null)
  const [customerListData, setCustomerListData] = useState(null)
  const [customersError, setCustomersError] = useState(null)
  const [customerPickerList, setCustomerPickerList] = useState([])
  const customerPickerLoadedForRef = useRef('')

  const [selectedCif, setSelectedCif] = useState(initialRoute.cif)
  const [customerDetail, setCustomerDetail] = useState(null)
  const [detailError, setDetailError] = useState(null)

  const [smartNoteTarget, setSmartNoteTarget] = useState(null)
  const [agentLaunchPayload, setAgentLaunchPayload] = useState(null)

  const [leads, setLeads] = useState([])
  const [leadsError, setLeadsError] = useState(null)
  const [policies, setPolicies] = useState([])
  const policiesLoadedRef = useRef(false)

  // Customer List filters & server-side pagination state
  const [search, setSearch] = useState('')
  const [segmentFilter, setSegmentFilter] = useState('ALL')
  const [branchFilter, setBranchFilter] = useState('ALL')
  const [rmFilter, setRmFilter] = useState('ALL')
  const [careFilter, setCareFilter] = useState('ALL')
  const [suppressedOnly, setSuppressedOnly] = useState(false)
  const [listPage, setListPage] = useState(1)
  const [listPageSize, setListPageSize] = useState(10)

  // Modals & Drawers
  const [showShareModal, setShowShareModal] = useState(false)
  const [shareText, setShareText] = useState('')
  const [shareName, setShareName] = useState('user01_vietabank_nbo_share')
  const [shareMsg, setShareMsg] = useState(null)

  const [leadModal, setLeadModal] = useState(null)
  // Suggested notes come from the server with a decimal point: "9.56 tỷ" -> "9,56 tỷ"
  const openLeadModal = (lead) =>
    setLeadModal(lead && { ...lead, notes: String(lead.notes || '').replace(/(\d)\.(\d+)(?= (?:tỷ|tr)(?:\s|$))/g, '$1,$2') })
  const [leadSaving, setLeadSaving] = useState(false)
  const [sourceDocState, setSourceDocState] = useState(null)
  const [quickDrawerCif, setQuickDrawerCif] = useState(null)
  const [smartNoteDrawerCust, setSmartNoteDrawerCust] = useState(null)
  const [copilotTarget, setCopilotTarget] = useState(null)
  const [toast, setToast] = useState(null)
  const [gwSection, setGwSection] = useState(null)
  const [kbmSubView, setKbmSubView] = useState('')
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [sidebarPinned, setSidebarPinned] = useState(true)

  const ensurePolicies = async () => {
    if (policiesLoadedRef.current) return
    try {
      const pol = await api.getPolicies()
      setPolicies(pol.articles || [])
      policiesLoadedRef.current = true
    } catch {
      // fallback policies are optional when KBM :8100 is live
    }
  }

  // Reading a source next to the chat needs the width of the navigation labels
  const sidebarCollapsed = !sidebarPinned || Boolean(sourceDocState?.index)

  const openSourceDoc = (pageOrCitation) => {
    if (pageOrCitation === null || pageOrCitation === undefined) {
      setSourceDocState(null)
      return
    }
    if (typeof pageOrCitation === 'number') {
      ensurePolicies()
      setSourceDocState({ page: pageOrCitation })
    } else {
      if (!pageOrCitation.doc_id) ensurePolicies()
      setSourceDocState(pageOrCitation)
    }
  }

  const showToast = (msg, type = 'success') => {
    const clean = type === 'error' ? friendlyError(msg) : msg
    setToast({ msg: clean, type })
    setTimeout(() => setToast(null), 3500)
  }

  const username = authUser?.username || ''
  const currentUser = authUser || {
    username: '',
    display_name: '',
    role_name: '',
    branch_id: 'ALL',
    can_view_pii: 0,
  }
  const perms = currentUser?.permissions
  const allowedTabs = new Set(
    perms?.tabs || ['dashboard', 'list', 'c360', 'portfolio', 'leads', 'agent', 'agents', 'smart-note', 'kbm', 'kbm-work', 'ai']
  )
  const caps = new Set(perms?.capabilities || [])
  // These older addresses open Knowledge Admin, so they follow its visibility
  for (const alias of ['ingestion', 'knowledge-admin'])
    allowedTabs[allowedTabs.has('kbm-admin') ? 'add' : 'delete'](alias)
  const canAccessAdmin = allowedTabs.has('admin')
  const [review,setReview]=useState(false)
  useEffect(()=>{
    if(!username)return
    const refresh=()=>api.getMe().then(({user})=>{
      if(user.username!==username || user.role_name!==authUser.role_name || user.branch_id!==authUser.branch_id || user.can_view_pii!==authUser.can_view_pii || user.can_read_confidential!==authUser.can_read_confidential || JSON.stringify(user.org_unit_codes)!==JSON.stringify(authUser.org_unit_codes) || JSON.stringify(user.permissions)!==JSON.stringify(perms)) window.location.reload()
    }).catch(err=>{if(err.status===401)window.location.reload()})
    const interval=setInterval(refresh,60000)
    window.addEventListener('vab:permissions',refresh)
    window.addEventListener('focus',refresh)
    return ()=>{clearInterval(interval);window.removeEventListener('vab:permissions',refresh);window.removeEventListener('focus',refresh)}
  },[authUser])

  // Dedicated, RBAC-scoped on-demand loaders (no more 8-API fanout on login!)
  const loadStatus = async () => {
    try {
      const st = await api.getStatus()
      setStatus(st)
    } catch (err) {
      showToast(err.message, 'error')
    }
  }

  const loadDashboard = async (u = username, p = period, br = dashboardBranch, rg = dashboardRegion) => {
    if (!u) return
    setDashboardError(null)
    try {
      const dash = await api.getDashboard(u, p, br, rg)
      setDashboard(dash)
    } catch (err) {
      const msg = friendlyError(err)
      setDashboardError(msg)
      showToast(msg, 'error')
    }
  }

  const loadCustomers = async (u = username, pg = listPage, sz = listPageSize) => {
    if (!u) return
    setCustomersError(null)
    try {
      const res = await api.listCustomers({
        username: u,
        search,
        segment: segmentFilter,
        branch_id: branchFilter,
        rm_name: rmFilter,
        care_status: careFilter,
        suppressed_only: suppressedOnly,
        page: pg,
        page_size: sz,
      })
      setCustomerListData(res)
    } catch (err) {
      const msg = friendlyError(err)
      setCustomersError(msg)
      showToast(msg, 'error')
    }
  }

  const ensureCustomerPicker = async (u = username) => {
    if (!u || customerPickerLoadedForRef.current === u) return
    customerPickerLoadedForRef.current = u
    try {
      const res = await api.listCustomers({ username: u, page: 1, page_size: 100 })
      setCustomerPickerList(res.customers || [])
    } catch {
      customerPickerLoadedForRef.current = ''
    }
  }

  const loadLeads = async (u = username) => {
    if (!u) return
    try {
      const lds = await api.listLeads(u)
      setLeads(lds.leads || [])
      setLeadsError(null)
    } catch (err) {
      setLeadsError(friendlyError(err))
      showToast(err.message, 'error')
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
      setDetailError({ message: friendlyError(err), status: err.status })
    }
  }

  const refreshActiveTab = async () => {
    if (!username) return
    if (currentUser?.role_name === 'HO_ADMIN') loadStatus()
    if (tab === 'dashboard' || tab === 'admin') await loadDashboard(username, period, dashboardBranch)
    if (tab === 'list') await loadCustomers(username, listPage, listPageSize)
    if (tab === 'c360' && selectedCif) await loadCustomer(selectedCif, username)
    if (tab === 'leads' || tab === 'governance') await loadLeads(username)
    await refreshPage()
    showToast('Đã tải lại dữ liệu')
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
      setSourceDocState(null)
      setLeads([])
      setCustomerPickerList([])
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

  // Cmd+K / Ctrl+K shortcut for Global Command Palette
  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setCmdPaletteOpen((v) => !v)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  // 1. HO_ADMIN status pills (only fetched for HO_ADMIN)
  useEffect(() => {
    if (!authUser) return
    if (authUser.role_name === 'HO_ADMIN') {
      loadStatus()
    }
  }, [authUser?.username])

  // 2. Leads badge count (only fetched if user has 'leads' tab permission)
  useEffect(() => {
    if (!authUser) return
    const userTabs = new Set(authUser.permissions?.tabs || [])
    if (userTabs.has('leads')) {
      loadLeads(authUser.username)
    }
  }, [authUser?.username])

  // 3. Dashboard data (only fetched when viewing Executive View or Admin Reconciliation)
  useEffect(() => {
    if (!authUser) return
    const userTabs = new Set(authUser.permissions?.tabs || [])
    const canDash = userTabs.has('dashboard') || userTabs.has('admin') || authUser.role_name === 'HO_ADMIN' || authUser.role_name === 'BRANCH_MANAGER'
    if (canDash && (tab === 'dashboard' || tab === 'admin')) {
      loadDashboard(authUser.username, period, dashboardBranch, dashboardRegion)
    }
  }, [authUser?.username, tab, period, dashboardBranch, dashboardRegion])

  // 4. Server-side paginated Customers list (only fetched when on 'list' tab)
  useEffect(() => {
    if (!authUser || tab !== 'list') return
    const t = setTimeout(() => {
      loadCustomers(authUser.username, listPage, listPageSize)
    }, 180)
    return () => clearTimeout(t)
  }, [authUser?.username, tab, search, segmentFilter, branchFilter, rmFilter, careFilter, suppressedOnly, listPage, listPageSize])

  // 5. Customer 360 detail (only fetched when actually viewing 'c360')
  useEffect(() => {
    if (!authUser || tab !== 'c360') return
    if (selectedCif) {
      loadCustomer(selectedCif, authUser.username)
    }
    ensureCustomerPicker(authUser.username)
  }, [authUser?.username, tab, selectedCif])

  // 6. Lazy customer picker for Command Palette (Cmd+K) & standalone Smart Note
  useEffect(() => {
    if (!authUser) return
    if (cmdPaletteOpen || tab === 'smart-note' || Boolean(smartNoteDrawerCust)) {
      ensureCustomerPicker(authUser.username)
    }
  }, [authUser?.username, cmdPaletteOpen, tab, smartNoteDrawerCust])

  // 7. Refresh Leads when explicitly opening Leads tab
  useEffect(() => {
    if (!authUser || (tab !== 'leads' && tab !== 'governance')) return
    const userTabs = new Set(authUser.permissions?.tabs || [])
    if (userTabs.has('leads')) {
      loadLeads(authUser.username)
    }
  }, [authUser?.username, tab])

  const handleLoginSuccess = (user) => {
    setSearch('')
    setDashboardBranch('ALL')
    setSegmentFilter('ALL')
    setBranchFilter('ALL')
    setRmFilter('ALL')
    setCareFilter('ALL')
    setSuppressedOnly(false)
    setListPage(1)
    setDashboard(null)
    setCustomerListData(null)
    setCustomerDetail(null)
    setCustomerPickerList([])
    customerPickerLoadedForRef.current = ''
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
    setSourceDocState(null)
    setAuthUser(null)
    setDashboard(null)
    setCustomerListData(null)
    setCustomerDetail(null)
    setCustomerPickerList([])
    customerPickerLoadedForRef.current = ''
    setLeads([])
    setMobileMenuOpen(false)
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
        decision_id: leadModal.decision_id,
        notes: leadModal.notes || '',
      })
      showToast(`Đã tạo Lead ${res.lead.lead_id} cho ${leadModal.full_name}`)
      setLeadModal(null)
      await loadLeads(username)
      if (tab === 'c360' && selectedCif) await loadCustomer(selectedCif, username)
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
      await loadLeads(username)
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
      await refreshActiveTab()
    } catch (err) {
      setShareMsg({ ok: false, text: err.message })
    }
  }

  const navigateTo = (nextTab) => {
    setTab(nextTab === 'governance' ? 'leads' : nextTab)
  }

  const openCustomerIn360 = (cif) => {
    setQuickDrawerCif(null)
    if (tab !== 'c360') setPrevTab(tab)
    setSelectedCif(String(cif))
    setTab('c360')
    setMobileMenuOpen(false)
  }

  const previewCustomer = (cif) => {
    if (!cif) return
    setQuickDrawerCif(String(cif))
  }

  // Open AI Copilot Drawer in-place (no context-breaking page jump!)
  const askAiForCustomer = (custOrCif) => {
    const cif = typeof custOrCif === 'object' ? String(custOrCif.cif) : String(custOrCif)
    const fullName = typeof custOrCif === 'object' ? custOrCif.full_name || '' : ''
    setQuickDrawerCif(null)
    setCopilotTarget({ cif, full_name: fullName })
  }

  // Promote Copilot inquiry to full-screen AI Assistant workspace when user clicks Expand
  const expandAiForCustomer = (custOrCif) => {
    const cif = typeof custOrCif === 'object' ? String(custOrCif.cif) : String(custOrCif)
    const fullName = typeof custOrCif === 'object' ? custOrCif.full_name || '' : ''
    setAgentLaunchPayload({
      id: Date.now(),
      cif,
      full_name: fullName,
    })
    setTab('agent')
    setMobileMenuOpen(false)
  }

  // Open Smart Note slide-over Drawer in-place (no page jump!)
  const openSmartNoteFor = (cust) => {
    if (!cust) return
    setQuickDrawerCif(null)
    setSmartNoteDrawerCust(cust)
    setMobileMenuOpen(false)
  }

  const handleFilterRmFromDashboard = (rmName) => {
    setRmFilter(rmName)
    setListPage(1)
    setTab('list')
  }

  useEffect(() => {
    if (!authUser || !perms?.tabs?.length) return
    const normalized = tab === 'governance' ? 'leads' : tab === 'kbm-portal' ? 'kbm' : tab
    if (!allowedTabs.has(normalized)) {
      setTab(perms.default_tab || perms.tabs[0] || 'list')
    }
  }, [authUser?.username, tab])

  const navGroups = allNavGroups
    .map((g) => ({
      ...g,
      items: g.items.filter((it) => (it.key === 'admin' ? canAccessAdmin : allowedTabs.has(it.key))),
    }))
    .filter((g) => g.items.length > 0)
  const flatNavItems = navGroups.flatMap((g) => g.items)

  const allVisibleCustomers = customerPickerList.length > 0 ? customerPickerList : customerListData?.customers || []

  if (authChecking) {
    return (
      <div className="h-screen w-screen flex flex-col items-center justify-center gap-3" style={{ backgroundColor: T.pageBg }}>
        <img src="/vietabank-logo.png" alt="VietABank" className="h-10 w-auto object-contain" />
        <div className="text-[13px] font-medium" style={{ color: T.textMuted }}>
          Đang xác thực phiên đăng nhập...
        </div>
      </div>
    )
  }

  if (!authUser) {
    return <LoginPage onLoginSuccess={handleLoginSuccess} />
  }

  // Standalone KBM Platform Portal (Option A: dedicated workspace without VietABank C360 sidebar)
  if (tab === 'kbm-portal' && allowedTabs.has('kbm')) {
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
            role={toast.type === 'error' ? 'alert' : 'status'}
            aria-live="polite"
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
          background: T.sidebarBg,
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
              onClick={() => setSidebarPinned(true)}
              title="Mở rộng thanh điều hướng"
              aria-label="Mở rộng thanh điều hướng"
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
              onClick={() => setSidebarPinned(false)}
              title="Thu gọn thanh điều hướng"
              aria-label="Thu gọn thanh điều hướng"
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
                <div className="px-3.5 pb-1 text-[10.5px] font-bold uppercase tracking-wider text-white/45">
                  {group.label}
                </div>
              )}
              {group.items.map((item) => {
                const Icon = item.icon
                const active =
                  tab === item.key ||
                  (item.key === 'list' && tab === 'c360') ||
                  (item.key === 'leads' && tab === 'governance') ||
                  (item.key === 'kbm-admin' && (tab === 'knowledge-admin' || tab === 'ingestion'))
                return (
                  <button
                    key={item.key}
                    type="button"
                    aria-current={active ? 'page' : undefined}
                    aria-label={sidebarCollapsed ? item.label : undefined}
                    title={sidebarCollapsed ? item.label : undefined}
                    onClick={() => {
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
                        className={`ml-auto text-[10px] leading-none font-extrabold px-1.5 py-1 rounded-full text-white ${
                          sidebarCollapsed ? 'lg:hidden' : ''
                        }`}
                        style={{ backgroundColor: T.accent }}
                      >
                        {item.badge}
                      </span>
                    )}
                    {item.key === 'leads' && (() => {
                      const openCount = leads.filter(
                        (l) => !['CONVERTED', 'CLOSED', 'CANCELLED', 'REJECTED'].includes(String(l.status || '').toUpperCase()),
                      ).length
                      if (openCount <= 0) return null
                      return (
                        <span
                          className={`ml-auto text-[10.5px] leading-none font-bold px-1.5 py-1 rounded-full text-white ${
                            sidebarCollapsed ? 'lg:hidden' : ''
                          }`}
                          style={{ backgroundColor: 'rgba(255,255,255,0.18)' }}
                          title={`${openCount} Lead đang mở / ${leads.length} tổng`}
                        >
                          {openCount}
                        </span>
                      )
                    })()}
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
                  className="w-8 h-8 rounded-full flex items-center justify-center font-bold text-xs tracking-wide text-white shrink-0 bg-white/15"
                  title={`${fullName} (@${currentUser.username}) · ${roleMeta}`}
                >
                  {initials}
                </div>
                <div className={`min-w-0 flex-1 ${sidebarCollapsed ? 'lg:hidden' : ''}`}>
                  <div className="text-[12.5px] font-semibold text-white truncate leading-tight" title={fullName}>
                    {fullName}
                  </div>
                  <div className="text-xs text-white/60 truncate mt-0.5 leading-tight" title={`${roleMeta} (@${currentUser.username})`}>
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
          className="shrink-0 px-4 sm:px-6 lg:px-8 pt-4 lg:pt-5 pb-3.5 flex items-center justify-between gap-2 sm:gap-4"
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
              <div className="flex items-center gap-2 min-w-0">
                <button
                  type="button"
                  onClick={() => setTab(prevTab && prevTab !== 'c360' ? prevTab : 'list')}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border bg-white text-xs font-bold transition hover:bg-[#f5f8fd] cursor-pointer shrink-0"
                  style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                >
                  <ArrowLeft className="w-3.5 h-3.5 shrink-0" />
                  <span className="max-sm:sr-only">{pageTitles[prevTab] || 'Customers'}</span>
                </button>
                <span className="hidden sm:inline text-xs shrink-0" style={{ color: T.textLight }}>/</span>
                <h1 className="text-[16px] sm:text-[18px] font-extrabold tracking-tight max-sm:break-words sm:truncate" style={{ color: T.textHeading }}>
                  <span className="sm:hidden">C360</span>
                  <span className="hidden sm:inline">{customerDetail?.profile?.full_name || `CIF ${selectedCif}`}</span>
                </h1>
              </div>
            ) : (
              <div className="flex items-center gap-2 min-w-0">
                <h1
                  className="text-[17px] sm:text-[21px] lg:text-[22px] font-extrabold tracking-tight leading-tight sm:truncate"
                  style={{ color: T.textHeading }}
                >
                  {pageTitles[tab]}
                </h1>
              </div>
            )}
          </div>

          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            {/* Compact Command Palette Trigger (replaces redundant second search bar) */}
            <button
              type="button"
              onClick={() => setCmdPaletteOpen(true)}
              aria-label="Tìm nhanh khách hàng hoặc chuyển trang (Command K)"
              className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs border bg-white hover:bg-[#f5f8fd] transition cursor-pointer"
              style={{ borderColor: T.cardBorder, color: T.textMuted }}
            >
              <Search className="w-3.5 h-3.5 shrink-0" />
              <span className="hidden md:inline">Tìm nhanh…</span>
              <kbd
                className="hidden md:inline-block px-1.5 py-0.5 rounded text-[10.5px] font-mono border"
                style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
              >
                ⌘K
              </kbd>
            </button>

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

            {import.meta.env.VITE_C360_DEMO&&<span className="text-xs font-semibold">Demo</span>}
            {['dashboard', 'list', 'c360', 'portfolio', 'leads', 'ai'].includes(tab) && currentUser?.role_name === 'HO_ADMIN' && (
              <button
                type="button"
                onClick={() => setShowShareModal(true)}
                className="hidden xl:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border cursor-pointer"
                style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
                title={status?.ai_model || status?.ai_mode || 'Kết nối AIDP (.share)'}
              >
                {status?.mode === 'LIVE_AIDP_DELTA_SHARING' && <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: T.success }} />}
                {status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? 'AIDP Live' : 'Nối AIDP'}
              </button>
            )}

            {!['agent', 'smart-note', 'tools'].includes(tab) && (
              <button
                type="button"
                onClick={refreshActiveTab}
                className="p-2 rounded-lg bg-white border hover:bg-[#f5f8fd] transition cursor-pointer"
                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                title="Làm mới dữ liệu"
                aria-label="Làm mới dữ liệu"
              >
                <RefreshCw className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </header>

        {/* Toast Notification */}
        {toast && (
          <div
            role={toast.type === 'error' ? 'alert' : 'status'}
            aria-live="polite"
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
        <main
          className={
            ['kbm', 'kbm-work', 'kbm-admin', 'ingestion', 'knowledge-admin'].includes(tab)
              ? 'flex-1 min-h-0 overflow-hidden p-0'
              : 'flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 pb-8 lg:pb-10'
          }
        >
          {tab === 'dashboard' && allowedTabs.has('dashboard') && (
            <ExecutiveDashboardView
              dashboard={dashboard}
              error={dashboardError}
              onRetry={() => loadDashboard(username, period, dashboardBranch, dashboardRegion)}
              username={username}
              period={period}
              onChangePeriod={setPeriod}
              branchId={dashboardBranch}
              onChangeBranch={setDashboardBranch}
              region={dashboardRegion}
              onChangeRegion={setDashboardRegion}
              canFilterBranch={currentUser?.branch_id === 'ALL'}
              canOpenLeads={allowedTabs.has('leads')}
              canOpenPortfolio={allowedTabs.has('portfolio')}
              onOpenSuppressedList={() => {
                setSuppressedOnly(true)
                setListPage(1)
                setTab('list')
              }}
              onOpenCustomer={previewCustomer}
              onNavigate={navigateTo}
              onFilterRm={handleFilterRmFromDashboard}
            />
          )}

          {tab === 'list' && allowedTabs.has('list') && (
            <CustomerListView
              username={username}
              customerListData={customerListData}
              error={customersError}
              onRetry={() => loadCustomers(username, listPage, listPageSize)}
              page={listPage}
              setPage={setListPage}
              pageSize={listPageSize}
              setPageSize={setListPageSize}
              canCreateLead={caps.has('create_lead')}
              canCreateSmartNote={caps.has('create_smart_note')}
              canCloseIncident={caps.has('close_incident')}
              canAssignRm={caps.has('manage_branch_users')}
              canFilterBranch={currentUser?.branch_id === 'ALL'}
              canExport={true}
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
              onReload={() => loadCustomers(username, listPage, listPageSize)}
              showToast={showToast}
            />
          )}

          {tab === 'c360' && allowedTabs.has('c360') && (
            <Customer360View
              username={username}
              status={status}
              selectedCif={selectedCif}
              customerDetail={customerDetail}
              detailError={detailError}
              onRetryDetail={() => loadCustomer(selectedCif, username)}
              visibleCustomers={allVisibleCustomers}
              canCreateLead={caps.has('create_lead')}
              canCreateSmartNote={caps.has('create_smart_note')}
              canCloseIncident={caps.has('close_incident')}
              onSelectCif={(cif) => setSelectedCif(String(cif))}
              onOpenLeadModal={openLeadModal}
              onOpenPdfPage={openSourceDoc}
              onAskAiForCustomer={askAiForCustomer}
              onOpenSmartNoteFor={openSmartNoteFor}
              onRefreshCustomer={() => {
                loadCustomer(selectedCif, username)
              }}
              showToast={showToast}
            />
          )}

          {tab === 'agent' && allowedTabs.has('agent') && (
            <AiAgentWorkspace
              username={username}
              currentUser={currentUser}
              launchPayload={agentLaunchPayload}
              onClearLaunch={() => setAgentLaunchPayload(null)}
              onOpenCitation={openSourceDoc}
              onOpenCustomer360={openCustomerIn360}
              onLeadCreated={() => {
                if (allowedTabs.has('leads')) loadLeads(username)
              }}
              onGoToLeads={() => {
                if (allowedTabs.has('leads')) loadLeads(username)
                setTab('leads')
              }}
              showToast={showToast}
            />
          )}

          {tab === 'agents' && allowedTabs.has('agents') && (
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
              onOpenGateway={
                allowedTabs.has('gateway')
                  ? () => {
                      setGwSection('budget')
                      setTab('gateway')
                    }
                  : undefined
              }
              showToast={showToast}
            />
          )}

          {tab === 'portfolio' && allowedTabs.has('portfolio') && (
            <RmPortfolioView
              username={username}
              status={status}
              customers={allVisibleCustomers}
              onOpenCustomer={previewCustomer}
              onAskAiForCustomer={askAiForCustomer}
              onOpenSmartNoteFor={openSmartNoteFor}
              onOpenLeadModal={openLeadModal}
              onOpenPdfPage={openSourceDoc}
              onDataChanged={() => {
                if (allowedTabs.has('leads')) loadLeads(username)
              }}
              showToast={showToast}
            />
          )}

          {tab === 'smart-note' && allowedTabs.has('smart-note') && (
            <SmartNoteWorkspace
              key={smartNoteTarget ? `sn-${smartNoteTarget.cif}` : `sn-standalone-${username}`}
              username={username}
              customers={allVisibleCustomers}
              lockedCustomer={smartNoteTarget}
              onSaved={() => {
                if (tab === 'c360' && selectedCif) loadCustomer(selectedCif, username)
              }}
              showToast={showToast}
            />
          )}

          {tab === 'tools' && allowedTabs.has(tab) && <ToolRegistryPage showToast={showToast} />}
          {tab === 'gateway' && allowedTabs.has(tab) && (
            <AiGatewayPage
              initialSection={gwSection}
              onSectionHandled={() => setGwSection(null)}
              showToast={showToast}
            />
          )}
          {['kbm', 'kbm-work', 'kbm-admin', 'ingestion', 'knowledge-admin'].includes(tab) &&
            allowedTabs.has(tab) && (
              <KnowledgeBasePage
                section={
                  tab === 'kbm-work'
                    ? 'work'
                    : tab === 'kbm-admin' || tab === 'knowledge-admin' || tab === 'ingestion'
                      ? 'admin'
                      : 'vault'
                }
                initialView={
                  kbmSubView ||
                  (tab === 'ingestion' ? 'processing' : review ? 'reviews' : '')
                }
                onInitialViewConsumed={() => {
                  if (kbmSubView) setKbmSubView('')
                  if (review) setReview(false)
                }}
                onSwitchSection={(nextSec, subView) => {
                  const next = nextSec === 'work' ? 'kbm-work' : nextSec === 'admin' ? 'kbm-admin' : 'kbm'
                  if (!allowedTabs.has(next)) {
                    showToast(`Màn hình ${pageTitles[next]} chưa được mở cho vai trò của bạn.`, 'error')
                    return
                  }
                  if (subView) setKbmSubView(subView)
                  setTab(next)
                }}
                onOpenSourceDoc={openSourceDoc}
                showToast={showToast}
              />
            )}

          {tab === 'ai' && allowedTabs.has('ai') && (
            <AiPerformanceView
              username={username}
              canFilterBranch={currentUser?.branch_id === 'ALL'}
              onOpenCustomer={previewCustomer}
              onDataChanged={() => {
                if (allowedTabs.has('leads')) loadLeads(username)
              }}
              showToast={showToast}
            />
          )}

          {(tab === 'leads' || tab === 'governance') && allowedTabs.has('leads') && (
            <GovernanceView
              leads={leads}
              loadError={leadsError}
              username={username}
              canFilterBranch={currentUser?.branch_id === 'ALL'}
              onReload={() => loadLeads(username)}
              onOpenCustomer={previewCustomer}
              showToast={showToast}
            />
          )}

          {tab === 'admin' && canAccessAdmin && (
            <AdminPage
              currentUser={currentUser}
              dashboard={dashboard}
              onReloadWorkspace={() => loadDashboard(username, period, dashboardBranch)}
              onOpenCustomer={previewCustomer}
              showToast={showToast}
            />
          )}
        </main>
      </div>

      {/* ================= SHARED MODALS & IN-PLACE WORKSPACE DRAWERS ================= */}
      <CommandPaletteModal
        open={cmdPaletteOpen}
        onClose={() => setCmdPaletteOpen(false)}
        customers={allVisibleCustomers}
        navItems={flatNavItems}
        onSelectCustomer={previewCustomer}
        onOpenFull360={openCustomerIn360}
        onNavigate={navigateTo}
      />

      <SmartNoteDrawer
        customer={smartNoteDrawerCust}
        username={username}
        customers={allVisibleCustomers}
        onClose={() => setSmartNoteDrawerCust(null)}
        onAskAi={askAiForCustomer}
        onSaved={() => {
          if (tab === 'list') loadCustomers(username, listPage, listPageSize)
          if (tab === 'c360' && selectedCif) loadCustomer(selectedCif, username)
        }}
        showToast={showToast}
      />

      <AiCopilotDrawer
        target={copilotTarget}
        username={username}
        onClose={() => setCopilotTarget(null)}
        onExpandFull={expandAiForCustomer}
        onOpenCitation={openSourceDoc}
        onOpenFull360={openCustomerIn360}
        showToast={showToast}
      />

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
        canCreateSmartNote={caps.has('create_smart_note')}
        onClose={() => setQuickDrawerCif(null)}
        onOpenFull360={(cif) => openCustomerIn360(cif)}
        onOpenSmartNote={(cust) => openSmartNoteFor(cust)}
        onAskAboutCustomer={(cust) => askAiForCustomer(cust)}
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
