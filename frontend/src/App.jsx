import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  BarChart3,
  BookOpen,
  CheckCircle2,
  CreditCard,
  Database,
  FileCheck2,
  FileText,
  Lock,
  MessageSquare,
  PlusCircle,
  RefreshCw,
  Search,
  Send,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  Users,
  Wallet,
  X,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from './api'

const fmtVnd = (n) => {
  const num = Number(n || 0)
  if (Math.abs(num) >= 1e9) return `${(num / 1e9).toFixed(2)} tỷ`
  if (Math.abs(num) >= 1e6) return `${(num / 1e6).toFixed(1)} tr`
  return `${num.toLocaleString('vi-VN')} đ`
}

const NBA_LABELS = {
  SERVICE_RECOVERY: 'Xử lý sự cố (Dừng bán)',
  POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO: 'Hỏi thăm sau 48h & Mở lại NBO',
  PROACTIVE_RETENTION_CALL: 'Gọi giữ chân đáo hạn',
  STANDARD_SALES_OUTREACH: 'Tư vấn bán chéo',
}

const CHART_COLORS = ['#0B4F8C', '#1D74B8', '#C9931A', '#059669', '#DC2626', '#64748B']

function MarkdownText({ text }) {
  if (!text) return null
  return (
    <div className="space-y-1.5 text-xs leading-relaxed text-slate-800">
      {text.split('\n').map((line, i) => {
        const html = line
          .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
          .replace(/\*(.+?)\*/g, '<em class="text-slate-600">$1</em>')
          .replace(/`([^`]+)`/g, '<code class="px-1 py-0.5 rounded bg-slate-200/80 text-[11px] font-mono text-slate-900">$1</code>')
        return <p key={i} dangerouslySetInnerHTML={{ __html: html }} />
      })}
    </div>
  )
}

export default function App() {
  const [tab, setTab] = useState('dashboard')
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
    setSelectedCif(cif)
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
        cif: leadModal.cif,
        username,
        product_code: leadModal.product_code,
        product_name: leadModal.product_name,
        notes: leadModal.notes,
      })
      setLeadModal(null)
      showToast(`Đã tạo Lead ${res.lead.lead_id}`)
      await loadWorkspaceData(username)
      await loadCustomer(selectedCif, username)
    } catch (err) {
      showToast(err.message, 'error')
    } finally {
      setLeadSaving(false)
    }
  }

  const handleDeleteLead = async (leadId) => {
    await api.deleteLead(leadId)
    showToast(`Đã xóa ${leadId}`)
    await loadWorkspaceData(username)
    await loadCustomer(selectedCif, username)
  }

  const handleConnectAidp = async () => {
    setShareMsg(null)
    try {
      const st = await api.connectAidp(shareText, shareName)
      setStatus({ ...status, ...st })
      setShareMsg({ ok: st.mode === 'LIVE_AIDP_DELTA_SHARING', text: st.message })
      await loadWorkspaceData(username)
      await loadCustomer(selectedCif, username)
    } catch (err) {
      setShareMsg({ ok: false, text: err.message })
    }
  }

  const jumpToPersona = (cif) => {
    setTab('c360')
    loadCustomer(cif, username)
  }

  return (
    <div className="min-h-screen flex flex-col">
      {/* Compact Header */}
      <header className="bg-[#0B4F8C] text-white shadow-sm sticky top-0 z-30">
        <div className="max-w-[1440px] mx-auto px-4 h-13 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-md bg-[#D4A017] text-[#0B4F8C] font-extrabold flex items-center justify-center text-xs">
              VAB
            </div>
            <span className="font-bold text-sm tracking-tight">VietABank C360</span>
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-white/15 text-blue-100 font-medium">AIDP</span>
          </div>

          <nav className="flex items-center gap-1 bg-white/10 p-1 rounded-lg">
            {[
              { id: 'dashboard', label: 'Dashboard', icon: BarChart3 },
              { id: 'c360', label: 'Customer 360', icon: Sparkles },
              { id: 'governance', label: 'Leads & PDF', icon: FileCheck2 },
            ].map((item) => {
              const Icon = item.icon
              const active = tab === item.id
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-medium transition ${
                    active ? 'bg-white text-[#0B4F8C] shadow-xs' : 'text-blue-100 hover:bg-white/10'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {item.label}
                </button>
              )
            })}
          </nav>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowShareModal(true)}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border transition ${
                status?.mode === 'LIVE_AIDP_DELTA_SHARING'
                  ? 'bg-emerald-500/20 border-emerald-300/50 text-emerald-100'
                  : 'bg-amber-500/20 border-amber-300/50 text-amber-100 hover:bg-amber-500/30'
              }`}
            >
              <span className={`w-1.5 h-1.5 rounded-full ${status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? 'bg-emerald-400' : 'bg-amber-400'}`} />
              {status?.mode === 'LIVE_AIDP_DELTA_SHARING' ? 'AIDP Live' : 'Nối AIDP'}
            </button>

            <div className="flex items-center gap-1.5 bg-white/10 border border-white/20 rounded-lg px-2 py-1">
              <Shield className="w-3.5 h-3.5 text-[#F6C84C]" />
              <select
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="bg-transparent text-xs font-medium text-white focus:outline-none cursor-pointer"
              >
                {users.map((u) => (
                  <option key={u.username} value={u.username} className="text-slate-900">
                    {u.username} ({u.branch_id}{u.can_view_pii ? '' : ' · Che PII'})
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>
      </header>

      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 px-4 py-2.5 rounded-lg shadow-lg text-xs font-medium flex items-center gap-2 ${
            toast.type === 'error' ? 'bg-red-600 text-white' : 'bg-emerald-600 text-white'
          }`}
        >
          {toast.type === 'error' ? <AlertTriangle className="w-4 h-4" /> : <CheckCircle2 className="w-4 h-4" />}
          {toast.msg}
        </div>
      )}

      <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 py-4">
        {/* ================= TAB 1: DASHBOARD ================= */}
        {tab === 'dashboard' && dashboard && (
          <div className="space-y-4">
            {/* 4 Clean KPI Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              <div className="bg-white rounded-xl border border-slate-200 p-4">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Khách hàng ({currentUser.branch_id})</span>
                  <Users className="w-4 h-4 text-[#0B4F8C]" />
                </div>
                <div className="mt-1.5 text-2xl font-bold text-slate-900 tabular-nums">
                  {dashboard.kpis.total_customers}
                </div>
                <div className="text-xs text-[#0B4F8C] font-medium mt-0.5 tabular-nums">
                  {dashboard.kpis.total_assets_billion_vnd.toLocaleString('vi-VN')} tỷ VND
                </div>
              </div>

              <div className="bg-white rounded-xl border border-red-200 p-4">
                <div className="flex items-center justify-between text-xs text-red-600 font-medium">
                  <span>Chặn bán (Suppressed)</span>
                  <ShieldAlert className="w-4 h-4 text-red-600" />
                </div>
                <div className="mt-1.5 text-2xl font-bold text-red-700 tabular-nums">
                  {dashboard.kpis.suppressed_customers}
                </div>
                <div className="text-xs text-slate-400 mt-0.5">Sự cố đang mở</div>
              </div>

              <div className="bg-white rounded-xl border border-amber-200 p-4">
                <div className="flex items-center justify-between text-xs text-amber-700 font-medium">
                  <span>Đáo hạn ≤ 15 ngày</span>
                  <Wallet className="w-4 h-4 text-amber-600" />
                </div>
                <div className="mt-1.5 text-2xl font-bold text-amber-700 tabular-nums">
                  {dashboard.kpis.maturing_15d_customers}
                </div>
                <div className="text-xs text-slate-400 mt-0.5">
                  Visa Platinum: {dashboard.kpis.visa_platinum_eligible} KH
                </div>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-4">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Lệch Core – CRM</span>
                  <Database className="w-4 h-4 text-[#0B4F8C]" />
                </div>
                <div className="mt-1.5 text-2xl font-bold text-slate-900 tabular-nums">
                  {dashboard.kpis.reconciliation_issues}
                </div>
                <div className="text-xs text-slate-400 mt-0.5">Cảnh báo Silver</div>
              </div>
            </div>

            {/* 3 Compact Demo Cards */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <button
                onClick={() => jumpToPersona('200001')}
                className="text-left p-3.5 rounded-xl border border-red-200 bg-white hover:bg-red-50/40 transition flex items-center justify-between gap-3"
              >
                <div>
                  <div className="text-[11px] font-mono text-red-600 font-semibold">CIF 200001 · HN01</div>
                  <div className="font-bold text-sm text-slate-900">Nguyễn Minh Quân</div>
                  <div className="text-xs text-slate-500 mt-0.5">Nuốt thẻ ATM → Dừng bán</div>
                </div>
                <span className="text-[10px] font-bold px-2 py-1 rounded bg-red-100 text-red-700 shrink-0">SUPPRESSED</span>
              </button>

              <button
                onClick={() => jumpToPersona('200002')}
                className="text-left p-3.5 rounded-xl border border-emerald-200 bg-white hover:bg-emerald-50/40 transition flex items-center justify-between gap-3"
              >
                <div>
                  <div className="text-[11px] font-mono text-emerald-700 font-semibold">CIF 200002 · HCM01</div>
                  <div className="font-bold text-sm text-slate-900">Trần Ngọc Lan Anh</div>
                  <div className="text-xs text-slate-500 mt-0.5">Priority 6,85 tỷ · Đáo hạn 10d</div>
                </div>
                <span className="text-[10px] font-bold px-2 py-1 rounded bg-emerald-100 text-emerald-700 shrink-0">VISA PLATINUM</span>
              </button>

              <button
                onClick={() => jumpToPersona('200003')}
                className="text-left p-3.5 rounded-xl border border-blue-200 bg-white hover:bg-blue-50/40 transition flex items-center justify-between gap-3"
              >
                <div>
                  <div className="text-[11px] font-mono text-[#0B4F8C] font-semibold">CIF 200003 · HN01</div>
                  <div className="font-bold text-sm text-slate-900">Phạm Đức Hải</div>
                  <div className="text-xs text-slate-500 mt-0.5">Xử lý thẻ xong &gt;48h → Mở lại</div>
                </div>
                <span className="text-[10px] font-bold px-2 py-1 rounded bg-blue-100 text-[#0B4F8C] shrink-0">RESUME NBO</span>
              </button>
            </div>

            {/* Charts */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="bg-white rounded-xl border border-slate-200 p-4">
                <h3 className="text-xs font-bold uppercase tracking-wide text-slate-500 mb-3">Theo Chi nhánh</h3>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={dashboard.branch_summary}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="branch_id" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar dataKey="total_customers" name="Tổng KH" fill="#0B4F8C" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="visa_platinum_eligible" name="Visa Platinum" fill="#C9931A" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="suppressed_customers" name="Chặn bán" fill="#DC2626" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-4">
                <h3 className="text-xs font-bold uppercase tracking-wide text-slate-500 mb-3">Phân bố NBO</h3>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={dashboard.nbo_dist} layout="vertical" margin={{ left: 8, right: 16 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis type="number" tick={{ fontSize: 12 }} />
                      <YAxis type="category" dataKey="name" width={175} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="value" name="Số KH" radius={[0, 4, 4, 0]}>
                        {dashboard.nbo_dist.map((_, idx) => (
                          <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ================= TAB 2: CUSTOMER 360 & AI CHAT ================= */}
        {tab === 'c360' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
            {/* Left: Customer List (3 cols) */}
            <div className="lg:col-span-3 bg-white rounded-xl border border-slate-200 overflow-hidden flex flex-col max-h-[calc(100vh-92px)]">
              <div className="p-2.5 border-b border-slate-200 space-y-2">
                <div className="flex gap-1">
                  {['200001', '200002', '200003'].map((id) => (
                    <button
                      key={id}
                      onClick={() => loadCustomer(id, username)}
                      className={`flex-1 py-1 rounded text-[11px] font-mono font-semibold border transition ${
                        String(selectedCif) === id
                          ? 'bg-[#0B4F8C] text-white border-[#0B4F8C]'
                          : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
                      }`}
                    >
                      {id}
                    </button>
                  ))}
                </div>
                <div className="relative">
                  <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Tìm CIF, tên..."
                    className="w-full pl-8 pr-2.5 py-1 text-xs border border-slate-300 rounded-lg focus:outline-none focus:border-[#0B4F8C]"
                  />
                </div>
                <div className="flex items-center justify-between gap-1.5">
                  <select
                    value={segmentFilter}
                    onChange={(e) => setSegmentFilter(e.target.value)}
                    className="flex-1 text-xs border border-slate-300 rounded-md px-2 py-1 bg-white"
                  >
                    <option value="ALL">Tất cả ({customers.length})</option>
                    <option value="Priority">Priority</option>
                    <option value="Affluent">Affluent</option>
                    <option value="Mass">Mass</option>
                    <option value="SME">SME</option>
                  </select>
                  <label className="flex items-center gap-1 text-[11px] text-red-700 font-medium cursor-pointer">
                    <input
                      type="checkbox"
                      checked={suppressedOnly}
                      onChange={(e) => setSuppressedOnly(e.target.checked)}
                    />
                    Chặn bán
                  </label>
                </div>
              </div>

              <div className="overflow-y-auto divide-y divide-slate-100">
                {customers.map((c) => {
                  const active = String(c.cif) === String(selectedCif)
                  return (
                    <button
                      key={c.cif}
                      onClick={() => loadCustomer(c.cif, username)}
                      className={`w-full text-left px-3 py-2 hover:bg-slate-50 transition ${
                        active ? 'bg-blue-50/80 border-l-3 border-[#0B4F8C]' : ''
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="text-xs font-semibold text-slate-900 truncate">{c.full_name}</span>
                        {c.sales_suppressed === 1 ? (
                          <span className="w-2 h-2 rounded-full bg-red-500 shrink-0" title="Sales Suppressed" />
                        ) : (
                          <span className="text-[10px] text-slate-500 shrink-0">{c.segment}</span>
                        )}
                      </div>
                      <div className="flex items-center justify-between text-[11px] text-slate-400 mt-0.5">
                        <span className="font-mono">{c.cif} · {c.branch_id}</span>
                        <span className="tabular-nums text-slate-600 font-medium">{fmtVnd(c.total_assets)}</span>
                      </div>
                    </button>
                  )
                })}
              </div>
            </div>

            {/* Center: Customer 360 Detail (5 cols) */}
            <div className="lg:col-span-5 space-y-3">
              {detailError && (
                <div className="bg-red-50 border border-red-300 rounded-xl p-4 text-red-900 space-y-1.5">
                  <div className="flex items-center gap-2 font-bold text-sm">
                    <ShieldAlert className="w-4 h-4 text-red-600" />
                    403 · Bị chặn bởi RLS (Phân quyền chi nhánh)
                  </div>
                  <p className="text-xs">{detailError}</p>
                </div>
              )}

              {customerDetail && (() => {
                const p = customerDetail.profile
                return (
                  <>
                    {/* Profile + NBO/NBA */}
                    <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2 flex-wrap">
                            <h2 className="text-base font-bold text-slate-900">{p.full_name}</h2>
                            <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">{p.cif}</span>
                            <span className="text-[11px] font-semibold px-1.5 py-0.5 rounded bg-blue-50 text-[#0B4F8C]">{p.segment}</span>
                            <span className="text-[11px] font-semibold px-1.5 py-0.5 rounded bg-amber-100 text-amber-800">{p.credit_rating}</span>
                          </div>
                          <div className="text-xs text-slate-500 mt-1 flex flex-wrap gap-x-3 gap-y-0.5">
                            <span>{p.branch_id} · {p.rm_name}</span>
                            <span className="font-mono text-slate-700">{p.id_card}</span>
                            <span className="font-mono text-slate-700">{p.phone}</span>
                          </div>
                        </div>
                        <div className="text-right shrink-0">
                          <div className="text-base font-bold text-[#0B4F8C] tabular-nums">{fmtVnd(p.total_assets)}</div>
                          {p.pii_masked && (
                            <span className="inline-flex items-center gap-0.5 text-[10px] text-amber-700 font-medium">
                              <Lock className="w-2.5 h-2.5" /> Đã che PII
                            </span>
                          )}
                        </div>
                      </div>

                      {/* Decision Box */}
                      <div
                        className={`rounded-lg p-3 border ${
                          p.sales_suppressed === 1
                            ? 'bg-red-50 border-red-200'
                            : 'bg-emerald-50/60 border-emerald-200'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 mb-2">
                          <span className={`text-xs font-bold flex items-center gap-1.5 ${p.sales_suppressed === 1 ? 'text-red-700' : 'text-emerald-800'}`}>
                            {p.sales_suppressed === 1 ? (
                              <><ShieldAlert className="w-4 h-4" /> CHẶN BÁN HÀNG (SUPPRESSED)</>
                            ) : (
                              <><ShieldCheck className="w-4 h-4" /> ĐỦ ĐIỀU KIỆN TƯ VẤN</>
                            )}
                          </span>
                          {p.sales_suppressed === 0 && (
                            <button
                              onClick={() =>
                                setLeadModal({
                                  cif: p.cif,
                                  full_name: p.full_name,
                                  product_code: p.next_best_offer_code,
                                  product_name: p.next_best_offer,
                                  notes: p.rm_action_guidance,
                                })
                              }
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[#0B4F8C] text-white text-xs font-semibold hover:bg-[#093e6e]"
                            >
                              <PlusCircle className="w-3.5 h-3.5" />
                              Tạo Lead
                            </button>
                          )}
                        </div>

                        <div className="grid grid-cols-2 gap-2 text-xs">
                          <div className="bg-white rounded p-2 border border-slate-200/70">
                            <div className="text-[10px] text-slate-400 font-semibold">NEXT BEST ACTION</div>
                            <div className="font-bold text-slate-900 mt-0.5">{NBA_LABELS[p.next_best_action] || p.next_best_action}</div>
                          </div>
                          <div className="bg-white rounded p-2 border border-slate-200/70">
                            <div className="text-[10px] text-slate-400 font-semibold">NEXT BEST OFFER</div>
                            <div className="font-bold text-slate-900 mt-0.5">{p.next_best_offer}</div>
                          </div>
                        </div>
                      </div>
                    </div>

                    {/* Deposits & Cards */}
                    <div className="bg-white rounded-xl border border-slate-200 p-3.5 space-y-2">
                      <div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">
                        Tiền gửi ({customerDetail.deposits.length}) &amp; Thẻ ({customerDetail.cards.length})
                      </div>
                      {customerDetail.deposits.map((d) => {
                        const soon = p.days_to_next_maturity !== null && p.days_to_next_maturity <= 15 && d.maturity_date === p.next_maturity_date
                        return (
                          <div key={d.account_id} className="flex items-center justify-between text-xs py-1.5 px-2 rounded bg-slate-50">
                            <div className="truncate pr-2">
                              <span className="font-medium text-slate-800">{d.product_name}</span>
                              <span className="text-[11px] text-slate-400 ml-2">ĐH: {d.maturity_date}</span>
                              {soon && <span className="ml-1.5 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-semibold">Còn {p.days_to_next_maturity}d</span>}
                            </div>
                            <span className="font-bold text-slate-900 tabular-nums shrink-0">{fmtVnd(d.balance)}</span>
                          </div>
                        )
                      })}
                      {customerDetail.cards.map((c) => (
                        <div key={c.card_id} className="flex items-center justify-between text-xs py-1.5 px-2 rounded bg-slate-50">
                          <div className="flex items-center gap-1.5 truncate">
                            <CreditCard className="w-3.5 h-3.5 text-[#0B4F8C] shrink-0" />
                            <span className="font-medium text-slate-800 truncate">{c.card_type}</span>
                            <span className="text-[11px] font-mono text-slate-400">{c.card_number_masked}</span>
                          </div>
                          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full shrink-0 ${c.status === 'LOCKED_ATM_RETAINED' ? 'bg-red-100 text-red-700' : 'bg-emerald-100 text-emerald-700'}`}>
                            {c.status}
                          </span>
                        </div>
                      ))}
                    </div>

                    {/* Interactions */}
                    <div className="bg-white rounded-xl border border-slate-200 p-3.5">
                      <div className="text-[11px] font-bold uppercase tracking-wide text-slate-400 mb-2">
                        Tương tác gần đây ({customerDetail.interactions.length})
                      </div>
                      <div className="space-y-1.5 max-h-48 overflow-y-auto">
                        {customerDetail.interactions.map((it) => {
                          const isOpen = (it.notes || '').includes('STATUS:OPEN')
                          return (
                            <div key={it.interaction_id} className={`p-2 rounded-lg border text-xs ${isOpen ? 'bg-red-50 border-red-200' : 'bg-slate-50 border-slate-100'}`}>
                              <div className="flex items-center justify-between gap-2 font-semibold">
                                <span className={isOpen ? 'text-red-700' : 'text-slate-800'}>{it.purpose}</span>
                                <span className="text-[10px] font-mono text-slate-400 shrink-0">{it.interaction_date}</span>
                              </div>
                              <p className="text-[11px] text-slate-600 mt-0.5 line-clamp-2">{it.notes}</p>
                            </div>
                          )
                        })}
                      </div>
                    </div>
                  </>
                )
              })()}
            </div>

            {/* Right: AI Copilot Chat (4 cols) */}
            <div className="lg:col-span-4 bg-white rounded-xl border border-slate-200 flex flex-col h-[calc(100vh-92px)]">
              <div className="px-3.5 py-2.5 border-b border-slate-200 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <MessageSquare className="w-4 h-4 text-[#0B4F8C]" />
                  <span className="text-xs font-bold text-slate-900">AI Copilot · CIF {selectedCif}</span>
                </div>
                {status?.ai_mode === 'OCI_GENAI_LIVE' && (
                  <span
                    className="inline-flex items-center gap-1 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200"
                    title={status?.ai_model}
                  >
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                    OCI GenAI Live
                  </span>
                )}
              </div>

              <div className="px-3 py-2 border-b border-slate-100 bg-slate-50/70 flex flex-wrap gap-1.5">
                {[
                  { label: 'Gọi bán được không?', q: 'Hôm nay tôi gọi bán sản phẩm cho khách này được không?' },
                  { label: 'Gợi ý NBO & NBA', q: 'Nên tư vấn sản phẩm gì (NBO) và hành động gì (NBA)?' },
                  { label: 'Thủ tục & biểu phí', q: 'Thủ tục & biểu phí mở thẻ Visa Platinum là gì?' },
                  { label: 'Lịch sử gần nhất', q: 'Cho xem lịch sử tương tác gần nhất?' },
                ].map((item) => (
                  <button
                    key={item.label}
                    disabled={!!detailError || chatLoading}
                    onClick={() => handleAskAi(item.q)}
                    className="text-[11px] px-2 py-1 rounded-md bg-white border border-slate-200 hover:border-[#0B4F8C] hover:text-[#0B4F8C] text-slate-700 transition disabled:opacity-40"
                  >
                    {item.label}
                  </button>
                ))}
              </div>

              <div className="flex-1 overflow-y-auto p-3 space-y-2.5">
                {chatHistory.length === 0 && (
                  <div className="text-center py-12 text-xs text-slate-400">
                    Bấm gợi ý phía trên hoặc nhập câu hỏi cho <strong>CIF {selectedCif}</strong>
                  </div>
                )}

                {chatHistory.map((m, idx) => (
                  <div key={idx} className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}>
                    {m.role === 'user' ? (
                      <div className="max-w-[85%] rounded-xl rounded-br-xs bg-[#0B4F8C] text-white px-3 py-1.5 text-xs">
                        {m.content}
                      </div>
                    ) : m.role === 'error' ? (
                      <div className="w-full rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
                        {m.content}
                      </div>
                    ) : (
                      <div className="w-full rounded-xl bg-slate-50 border border-slate-200 p-3 space-y-2">
                        <MarkdownText text={m.answer} />

                        {m.can_create_lead && m.suggested_lead && (
                          <button
                            onClick={() => setLeadModal(m.suggested_lead)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
                          >
                            <PlusCircle className="w-3.5 h-3.5" />
                            Tạo Lead
                          </button>
                        )}

                        {m.citations?.length > 0 && (
                          <div className="pt-2 border-t border-slate-200 space-y-1">
                            {m.citations.map((cit, ci) => (
                              <details key={ci} className="text-[11px] bg-white border border-slate-200/80 rounded px-2 py-1">
                                <summary className="cursor-pointer font-medium text-[#0B4F8C] flex items-center gap-1">
                                  <BookOpen className="w-3 h-3 shrink-0" />
                                  <span className="truncate">{cit.title}</span>
                                  <span className="text-slate-400 ml-auto shrink-0">Tr.{cit.page}</span>
                                </summary>
                                <p className="text-slate-600 mt-1 pt-1 border-t border-slate-100">{cit.excerpt}</p>
                              </details>
                            ))}
                          </div>
                        )}
                        {m.engine && (
                          <div className="text-[10px] text-slate-400 text-right pt-0.5">
                            {m.engine}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                ))}
                {chatLoading && <div className="text-xs text-slate-400 animate-pulse">Đang phân tích...</div>}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  handleAskAi()
                }}
                className="p-2.5 border-t border-slate-200 flex gap-2"
              >
                <input
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  disabled={!!detailError || chatLoading}
                  placeholder={`Hỏi về CIF ${selectedCif}...`}
                  className="flex-1 text-xs border border-slate-300 rounded-lg px-3 py-1.5 focus:outline-none focus:border-[#0B4F8C]"
                />
                <button
                  type="submit"
                  disabled={!!detailError || chatLoading || !question.trim()}
                  className="px-3 py-1.5 rounded-lg bg-[#0B4F8C] text-white hover:bg-[#093e6e] disabled:opacity-40"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </form>
            </div>
          </div>
        )}

        {/* ================= TAB 3: LEADS, RECON & PDF ================= */}
        {tab === 'governance' && (
          <div className="space-y-4">
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <div className="flex items-center justify-between mb-2.5">
                <h2 className="text-sm font-bold text-slate-900">Leads đã xác nhận ({leads.length})</h2>
                <button onClick={() => loadWorkspaceData(username)} className="text-xs text-[#0B4F8C] hover:underline flex items-center gap-1">
                  <RefreshCw className="w-3.5 h-3.5" /> Tải lại
                </button>
              </div>
              {leads.length === 0 ? (
                <div className="text-xs text-slate-400 py-5 text-center bg-slate-50 rounded-lg">
                  Chưa có Lead. Chọn <strong>CIF 200002</strong> ở tab Customer 360 để tạo Lead.
                </div>
              ) : (
                <table className="w-full text-xs text-left">
                  <thead>
                    <tr className="bg-slate-50 border-y border-slate-200 text-slate-500">
                      <th className="py-2 px-3">Mã Lead</th>
                      <th className="py-2 px-3">Khách hàng</th>
                      <th className="py-2 px-3">Sản phẩm</th>
                      <th className="py-2 px-3">Trạng thái</th>
                      <th className="py-2 px-3">Người duyệt</th>
                      <th className="py-2 px-3 text-right" />
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {leads.map((l) => (
                      <tr key={l.lead_id}>
                        <td className="py-2 px-3 font-mono font-semibold text-[#0B4F8C]">{l.lead_id}</td>
                        <td className="py-2 px-3 font-medium">{l.full_name} ({l.cif})</td>
                        <td className="py-2 px-3">{l.product_name}</td>
                        <td className="py-2 px-3"><span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-700 text-[10px] font-semibold">{l.status}</span></td>
                        <td className="py-2 px-3 text-slate-500">{l.created_by}</td>
                        <td className="py-2 px-3 text-right">
                          <button onClick={() => handleDeleteLead(l.lead_id)} className="text-red-500 hover:text-red-700">
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>

            {dashboard && (
              <div className="bg-white rounded-xl border border-slate-200 p-4">
                <h2 className="text-sm font-bold text-slate-900 mb-2.5">
                  Lệch đối soát Core – CRM ({dashboard.reconciliation_list.length})
                </h2>
                <table className="w-full text-xs text-left">
                  <thead>
                    <tr className="bg-slate-50 border-y border-slate-200 text-slate-500">
                      <th className="py-2 px-3">CIF</th>
                      <th className="py-2 px-3">Họ tên</th>
                      <th className="py-2 px-3">Loại lệch</th>
                      <th className="py-2 px-3 text-right">Core</th>
                      <th className="py-2 px-3 text-right">CRM</th>
                      <th className="py-2 px-3 text-right">Chênh lệch</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {dashboard.reconciliation_list.map((r) => (
                      <tr key={r.cif}>
                        <td className="py-2 px-3 font-mono font-semibold">{r.cif}</td>
                        <td className="py-2 px-3">{r.full_name}</td>
                        <td className="py-2 px-3"><span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-semibold">{r.recon_status}</span></td>
                        <td className="py-2 px-3 text-right tabular-nums">{r.core_balance != null ? fmtVnd(r.core_balance) : '—'}</td>
                        <td className="py-2 px-3 text-right tabular-nums">{fmtVnd(r.crm_balance)}</td>
                        <td className="py-2 px-3 text-right tabular-nums font-semibold text-red-600">{fmtVnd(r.balance_diff)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <h2 className="text-sm font-bold text-slate-900 mb-2.5 flex items-center gap-1.5">
                <FileText className="w-4 h-4 text-[#0B4F8C]" />
                Quy định VietABank PDF ({policies.length} Điều)
              </h2>
              <div className="space-y-1.5">
                {policies.map((art, i) => (
                  <details key={i} className="rounded-lg bg-slate-50 border border-slate-200/80 px-3 py-2 text-xs">
                    <summary className="cursor-pointer font-semibold text-[#0B4F8C] flex items-center justify-between">
                      <span>{art.title}</span>
                      <span className="text-[11px] font-normal text-slate-400">Tr.{art.page}</span>
                    </summary>
                    <p className="text-slate-600 mt-2 pt-2 border-t border-slate-200/70 whitespace-pre-line leading-relaxed">{art.content}</p>
                  </details>
                ))}
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Modal: AIDP Delta Sharing */}
      {showShareModal && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-lg w-full p-5 shadow-xl space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-slate-900 text-sm">Kết nối Oracle AIDP (Delta Sharing)</h3>
              <button onClick={() => setShowShareModal(false)} className="text-slate-400 hover:text-slate-700"><X className="w-4 h-4" /></button>
            </div>
            <div className="text-xs text-slate-600 bg-blue-50 border border-blue-200 rounded-lg p-2.5">
              {status?.message}
            </div>
            <div className="space-y-2">
              <input
                value={shareName}
                onChange={(e) => setShareName(e.target.value)}
                placeholder="Tên Share trên AIDP"
                className="w-full text-xs border border-slate-300 rounded-lg px-3 py-1.5 font-mono"
              />
              <textarea
                rows={5}
                value={shareText}
                onChange={(e) => setShareText(e.target.value)}
                placeholder='Dán JSON từ file .share (endpoint & bearerToken)...'
                className="w-full text-xs border border-slate-300 rounded-lg p-2.5 font-mono"
              />
            </div>
            {shareMsg && (
              <div className={`text-xs p-2 rounded-lg ${shareMsg.ok ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'}`}>
                {shareMsg.text}
              </div>
            )}
            <div className="flex justify-end gap-2">
              <button onClick={() => setShowShareModal(false)} className="px-3 py-1.5 text-xs rounded-lg border border-slate-300">Đóng</button>
              <button
                onClick={handleConnectAidp}
                disabled={!shareText.trim()}
                className="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-[#0B4F8C] text-white hover:bg-[#093e6e] disabled:opacity-40"
              >
                Kết nối Live
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal: Lead Confirmation */}
      {leadModal && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-5 shadow-xl space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-slate-900 text-sm">Xác nhận tạo Lead</h3>
              <button onClick={() => setLeadModal(null)} className="text-slate-400 hover:text-slate-700"><X className="w-4 h-4" /></button>
            </div>
            <div className="space-y-2 text-xs">
              <input disabled value={`${leadModal.full_name} (${leadModal.cif})`} className="w-full px-3 py-1.5 rounded-lg bg-slate-100 border border-slate-200" />
              <input
                value={leadModal.product_name}
                onChange={(e) => setLeadModal({ ...leadModal, product_name: e.target.value })}
                className="w-full px-3 py-1.5 rounded-lg border border-slate-300"
              />
              <textarea
                rows={3}
                value={leadModal.notes}
                onChange={(e) => setLeadModal({ ...leadModal, notes: e.target.value })}
                className="w-full px-3 py-1.5 rounded-lg border border-slate-300"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button onClick={() => setLeadModal(null)} className="px-3 py-1.5 text-xs rounded-lg border border-slate-300">Hủy</button>
              <button
                onClick={handleConfirmLead}
                disabled={leadSaving}
                className="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-emerald-600 text-white hover:bg-emerald-700"
              >
                {leadSaving ? 'Đang lưu...' : 'Xác nhận lưu'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
