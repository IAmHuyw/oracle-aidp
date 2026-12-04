import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  ArrowUpRight,
  BarChart3,
  Briefcase,
  CheckCircle2,
  FileEdit,
  Gauge,
  RefreshCw,
  Shield,
  Sparkles,
  Target,
  UserCheck,
  Users,
  X,
} from 'lucide-react'
import { api } from './api'
import { ROLE_LABELS, T } from './theme'
import ExecutiveDashboardView from './components/ExecutiveDashboardView'
import CustomerListView from './components/CustomerListView'
import Customer360View from './components/Customer360View'
import RmPortfolioView from './components/RmPortfolioView'
import SmartNoteWorkspace from './components/SmartNoteWorkspace'
import AiPerformanceView from './components/AiPerformanceView'
import GovernanceView from './components/GovernanceView'

export default function App() {
  // 6 Template Screens + Governance: dashboard | list | c360 | portfolio | smart-note | ai | governance
  const [tab, setTab] = useState('dashboard')
  const [users, setUsers] = useState([])
  const [username, setUsername] = useState('admin_vietabank')
  const [status, setStatus] = useState(null)

  const [period, setPeriod] = useState('06/2026')
  const [dashboard, setDashboard] = useState(null)
  const [customerListData, setCustomerListData] = useState(null)

  const [selectedCif, setSelectedCif] = useState('200001')
  const [customerDetail, setCustomerDetail] = useState(null)
  const [detailError, setDetailError] = useState(null)

  const [smartNoteTarget, setSmartNoteTarget] = useState(null)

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

  // Modals
  const [showShareModal, setShowShareModal] = useState(false)
  const [shareText, setShareText] = useState('')
  const [shareName, setShareName] = useState('user01_vietabank_nbo_share')
  const [shareMsg, setShareMsg] = useState(null)

  const [leadModal, setLeadModal] = useState(null)
  const [leadSaving, setLeadSaving] = useState(false)
  const [pdfModalPage, setPdfModalPage] = useState(null)
  const [toast, setToast] = useState(null)

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3500)
  }

  const loadMeta = async () => {
    try {
      const [st, us, pol] = await Promise.all([api.getStatus(), api.getUsers(), api.getPolicies()])
      setStatus(st)
      setUsers(us.users || [])
      setPolicies(pol.articles || [])
    } catch (err) {
      showToast(err.message, 'error')
    }
  }

  const loadCustomers = async (u = username) => {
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
    } catch (err) {
      showToast(err.message, 'error')
    }
  }

  const loadCustomer = async (cif, u = username) => {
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

  useEffect(() => {
    loadMeta()
  }, [])

  useEffect(() => {
    loadWorkspaceData(username, period)
    loadCustomer(selectedCif, username)
  }, [username, period])

  useEffect(() => {
    const t = setTimeout(() => {
      loadCustomers(username)
    }, 180)
    return () => clearTimeout(t)
  }, [search, segmentFilter, branchFilter, rmFilter, careFilter, suppressedOnly])

  const currentUser = users.find((u) => u.username === username) || {
    username,
    role_name: 'HO_ADMIN',
    branch_id: 'ALL',
    can_view_pii: 1,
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
    loadCustomer(cif, username)
  }

  const openSmartNoteFor = (cust) => {
    setSmartNoteTarget(cust)
    setTab('smart-note')
  }

  const handleFilterRmFromDashboard = (rmName) => {
    setRmFilter(rmName)
    setTab('list')
  }

  const navItems = [
    { key: 'dashboard', label: 'Executive Dashboard', icon: Gauge },
    { key: 'list', label: 'Customer List', icon: Users },
    { key: 'c360', label: 'Customer 360', icon: UserCheck },
    { key: 'portfolio', label: 'RM Portfolio', icon: Target },
    { key: 'smart-note', label: 'Smart Note', icon: FileEdit, badge: 'AI' },
    { key: 'ai', label: 'AI Performance', icon: BarChart3 },
    { key: 'governance', label: 'Leads & Governance', icon: Briefcase },
  ]

  const pageTitles = {
    dashboard: 'Executive Dashboard',
    list: 'Customer List',
    c360: 'Customer 360',
    portfolio: 'RM Portfolio',
    'smart-note': 'Smart Note',
    ai: 'AI Performance Dashboard',
    governance: 'Leads & Governance',
  }

  const allVisibleCustomers = customerListData?.customers || []

  return (
    <div className="h-screen w-screen overflow-hidden flex" style={{ backgroundColor: T.pageBg }}>
      {/* ================= LEFT OBSIDIAN SIDEBAR (248px) ================= */}
      <aside
        className="w-[248px] shrink-0 h-full flex flex-col select-none"
        style={{ backgroundColor: T.sidebarBg }}
      >
        {/* Brand Logo */}
        <div className="px-5 pt-5 pb-5 flex items-center">
          <img
            src="/vietabank-logo-dark.png"
            alt="VietABank"
            className="h-10 w-auto object-contain block"
          />
        </div>

        {/* Navigation (6 Template Screens + Governance) */}
        <nav className="flex-1 px-3 flex flex-col gap-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon
            const active = tab === item.key
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => {
                  if (item.key === 'smart-note') setSmartNoteTarget(null)
                  setTab(item.key)
                }}
                className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-[13.5px] transition text-left cursor-pointer"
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
                {item.badge && (
                  <span
                    className="ml-auto text-[9.5px] font-extrabold px-1.5 py-0.5 rounded-full"
                    style={{ backgroundColor: 'rgba(242,160,36,0.22)', color: T.primary }}
                  >
                    {item.badge}
                  </span>
                )}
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
          <div className="mt-4 pt-3.5 px-2" style={{ borderTop: `1px solid ${T.sidebarBorder}` }}>
            <div className="text-[10px] font-bold uppercase tracking-wider text-white/40 mb-2 px-1.5">
              Demo nhanh
            </div>
            <div className="space-y-1">
              {[
                { cif: '200001', label: 'Nguyễn Minh Quân', dot: T.error },
                { cif: '200002', label: 'Trần Ngọc Lan Anh', dot: T.primary },
                { cif: '200003', label: 'Phạm Đức Hải', dot: T.success },
              ].map((p) => (
                <button
                  key={p.cif}
                  type="button"
                  onClick={() => openCustomerIn360(p.cif)}
                  className="w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-left hover:bg-white/5 transition cursor-pointer"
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
                {ROLE_LABELS[currentUser.role_name] || currentUser.role_name} ·{' '}
                {currentUser.branch_id === 'ALL' ? 'Toàn hàng' : currentUser.branch_id}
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
                  {u.username} ({u.branch_id === 'ALL' ? 'Toàn hàng' : u.branch_id}
                  {u.can_view_pii ? '' : ' · Che PII'})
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
                className="inline-flex items-center gap-1.5 text-[13px] font-semibold transition hover:opacity-80 cursor-pointer"
                style={{ color: T.textSecondary }}
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                Quay lại Customer List
              </button>
            ) : (
              <div className="flex items-center gap-2.5">
                <h1
                  className="text-[22px] font-extrabold tracking-tight truncate"
                  style={{ color: T.textHeading }}
                >
                  {pageTitles[tab]}
                </h1>
                {tab === 'smart-note' && (
                  <span
                    className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold"
                    style={{ backgroundColor: T.warningBg, color: T.primaryDark }}
                  >
                    <Sparkles className="w-3 h-3" />
                    AI-powered
                  </span>
                )}
              </div>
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
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11.5px] font-semibold border transition hover:shadow-xs cursor-pointer"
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
                loadWorkspaceData(username, period)
                if (tab === 'c360') loadCustomer(selectedCif, username)
                showToast('Đã đồng bộ dữ liệu mới nhất')
              }}
              className="p-2 rounded-lg bg-white border hover:bg-[#faf7f1] transition cursor-pointer"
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
              onSelectCif={(cif) => loadCustomer(cif, username)}
              onOpenLeadModal={setLeadModal}
              onOpenPdfPage={setPdfModalPage}
              onRefreshCustomer={() => {
                loadCustomer(selectedCif, username)
                loadWorkspaceData(username, period)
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
              onOpenPdfPage={setPdfModalPage}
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
              onOpenPdfPage={setPdfModalPage}
            />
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
                className="p-1 rounded-lg hover:bg-[#faf7f1] cursor-pointer"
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
                className="px-3.5 py-2 text-xs font-semibold rounded-xl border cursor-pointer"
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

      {/* ================= MODAL: PDF VIEWER ================= */}
      {pdfModalPage !== null && (
        <div
          className="fixed inset-0 z-50 bg-black/55 flex items-center justify-center p-4"
          onClick={() => setPdfModalPage(null)}
        >
          <div
            className="bg-white rounded-2xl w-full max-w-5xl h-[88vh] shadow-2xl border flex flex-col overflow-hidden fade-up"
            style={{ borderColor: T.cardBorder }}
            onClick={(e) => e.stopPropagation()}
          >
            <div
              className="px-5 py-3.5 flex items-center justify-between gap-3 shrink-0"
              style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className="w-1 h-4.5 rounded-xs shrink-0" style={{ backgroundColor: T.primary }} />
                <h3 className="font-extrabold text-[14.5px] truncate" style={{ color: T.textHeading }}>
                  Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf · Trang {pdfModalPage}
                </h3>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <a
                  href={`/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf#page=${pdfModalPage}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold border bg-white hover:bg-[#faf7f1]"
                  style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                >
                  Mở tab mới <ArrowUpRight className="w-3.5 h-3.5" />
                </a>
                <a
                  href="/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"
                  download="Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"
                  className="px-3 py-1.5 rounded-lg text-xs font-bold text-white"
                  style={{ backgroundColor: T.primary }}
                >
                  Tải PDF
                </a>
                <button
                  type="button"
                  onClick={() => setPdfModalPage(null)}
                  className="p-1.5 rounded-lg hover:bg-[#efece6] cursor-pointer"
                  style={{ color: T.textMuted }}
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>
            <iframe
              key={pdfModalPage}
              src={`/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf#page=${pdfModalPage}`}
              title="Tài liệu Quy định VietABank PDF"
              className="w-full flex-1 border-0 bg-[#525659]"
            />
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
                  Tạo Lead
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setLeadModal(null)}
                className="p-1 rounded-lg hover:bg-[#faf7f1] cursor-pointer"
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
                <div className="lbl mb-1">Ghi chú</div>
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
                className="px-3.5 py-2 text-xs font-semibold rounded-xl border cursor-pointer"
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
