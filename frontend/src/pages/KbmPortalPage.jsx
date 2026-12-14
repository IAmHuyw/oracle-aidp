import React, { useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  FileText,
  Folder,
  FolderOpen,
  FolderPlus,
  HardDrive,
  History,
  Info,
  Layers,
  Lock,
  Moon,
  MoreHorizontal,
  Plug,
  Plus,
  RefreshCw,
  Search,
  Settings2,
  Shield,
  SlidersHorizontal,
  Sparkles,
  Sun,
  Trash2,
  Upload,
  Users,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
import VabSelect from '../components/VabSelect'
import KbChatPanel from '../components/KbChatPanel'
import { ConfirmModal, ROLE_LABELS, T } from '../lib/theme'

const DOMAIN_SHORT = {
  DOM_CREDIT: 'Tín dụng',
  DOM_DEPOSIT: 'Huy động',
  DOM_PAYMENT: 'Thẻ & Thanh toán',
  DOM_CUSTOMER: 'CSKH',
  DOM_RISK: 'Rủi ro',
  DOM_LEGAL_COMPLIANCE: 'Pháp lý',
  DOM_OPERATIONS: 'Vận hành',
  DOM_DIGITAL_BANKING: 'Ngân hàng số',
  DOM_TECHNOLOGY: 'CNTT',
  DOM_FINANCE: 'Biểu phí',
  DOM_HR_ADMIN: 'Nhân sự',
}

const UNIT_SHORT = {
  TOAN_HANG: 'Toàn hàng',
  NHBL: 'NHBL',
  NHDN: 'NHDN',
  KCNTT: 'KCNTT',
  KVH: 'KVH',
  QTRR: 'QTRR',
}

const SCOPE_SHORT = {
  SCOPE_BANKWIDE: 'Toàn hàng',
  SCOPE_HEAD_OFFICE: 'Hội sở',
  SCOPE_BRANCH_NETWORK: 'Chi nhánh',
  SCOPE_RETAIL_BIZ: 'Bán lẻ',
  SCOPE_CORP_BIZ: 'Doanh nghiệp',
  SCOPE_IT_OPS: 'CNTT & VH',
  SCOPE_CUST_INDIVIDUAL: 'KHCN',
  SCOPE_CUST_CORPORATE: 'KHDN',
}

const SEC_SHORT = {
  PUBLIC: 'Công khai',
  INTERNAL: 'Nội bộ',
  RESTRICTED: 'Hạn chế',
  CONFIDENTIAL: 'Mật',
}

const ACTION_LABELS = {
  UPLOAD: 'Tải lên',
  REPLACE: 'Cập nhật bản mới',
  APPROVE: 'Phê duyệt',
  SEARCH: 'Tra cứu AI',
  DELETE: 'Xóa',
  CHANGE_SECURITY: 'Đổi độ mật',
  FEEDBACK: 'Đánh giá',
}

const STATUS_META = {
  ACTIVE: { label: 'Hiệu lực', dot: '#16A34A' },
  IN_REVIEW: { label: 'Chờ duyệt', dot: '#D97706' },
  DRAFT: { label: 'Nháp', dot: '#94A3B8' },
  EXPIRED: { label: 'Hết hạn', dot: '#DC2626' },
  SUPERSEDED: { label: 'Đã thay thế', dot: '#94A3B8' },
  ARCHIVED: { label: 'Lưu trữ', dot: '#94A3B8' },
}

const TAXONOMY_TABS = [
  { key: 'business_domains', label: 'Thư mục lớn (Lĩnh vực)' },
  { key: 'business_topics', label: 'Thư mục con (Chủ đề)' },
  { key: 'document_types', label: 'Loại văn bản' },
  { key: 'knowledge_types', label: 'Loại tri thức' },
  { key: 'organization_units', label: 'Đơn vị' },
  { key: 'applicability_scopes', label: 'Phạm vi' },
]

function shortDomain(d) {
  return DOMAIN_SHORT[d?.code] || d?.name || ''
}

function shortUnit(u) {
  return UNIT_SHORT[u?.code] || u?.name || ''
}

function shortScope(s) {
  return SCOPE_SHORT[s?.code] || s?.name || ''
}

function slugifyCode(prefix, name) {
  const ascii = String(name || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[đĐ]/g, 'd')
    .toUpperCase()
    .replace(/[^A-Z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 36)
  return `${prefix}_${ascii || Date.now().toString().slice(-4)}`
}

function friendlyErrorMessage(err) {
  const msg = String(err?.message || err || '')
  if (!msg || /failed to fetch|networkerror|load failed/i.test(msg)) {
    return 'Không thể kết nối tới Kho tri thức. Vui lòng thử lại.'
  }
  return msg
}

function fileBadgeMeta(fileFormat, fileName) {
  const fmt = String(fileFormat || '').toUpperCase()
  const lower = String(fileName || '').toLowerCase()
  if (fmt === 'DOCX' || lower.endsWith('.docx')) return { label: 'DOCX', bg: '#EFF6FF', color: '#1D4ED8' }
  if (fmt === 'XLSX' || lower.endsWith('.xlsx') || lower.endsWith('.xls')) return { label: 'XLSX', bg: '#ECFDF5', color: '#047857' }
  if (fmt === 'TXT' || lower.endsWith('.txt')) return { label: 'TXT', bg: '#F3F4F6', color: '#4B5563' }
  return { label: 'PDF', bg: '#FEF2F2', color: '#B91C1C' }
}

function formatDateVN(iso) {
  if (!iso) return '—'
  const m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})/)
  return m ? `${m[3]}/${m[2]}/${m[1]}` : String(iso)
}

function SecurityPill({ code }) {
  const c = String(code || 'PUBLIC').toUpperCase()
  const label = SEC_SHORT[c] || 'Công khai'
  if (c === 'CONFIDENTIAL') {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full whitespace-nowrap" style={{ backgroundColor: T.errorBg, color: T.errorDark }}>
        <Lock className="w-3 h-3" /> {label}
      </span>
    )
  }
  if (c === 'RESTRICTED') {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full whitespace-nowrap" style={{ backgroundColor: T.warningBg, color: T.warningDark }}>
        <Shield className="w-3 h-3" /> {label}
      </span>
    )
  }
  if (c === 'INTERNAL') {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full whitespace-nowrap" style={{ backgroundColor: T.primaryLight, color: T.primary }}>
        {label}
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full whitespace-nowrap" style={{ backgroundColor: T.successBg, color: T.successDark }}>
      <Users className="w-3 h-3" /> {label}
    </span>
  )
}

function CompactMultiChips({ items, selectedCodes, onChange, labelFn }) {
  const toggle = (code) => {
    if (selectedCodes.includes(code)) onChange(selectedCodes.filter((c) => c !== code))
    else onChange([...selectedCodes, code])
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((it) => {
        const active = selectedCodes.includes(it.code)
        return (
          <button
            key={it.code}
            type="button"
            onClick={() => toggle(it.code)}
            className="px-2.5 py-1 rounded-lg text-[11.5px] border transition cursor-pointer"
            style={{
              backgroundColor: active ? T.primaryLight : T.subtleBg,
              borderColor: active ? T.primary : T.cardBorder,
              color: active ? T.primary : T.textSecondary,
              fontWeight: active ? 700 : 500,
            }}
          >
            {labelFn ? labelFn(it) : it.name}
          </button>
        )
      })}
    </div>
  )
}

function RowActionMenu({ doc, canManageKb, onOpenFile, onPreviewInfo, onNewVersion, onApprove, onDelete }) {
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState({ top: 0, right: 0 })
  const btnRef = useRef(null)
  const menuRef = useRef(null)

  const toggleMenu = (e) => {
    e.stopPropagation()
    if (!open && btnRef.current) {
      const rect = btnRef.current.getBoundingClientRect()
      const menuHeight = canManageKb ? 225 : 130
      const openUp = rect.bottom + menuHeight > window.innerHeight - 16
      setPos({
        top: openUp ? Math.max(8, rect.top - menuHeight - 4) : rect.bottom + 4,
        right: Math.max(8, window.innerWidth - rect.right),
      })
    }
    setOpen((v) => !v)
  }

  useEffect(() => {
    if (!open) return
    const handleOutside = (e) => {
      if (btnRef.current && !btnRef.current.contains(e.target) && menuRef.current && !menuRef.current.contains(e.target)) {
        setOpen(false)
      }
    }
    const handleClose = () => setOpen(false)
    document.addEventListener('mousedown', handleOutside)
    window.addEventListener('resize', handleClose)
    window.addEventListener('scroll', handleClose, true)
    const handleKey = (e) => {
      if (e.key === 'Escape') setOpen(false)
    }
    window.addEventListener('keydown', handleKey)
    return () => {
      document.removeEventListener('mousedown', handleOutside)
      window.removeEventListener('resize', handleClose)
      window.removeEventListener('scroll', handleClose, true)
      window.removeEventListener('keydown', handleKey)
    }
  }, [open])

  return (
    <div className="relative inline-flex" onClick={(e) => e.stopPropagation()}>
      <button
        ref={btnRef}
        type="button"
        onClick={toggleMenu}
        className="w-8 h-8 rounded-lg inline-flex items-center justify-center cursor-pointer transition"
        style={{ backgroundColor: open ? T.primaryLight : 'transparent', color: open ? T.primary : T.textMuted }}
        title="Thao tác"
      >
        <MoreHorizontal className="w-4 h-4" />
      </button>

      {open && (
        <div
          ref={menuRef}
          className="fixed z-50 w-52 rounded-xl border py-1.5 shadow-xl text-left"
          style={{ top: `${pos.top}px`, right: `${pos.right}px`, backgroundColor: T.cardBg, borderColor: T.cardBorder }}
        >
          <button
            type="button"
            onClick={() => { setOpen(false); onOpenFile(doc) }}
            className="w-full px-3.5 py-2 text-[12.5px] font-medium flex items-center gap-2.5 cursor-pointer hover:opacity-80"
            style={{ color: T.text }}
          >
            <Eye className="w-3.5 h-3.5" style={{ color: T.primary }} />
            Mở tệp gốc
          </button>

          <a
            href={api.kbFileDownloadUrl(doc.doc_id)}
            download={doc.file_name || `${doc.doc_code}.pdf`}
            onClick={() => setOpen(false)}
            className="w-full px-3.5 py-2 text-[12.5px] font-medium flex items-center gap-2.5 hover:opacity-80"
            style={{ color: T.text }}
          >
            <Download className="w-3.5 h-3.5" style={{ color: T.textMuted }} />
            Tải xuống
          </a>

          <button
            type="button"
            onClick={() => { setOpen(false); onPreviewInfo(doc) }}
            className="w-full px-3.5 py-2 text-[12.5px] font-medium flex items-center gap-2.5 cursor-pointer hover:opacity-80"
            style={{ color: T.text }}
          >
            <Info className="w-3.5 h-3.5" style={{ color: T.textMuted }} />
            Phân loại & phiên bản
          </button>

          {canManageKb && (
            <>
              <div className="my-1 border-t" style={{ borderColor: T.cardBorder }} />
              {(doc.status === 'IN_REVIEW' || doc.status === 'DRAFT') && (
                <button
                  type="button"
                  onClick={() => { setOpen(false); onApprove(doc) }}
                  className="w-full px-3.5 py-2 text-[12.5px] font-semibold flex items-center gap-2.5 cursor-pointer hover:opacity-80"
                  style={{ color: T.successDark }}
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  Phê duyệt
                </button>
              )}
              <button
                type="button"
                onClick={() => { setOpen(false); onNewVersion(doc) }}
                className="w-full px-3.5 py-2 text-[12.5px] font-medium flex items-center gap-2.5 cursor-pointer hover:opacity-80"
                style={{ color: T.text }}
              >
                <RefreshCw className="w-3.5 h-3.5" style={{ color: T.textMuted }} />
                Cập nhật bản mới
              </button>
              <button
                type="button"
                onClick={() => { setOpen(false); onDelete(doc) }}
                className="w-full px-3.5 py-2 text-[12.5px] font-medium flex items-center gap-2.5 cursor-pointer hover:opacity-80"
                style={{ color: T.errorDark }}
              >
                <Trash2 className="w-3.5 h-3.5" />
                Xóa văn bản
              </button>
            </>
          )}
        </div>
      )}
    </div>
  )
}

export default function KbmPortalPage({
  currentUser = null,
  canManageKb = false,
  isDark = false,
  toggleTheme,
  onBackToC360,
  onOpenSourceDoc,
  showToast,
}) {
  // Enterprise Knowledge Data Platform: org name & connected consumer apps
  const [orgName, setOrgName] = useState('VietABank')
  const [consumers, setConsumers] = useState([])
  const [consumersLoading, setConsumersLoading] = useState(false)
  const [newAppId, setNewAppId] = useState('')
  const [newAppName, setNewAppName] = useState('')
  const [newAppDesc, setNewAppDesc] = useState('')
  const [newAppMaxSec, setNewAppMaxSec] = useState('PUBLIC')
  const [newAppCanWrite, setNewAppCanWrite] = useState(false)
  const [savingApp, setSavingApp] = useState(false)
  const [chatOpen, setChatOpen] = useState(false)

  // Google Drive Explorer Modes:
  // viewMode: 'DRIVE' (hierarchical All -> Big Folder -> Subfolder -> ... -> File) | 'ALL_FILES' | 'TAXONOMY' | 'AUDIT'
  const [viewMode, setViewMode] = useState('DRIVE')
  // Drill-down path inside DRIVE:
  // currentDomainCode = null (at root "Kho tri thức") | 'DOM_...'
  // topicPath = [] (at domain root) | [topicObj1, topicObj2, ...] (arbitrary depth via parent_id!)
  const [currentDomainCode, setCurrentDomainCode] = useState(null)
  const [topicPath, setTopicPath] = useState([])
  const [treeExpanded, setTreeExpanded] = useState({}) // { [domainCode]: boolean }

  const [taxonomy, setTaxonomy] = useState({
    business_domains: [],
    business_topics: [],
    knowledge_types: [],
    document_types: [],
    organization_units: [],
    applicability_scopes: [],
    security_classifications: [],
  })
  const [docs, setDocs] = useState([])
  const [connected, setConnected] = useState(true)
  const [loading, setLoading] = useState(false)
  const [offlineMsg, setOfflineMsg] = useState('')

  // Search & Popover Filters
  const [unitFilter, setUnitFilter] = useState('ALL')
  const [docTypeFilter, setDocTypeFilter] = useState('ALL')
  const [knowledgeTypeFilter, setKnowledgeTypeFilter] = useState('ALL')
  const [scopeFilter, setScopeFilter] = useState('ALL')
  const [secFilter, setSecFilter] = useState('ALL')
  const [showFilters, setShowFilters] = useState(false)
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)

  // Create Folder Modal (Google Drive "+ Thư mục mới" right at current level!)
  const [showFolderModal, setShowFolderModal] = useState(false)
  const [newFolderName, setNewFolderName] = useState('')
  const [creatingFolder, setCreatingFolder] = useState(false)

  // Upload Modal (auto-preselects current folder!)
  const [showUploadModal, setShowUploadModal] = useState(false)
  const [showUpAdvanced, setShowUpAdvanced] = useState(false)
  const [upFile, setUpFile] = useState(null)
  const [upTitle, setUpTitle] = useState('')
  const [upCode, setUpCode] = useState('')
  const [upOwnerUnit, setUpOwnerUnit] = useState('TOAN_HANG')
  const [upDomains, setUpDomains] = useState([])
  const [upTopics, setUpTopics] = useState([])
  const [upScopes, setUpScopes] = useState(['SCOPE_BANKWIDE'])
  const [upSec, setUpSec] = useState('PUBLIC')
  const [upDocType, setUpDocType] = useState('REGULATION_DOC')
  const [upKnowledgeType, setUpKnowledgeType] = useState('REGULATION')
  const [upEffFrom, setUpEffFrom] = useState('')
  const [upLoading, setUpLoading] = useState(false)

  // New Version Modal
  const [versionModal, setVersionModal] = useState(null)
  const [verFile, setVerFile] = useState(null)
  const [verEffFrom, setVerEffFrom] = useState('')
  const [verLoading, setVerLoading] = useState(false)

  // Delete ConfirmModal
  const [deleteTarget, setDeleteTarget] = useState(null)

  // 3-Tab Detail Drawer
  const [detailDoc, setDetailDoc] = useState(null)
  const [detailTab, setDetailTab] = useState('classify')
  const [detailVersions, setDetailVersions] = useState([])
  const [editSec, setEditSec] = useState('PUBLIC')
  const [editDocType, setEditDocType] = useState('')
  const [editKnowledgeType, setEditKnowledgeType] = useState('')
  const [editDomains, setEditDomains] = useState([])
  const [editTopics, setEditTopics] = useState([])
  const [editScopes, setEditScopes] = useState([])
  const [editStatus, setEditStatus] = useState('ACTIVE')
  const [savingMeta, setSavingMeta] = useState(false)

  // Audit & Taxonomy Admin
  const [auditLogs, setAuditLogs] = useState([])
  const [auditLoading, setAuditLoading] = useState(false)
  const [taxTab, setTaxTab] = useState('business_domains')
  const [taxNewCode, setTaxNewCode] = useState('')
  const [taxNewName, setTaxNewName] = useState('')
  const [taxNewDomainId, setTaxNewDomainId] = useState('')
  const [taxSaving, setTaxSaving] = useState(false)

  const filterBoxRef = useRef(null)

  const loadTaxonomy = async (includeInactive = false) => {
    try {
      const res = await api.getKbTaxonomy(includeInactive)
      setTaxonomy({
        business_domains: res.business_domains || [],
        business_topics: res.business_topics || [],
        knowledge_types: res.knowledge_types || [],
        document_types: res.document_types || [],
        organization_units: res.organization_units || [],
        applicability_scopes: res.applicability_scopes || [],
        security_classifications: res.security_classifications || [],
      })
    } catch {
      // handled by loadDocs
    }
  }

  const loadDocs = async () => {
    setLoading(true)
    setOfflineMsg('')
    try {
      const res = await api.listKbDocuments()
      setDocs(res.documents || [])
      setConnected(true)
    } catch (err) {
      setConnected(false)
      setOfflineMsg(friendlyErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  const loadAudit = async () => {
    if (!canManageKb) return
    setAuditLoading(true)
    try {
      const res = await api.listKbAudit(50)
      setAuditLogs(res.logs || [])
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    } finally {
      setAuditLoading(false)
    }
  }

  const loadConsumers = async () => {
    setConsumersLoading(true)
    try {
      const res = await api.listKbConsumers()
      if (res.org_name) setOrgName(res.org_name)
      setConsumers(res.consumers || [])
    } catch {
      // ignore if unauthorized
    } finally {
      setConsumersLoading(false)
    }
  }

  const handleCreateConsumer = async (e) => {
    e.preventDefault()
    if (!newAppId.trim() || !newAppName.trim()) return
    setSavingApp(true)
    try {
      await api.createKbConsumer({
        app_id: newAppId.trim().toLowerCase(),
        name: newAppName.trim(),
        description: newAppDesc.trim(),
        max_security_code: newAppMaxSec,
        can_write: newAppCanWrite,
        allowed_domains: ['ALL'],
        allowed_units: ['ALL'],
      })
      setNewAppId('')
      setNewAppName('')
      setNewAppDesc('')
      setNewAppMaxSec('PUBLIC')
      setNewAppCanWrite(false)
      showToast?.('Đã đăng ký ứng dụng kết nối mới', 'success')
      await loadConsumers()
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    } finally {
      setSavingApp(false)
    }
  }

  const handleToggleConsumerStatus = async (app) => {
    if (app.app_id === 'vietabank_c360') {
      showToast?.('Không thể khóa ứng dụng quản trị chính đang hoạt động.', 'error')
      return
    }
    const nextStatus = app.status === 'ACTIVE' ? 'SUSPENDED' : 'ACTIVE'
    try {
      await api.updateKbConsumer(app.app_id, { status: nextStatus })
      showToast?.(
        nextStatus === 'ACTIVE' ? `Đã mở kết nối cho ${app.name}` : `Đã tạm khóa kết nối của ${app.name}`,
        'success'
      )
      await loadConsumers()
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    }
  }

  useEffect(() => {
    loadConsumers()
    loadTaxonomy(false)
    loadDocs()
  }, [])

  useEffect(() => {
    if (viewMode === 'AUDIT') loadAudit()
    if (viewMode === 'TAXONOMY') loadTaxonomy(true)
    if (viewMode === 'CONSUMERS') loadConsumers()
  }, [viewMode])

  useEffect(() => {
    if (!showFilters) return
    const onDown = (e) => {
      if (filterBoxRef.current && !filterBoxRef.current.contains(e.target)) setShowFilters(false)
    }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [showFilters])

  useEffect(() => {
    if (!showUploadModal && !showFolderModal && !versionModal && !detailDoc) return
    const onKey = (e) => {
      if (e.key === 'Escape') {
        setShowUploadModal(false)
        setShowFolderModal(false)
        setVersionModal(null)
        setDetailDoc(null)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [showUploadModal, showFolderModal, versionModal, detailDoc])

  // Active filter chips
  const activeFilterChips = useMemo(() => {
    const chips = []
    if (unitFilter !== 'ALL') {
      const u = taxonomy.organization_units.find((x) => x.code === unitFilter)
      chips.push({ key: 'unit', label: `Đơn vị: ${shortUnit(u) || unitFilter}`, clear: () => setUnitFilter('ALL') })
    }
    if (docTypeFilter !== 'ALL') {
      const t = taxonomy.document_types.find((x) => x.code === docTypeFilter)
      chips.push({ key: 'dt', label: `Văn bản: ${t?.name || docTypeFilter}`, clear: () => setDocTypeFilter('ALL') })
    }
    if (knowledgeTypeFilter !== 'ALL') {
      const k = taxonomy.knowledge_types.find((x) => x.code === knowledgeTypeFilter)
      chips.push({ key: 'kt', label: `Tri thức: ${k?.name || knowledgeTypeFilter}`, clear: () => setKnowledgeTypeFilter('ALL') })
    }
    if (scopeFilter !== 'ALL') {
      const s = taxonomy.applicability_scopes.find((x) => x.code === scopeFilter)
      chips.push({ key: 'sc', label: `Phạm vi: ${shortScope(s) || scopeFilter}`, clear: () => setScopeFilter('ALL') })
    }
    if (secFilter !== 'ALL') {
      chips.push({ key: 'sec', label: `Độ mật: ${SEC_SHORT[secFilter] || secFilter}`, clear: () => setSecFilter('ALL') })
    }
    return chips
  }, [unitFilter, docTypeFilter, knowledgeTypeFilter, scopeFilter, secFilter, taxonomy])

  // Base filtered docs (search + popover filters)
  const globallyFilteredDocs = useMemo(() => {
    const needle = q.trim().toLowerCase()
    return docs.filter((d) => {
      if (unitFilter !== 'ALL' && !(d.units || []).some((u) => u.code === unitFilter)) return false
      if (docTypeFilter !== 'ALL' && d.document_type_code !== docTypeFilter) return false
      if (knowledgeTypeFilter !== 'ALL' && d.knowledge_type_code !== knowledgeTypeFilter) return false
      if (scopeFilter !== 'ALL' && !(d.applicability_scopes || []).some((s) => s.code === scopeFilter)) return false
      if (secFilter !== 'ALL' && d.security_code !== secFilter) return false
      if (needle) {
        const domStr = (d.domains || []).map((x) => `${shortDomain(x)} ${x.name}`).join(' ')
        const topStr = (d.topics || []).map((x) => x.name).join(' ')
        const hay = `${d.title || ''} ${d.doc_code || ''} ${d.file_name || ''} ${d.document_type_name || ''} ${domStr} ${topStr}`.toLowerCase()
        if (!hay.includes(needle)) return false
      }
      return true
    })
  }, [docs, unitFilter, docTypeFilter, knowledgeTypeFilter, scopeFilter, secFilter, q])

  const activeDomains = useMemo(
    () => (taxonomy.business_domains || []).filter((d) => d.status === 'ACTIVE'),
    [taxonomy.business_domains]
  )
  const activeTopics = useMemo(
    () => (taxonomy.business_topics || []).filter((t) => t.status === 'ACTIVE'),
    [taxonomy.business_topics]
  )

  const currentDomain = useMemo(
    () => activeDomains.find((d) => d.code === currentDomainCode) || null,
    [activeDomains, currentDomainCode]
  )
  const currentTopic = topicPath.length > 0 ? topicPath[topicPath.length - 1] : null

  // Recursive descendant topic codes helper so folder counts reflect all nested files
  const getTopicSubtreeCodes = (topicId) => {
    const codes = new Set()
    const walk = (tid) => {
      const t = activeTopics.find((x) => x.id === tid)
      if (t) codes.add(t.code)
      for (const child of activeTopics) {
        if (child.parent_id === tid && !codes.has(child.code)) walk(child.id)
      }
    }
    walk(topicId)
    return codes
  }

  const countDocsInDomain = (domCode) =>
    globallyFilteredDocs.filter((d) => (d.domains || []).some((x) => x.code === domCode)).length

  const countDocsInTopic = (topicId) => {
    const subCodes = getTopicSubtreeCodes(topicId)
    return globallyFilteredDocs.filter((d) => (d.topics || []).some((t) => subCodes.has(t.code))).length
  }

  const countSubfoldersInDomain = (domainId) =>
    activeTopics.filter((t) => t.domain_id === domainId && !t.parent_id).length

  const countSubfoldersInTopic = (topicId) =>
    activeTopics.filter((t) => t.parent_id === topicId).length

  const isSearchingOrFiltering = Boolean(q.trim() || activeFilterChips.length > 0)

  // Compute Google Drive Folders & Files at current level!
  const { visibleFolders, visibleFiles } = useMemo(() => {
    if (viewMode === 'ALL_FILES' || isSearchingOrFiltering) {
      // Flat search/filter results across entire Drive (or All Files view)
      let scoped = globallyFilteredDocs
      if (viewMode === 'DRIVE' && currentDomainCode) {
        scoped = scoped.filter((d) => (d.domains || []).some((x) => x.code === currentDomainCode))
        if (currentTopic) {
          const subCodes = getTopicSubtreeCodes(currentTopic.id)
          scoped = scoped.filter((d) => (d.topics || []).some((t) => subCodes.has(t.code)))
        }
      }
      return { visibleFolders: [], visibleFiles: scoped }
    }

    // LEVEL 0: Root "Kho tri thức" -> Big Folders (Business Domains) + uncategorized files (if any)
    if (!currentDomain) {
      const folders = activeDomains
        .map((dom) => ({
          kind: 'DOMAIN',
          id: dom.id,
          code: dom.code,
          name: shortDomain(dom),
          fullName: dom.name,
          fileCount: countDocsInDomain(dom.code),
          subCount: countSubfoldersInDomain(dom.id),
          raw: dom,
        }))
        .filter((f) => f.fileCount > 0 || f.subCount > 0 || canManageKb)
      const rootLooseFiles = globallyFilteredDocs.filter((d) => !(d.domains || []).length)
      return { visibleFolders: folders, visibleFiles: rootLooseFiles }
    }

    // LEVEL 1: Inside Big Folder (Domain) -> Subfolders (Top-level Topics of this domain) + direct files in this domain without a topic here
    if (!currentTopic) {
      const domainTopics = activeTopics.filter((t) => t.domain_id === currentDomain.id && !t.parent_id)
      const domainAllTopicCodes = new Set(activeTopics.filter((t) => t.domain_id === currentDomain.id).map((t) => t.code))
      const folders = domainTopics.map((top) => ({
        kind: 'TOPIC',
        id: top.id,
        code: top.code,
        name: top.name,
        fullName: top.name,
        fileCount: countDocsInTopic(top.id),
        subCount: countSubfoldersInTopic(top.id),
        raw: top,
      }))
      const directFiles = globallyFilteredDocs.filter((d) => {
        const inDomain = (d.domains || []).some((x) => x.code === currentDomain.code)
        if (!inDomain) return false
        const hasTopicInThisDomain = (d.topics || []).some((t) => domainAllTopicCodes.has(t.code))
        return !hasTopicInThisDomain
      })
      return { visibleFolders: folders, visibleFiles: directFiles }
    }

    // LEVEL 2+: Inside Subfolder (Topic) -> Nested Sub-topics (parent_id === currentTopic.id) + files belonging to this topic
    const childTopics = activeTopics.filter((t) => t.parent_id === currentTopic.id)
    const childSubCodes = new Set()
    for (const ct of childTopics) {
      for (const c of getTopicSubtreeCodes(ct.id)) childSubCodes.add(c)
    }
    const folders = childTopics.map((top) => ({
      kind: 'TOPIC',
      id: top.id,
      code: top.code,
      name: top.name,
      fullName: top.name,
      fileCount: countDocsInTopic(top.id),
      subCount: countSubfoldersInTopic(top.id),
      raw: top,
    }))
    const directFiles = globallyFilteredDocs.filter((d) => {
      const hasThisTopic = (d.topics || []).some((t) => t.code === currentTopic.code)
      const inChildTopic = (d.topics || []).some((t) => childSubCodes.has(t.code))
      return hasThisTopic && !inChildTopic
    })
    return { visibleFolders: folders, visibleFiles: directFiles }
  }, [viewMode, isSearchingOrFiltering, globallyFilteredDocs, currentDomain, currentTopic, activeDomains, activeTopics, canManageKb])

  // Pagination applies to combined rows (folders first, then files — exact Google Drive order!)
  const combinedRows = useMemo(() => {
    const fRows = visibleFolders.map((f) => ({ rowType: 'FOLDER', key: `f-${f.kind}-${f.code}`, data: f }))
    const dRows = visibleFiles.map((d) => ({ rowType: 'FILE', key: `d-${d.doc_id}`, data: d }))
    return [...fRows, ...dRows]
  }, [visibleFolders, visibleFiles])

  const totalPages = Math.max(1, Math.ceil(combinedRows.length / pageSize))
  const safePage = Math.min(page, totalPages)
  const pagedRows = useMemo(() => {
    const start = (safePage - 1) * pageSize
    return combinedRows.slice(start, start + pageSize)
  }, [combinedRows, safePage, pageSize])

  // Navigation helpers
  const goToDriveRoot = () => {
    setViewMode('DRIVE')
    setCurrentDomainCode(null)
    setTopicPath([])
    setPage(1)
  }

  const enterDomain = (domCode) => {
    setViewMode('DRIVE')
    setCurrentDomainCode(domCode)
    setTopicPath([])
    setTreeExpanded((prev) => ({ ...prev, [domCode]: true }))
    setPage(1)
  }

  const enterTopic = (topicObj, parentDomainCode = null) => {
    setViewMode('DRIVE')
    if (parentDomainCode) setCurrentDomainCode(parentDomainCode)
    // Build full path from root topic to clicked topic
    const chain = []
    let cursor = topicObj
    const guard = new Set()
    while (cursor && !guard.has(cursor.id)) {
      guard.add(cursor.id)
      chain.unshift(cursor)
      cursor = cursor.parent_id ? activeTopics.find((t) => t.id === cursor.parent_id) : null
    }
    setTopicPath(chain)
    setPage(1)
  }

  const openFolderRow = (folder) => {
    if (folder.kind === 'DOMAIN') {
      enterDomain(folder.code)
    } else {
      enterTopic(folder.raw)
    }
  }

  const openUploadInCurrentFolder = () => {
    setUpDomains(currentDomain ? [currentDomain.code] : ['DOM_OPERATIONS'])
    setUpTopics(currentTopic ? [currentTopic.code] : [])
    setShowUploadModal(true)
  }

  const handleCreateFolderHere = async (e) => {
    e.preventDefault()
    const name = newFolderName.trim()
    if (!name) return
    setCreatingFolder(true)
    try {
      if (!currentDomain) {
        // Creating a Big Folder (Business Domain) at root
        const code = slugifyCode('DOM', name)
        await api.createKbTaxonomyItem('business_domains', { code, name })
      } else {
        // Creating a Subfolder (Business Topic) inside currentDomain / currentTopic
        const code = slugifyCode('TOP', name)
        await api.createKbTaxonomyItem('business_topics', {
          code,
          name,
          domain_id: currentDomain.id,
          parent_id: currentTopic ? currentTopic.id : null,
        })
      }
      setNewFolderName('')
      setShowFolderModal(false)
      showToast?.(`Đã tạo thư mục "${name}".`, 'success')
      await loadTaxonomy(false)
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    } finally {
      setCreatingFolder(false)
    }
  }

  const openOriginalFile = (doc, versionId = null) => {
    onOpenSourceDoc?.({
      doc_id: doc.doc_id,
      version_id: versionId,
      doc_code: doc.doc_code,
      file_name: doc.file_name,
      mime_type: doc.mime_type,
      page_count: doc.page_count,
      title: `${doc.doc_code} — ${doc.title}`,
      page: 1,
    })
  }

  const openDetailDrawer = async (doc) => {
    setDetailDoc(doc)
    setDetailTab('classify')
    setEditSec(doc.security_code || 'PUBLIC')
    setEditDocType(doc.document_type_code || '')
    setEditKnowledgeType(doc.knowledge_type_code || '')
    setEditDomains((doc.domains || []).map((x) => x.code))
    setEditTopics((doc.topics || []).map((x) => x.code))
    setEditScopes((doc.applicability_scopes || []).map((x) => x.code))
    setEditStatus(doc.status || 'ACTIVE')
    setDetailVersions([])
    try {
      const vRes = await api.listKbDocumentVersions(doc.doc_id)
      setDetailVersions(vRes.versions || [])
    } catch {
      setDetailVersions([])
    }
  }

  const handleUpload = async (e) => {
    e.preventDefault()
    if (!upFile) {
      showToast?.('Vui lòng chọn tệp văn bản.', 'error')
      return
    }
    setUpLoading(true)
    try {
      const fd = new FormData()
      fd.append('file', upFile)
      fd.append('title', upTitle.trim())
      fd.append('doc_code', upCode.trim())
      fd.append('owner_unit_code', upOwnerUnit)
      fd.append('domain_codes', upDomains.join(','))
      fd.append('topic_codes', upTopics.join(','))
      fd.append('applicability_codes', upScopes.join(','))
      fd.append('security_code', upSec)
      fd.append('document_type_code', upDocType)
      fd.append('knowledge_type_code', upKnowledgeType)
      fd.append('effective_from', upEffFrom.trim())
      fd.append('auto_activate', 'true')
      const res = await api.uploadKbDocument(fd)
      showToast?.(`Đã tải lên ${res.document?.doc_code || upFile.name}.`, 'success')
      setUpFile(null)
      setUpTitle('')
      setUpCode('')
      setUpEffFrom('')
      setShowUpAdvanced(false)
      setShowUploadModal(false)
      await loadDocs()
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    } finally {
      setUpLoading(false)
    }
  }

  const handleCreateVersion = async (e) => {
    e.preventDefault()
    if (!versionModal || !verFile) {
      showToast?.('Vui lòng chọn tệp phiên bản mới.', 'error')
      return
    }
    setVerLoading(true)
    try {
      const fd = new FormData()
      fd.append('file', verFile)
      fd.append('effective_from', verEffFrom.trim())
      const res = await api.createKbDocumentVersion(versionModal.doc_id, fd)
      showToast?.(`Đã cập nhật ${res.document?.doc_code} lên v${res.document?.version_no}.`, 'success')
      setVersionModal(null)
      setVerFile(null)
      setVerEffFrom('')
      await loadDocs()
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    } finally {
      setVerLoading(false)
    }
  }

  const handleSaveMetadata = async () => {
    if (!detailDoc) return
    setSavingMeta(true)
    try {
      const res = await api.updateKbDocument(detailDoc.doc_id, {
        security_code: editSec,
        document_type_code: editDocType || undefined,
        knowledge_type_code: editKnowledgeType || undefined,
        domain_codes: editDomains,
        topic_codes: editTopics,
        applicability_codes: editScopes,
        status: editStatus,
      })
      setDetailDoc(res.document)
      showToast?.('Đã lưu thay đổi.', 'success')
      await loadDocs()
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    } finally {
      setSavingMeta(false)
    }
  }

  const handleApproveDoc = async (doc) => {
    try {
      const res = await api.approveKbDocument(doc.doc_id)
      if (detailDoc?.doc_id === doc.doc_id) setDetailDoc(res.document)
      showToast?.(`Đã phê duyệt ${doc.doc_code}.`, 'success')
      await loadDocs()
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    }
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    const target = deleteTarget
    setDeleteTarget(null)
    try {
      await api.deleteKbDocument(target.doc_id)
      if (detailDoc?.doc_id === target.doc_id) setDetailDoc(null)
      showToast?.(`Đã xóa ${target.doc_code}.`, 'success')
      await loadDocs()
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    }
  }

  const handleCreateTaxonomy = async (e) => {
    e.preventDefault()
    if (!taxNewCode.trim() || !taxNewName.trim()) return
    setTaxSaving(true)
    try {
      const payload = { code: taxNewCode.trim().toUpperCase(), name: taxNewName.trim() }
      if (taxTab === 'business_topics') {
        payload.domain_id = Number(taxNewDomainId || taxonomy.business_domains[0]?.id)
      }
      await api.createKbTaxonomyItem(taxTab, payload)
      setTaxNewCode('')
      setTaxNewName('')
      showToast?.('Đã thêm danh mục.', 'success')
      await loadTaxonomy(true)
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    } finally {
      setTaxSaving(false)
    }
  }

  const handleToggleTaxonomy = async (item) => {
    try {
      const nextStatus = item.status === 'ACTIVE' ? 'DEPRECATED' : 'ACTIVE'
      await api.updateKbTaxonomyItem(taxTab, item.id, { status: nextStatus })
      await loadTaxonomy(true)
    } catch (err) {
      showToast?.(friendlyErrorMessage(err), 'error')
    }
  }

  // Topics available for selected domains inside Upload / Detail drawer
  const availableUploadTopics = useMemo(() => {
    const domIds = new Set(activeDomains.filter((d) => upDomains.includes(d.code)).map((d) => d.id))
    return activeTopics.filter((t) => domIds.has(t.domain_id))
  }, [activeDomains, activeTopics, upDomains])

  const availableEditTopics = useMemo(() => {
    const domIds = new Set(activeDomains.filter((d) => editDomains.includes(d.code)).map((d) => d.id))
    return activeTopics.filter((t) => domIds.has(t.domain_id))
  }, [activeDomains, activeTopics, editDomains])

  const userRole = currentUser?.role_name || currentUser?.role || ''
  const userDisplayName = currentUser?.display_name || currentUser?.full_name || currentUser?.username || ''

  return (
    <div className="h-screen w-screen overflow-hidden flex flex-col" style={{ backgroundColor: T.pageBg }}>
      {/* STANDALONE KBM DATA PLATFORM HEADER */}
      <header
        className="h-[54px] px-4 sm:px-5 border-b flex items-center justify-between gap-3 shrink-0"
        style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
      >
        <div className="flex items-center gap-3 min-w-0">
          <div
            className="w-8 h-8 rounded-xl flex items-center justify-center text-white shrink-0 shadow-sm"
            style={{ backgroundColor: T.primary }}
          >
            <Layers className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="text-[15px] font-bold tracking-tight truncate" style={{ color: T.textHeading }}>
                KBM Platform
              </span>
              <span
                className="hidden sm:inline-flex items-center text-[10.5px] font-semibold px-2 py-0.5 rounded-full"
                style={{ backgroundColor: T.primaryLight, color: T.primary }}
              >
                Knowledge Data Platform
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={() => setChatOpen((v) => !v)}
            className="h-[34px] px-3 rounded-xl border text-[12px] font-bold inline-flex items-center gap-1.5 cursor-pointer transition whitespace-nowrap"
            style={{
              backgroundColor: chatOpen ? T.primaryLight : T.subtleBg,
              borderColor: chatOpen ? T.primary : T.cardBorder,
              color: chatOpen ? T.primary : T.textHeading,
            }}
            title="Hỏi đáp trực tiếp với Trợ lý Kho tri thức"
          >
            <Sparkles className="w-3.5 h-3.5" style={{ color: T.primary }} />
            <span>Hỏi AI</span>
          </button>

          <span
            className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl border text-[12px] font-semibold"
            style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.textSecondary }}
          >
            <Building2 className="w-3.5 h-3.5" style={{ color: T.primary }} />
            {orgName}
          </span>

          {onBackToC360 && (
            <button
              type="button"
              onClick={onBackToC360}
              className="h-[34px] px-3 rounded-xl border text-[12px] font-semibold inline-flex items-center gap-1.5 cursor-pointer hover:opacity-85 transition"
              style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.textSecondary }}
              title="Quay lại ứng dụng VietABank C360"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span className="hidden md:inline">VietABank C360</span>
            </button>
          )}

          {toggleTheme && (
            <button
              type="button"
              onClick={toggleTheme}
              className="w-[34px] h-[34px] rounded-xl border flex items-center justify-center cursor-pointer hover:opacity-85 transition"
              style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.textMuted }}
              title={isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          )}

          {currentUser && (
            <div
              className="hidden lg:flex items-center gap-2 pl-2.5 border-l"
              style={{ borderColor: T.cardBorder }}
            >
              <div className="text-right leading-tight">
                <div className="text-[12px] font-bold" style={{ color: T.textHeading }}>
                  {userDisplayName}
                </div>
                <div className="text-[10.5px]" style={{ color: T.textMuted }}>
                  {ROLE_LABELS[userRole] || userRole}
                </div>
              </div>
            </div>
          )}
        </div>
      </header>

      <div className="flex-1 min-h-0 p-3 sm:p-4 overflow-y-auto space-y-3 fade-up">
        {offlineMsg && (
          <div className="rounded-xl px-4 py-3 border flex items-center justify-between gap-2 text-[13px]" style={{ backgroundColor: T.errorBg, borderColor: T.error, color: T.errorDark }}>
            <span className="flex items-center gap-2"><AlertTriangle className="w-4 h-4 shrink-0" /> {offlineMsg}</span>
            <button type="button" onClick={loadDocs} className="px-3 py-1 rounded-lg border text-[12px] font-semibold cursor-pointer" style={{ backgroundColor: T.cardBg, borderColor: T.error }}>
              Thử lại
            </button>
          </div>
        )}

        {/* GOOGLE DRIVE HIERARCHICAL WORKSPACE */}
        <div
          className="rounded-2xl border overflow-hidden flex flex-col xl:flex-row xl:h-[calc(100vh-86px)] xl:min-h-[540px]"
          style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
        >
        {/* LEFT GOOGLE DRIVE RAIL (Tree Explorer) */}
        <aside
          className="w-full xl:w-[232px] shrink-0 flex flex-col border-b xl:border-b-0 xl:border-r xl:min-h-0"
          style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder }}
        >
          <div className="p-3 flex xl:flex-col items-center xl:items-stretch gap-2 xl:flex-1 xl:overflow-y-auto">
            {canManageKb && (
              <button
                type="button"
                onClick={openUploadInCurrentFolder}
                className="h-[36px] xl:h-[38px] px-3.5 rounded-xl text-[13px] font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer text-white shadow-sm hover:opacity-95 shrink-0 xl:w-full whitespace-nowrap"
                style={{ backgroundColor: T.primary }}
              >
                <Plus className="w-4 h-4" />
                <span>Tải tài liệu</span>
              </button>
            )}

            <nav className="flex xl:flex-col items-center xl:items-stretch gap-0.5 overflow-x-auto xl:overflow-visible flex-1 min-w-0">
              {/* Root Drive */}
              <button
                type="button"
                onClick={goToDriveRoot}
                className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl text-[13px] cursor-pointer whitespace-nowrap shrink-0 xl:w-full"
                style={{
                  backgroundColor: viewMode === 'DRIVE' && !currentDomain ? T.primaryLight : 'transparent',
                  color: viewMode === 'DRIVE' && !currentDomain ? T.primary : T.text,
                  fontWeight: viewMode === 'DRIVE' && !currentDomain ? 700 : 600,
                }}
              >
                <span className="inline-flex items-center gap-2">
                  <HardDrive className="w-4 h-4 shrink-0" />
                  Kho tri thức
                </span>
              </button>

              {/* Expandable 2-Level Folder Tree (Desktop) */}
              <div className="hidden xl:block pl-2 space-y-0.5">
                {activeDomains
                  .filter((dom) => countDocsInDomain(dom.code) > 0 || countSubfoldersInDomain(dom.id) > 0)
                  .map((dom) => {
                    const isDomActive = viewMode === 'DRIVE' && currentDomainCode === dom.code && !currentTopic
                    const subTopics = activeTopics.filter((t) => t.domain_id === dom.id && !t.parent_id)
                    const isOpen = Boolean(treeExpanded[dom.code] || currentDomainCode === dom.code)
                    return (
                      <div key={dom.code}>
                        <div className="flex items-center gap-0.5">
                          {subTopics.length > 0 ? (
                            <button
                              type="button"
                              onClick={() => setTreeExpanded((p) => ({ ...p, [dom.code]: !isOpen }))}
                              className="p-1 rounded hover:bg-black/5 cursor-pointer shrink-0"
                              style={{ color: T.textMuted }}
                            >
                              <ChevronRight className={`w-3 h-3 transition ${isOpen ? 'rotate-90' : ''}`} />
                            </button>
                          ) : (
                            <span className="w-5 shrink-0" />
                          )}
                          <button
                            type="button"
                            onClick={() => enterDomain(dom.code)}
                            className="flex-1 min-w-0 flex items-center justify-between gap-1.5 px-2 py-1.5 rounded-lg text-[12.5px] cursor-pointer"
                            style={{
                              backgroundColor: isDomActive ? T.primaryLight : 'transparent',
                              color: isDomActive ? T.primary : T.text,
                              fontWeight: isDomActive ? 700 : 500,
                            }}
                          >
                            <span className="inline-flex items-center gap-1.5 min-w-0">
                              {isOpen ? (
                                <FolderOpen className="w-3.5 h-3.5 shrink-0" style={{ color: isDomActive ? T.primary : T.textMuted }} />
                              ) : (
                                <Folder className="w-3.5 h-3.5 shrink-0" style={{ color: T.textMuted }} />
                              )}
                              <span className="truncate">{shortDomain(dom)}</span>
                            </span>
                            <span className="text-[10.5px] tabular-nums opacity-65">{countDocsInDomain(dom.code)}</span>
                          </button>
                        </div>

                        {isOpen && subTopics.length > 0 && (
                          <div className="pl-6 mt-0.5 space-y-0.5">
                            {subTopics.map((top) => {
                              const isTopActive = viewMode === 'DRIVE' && currentTopic?.id === top.id
                              return (
                                <button
                                  key={top.id}
                                  type="button"
                                  onClick={() => enterTopic(top, dom.code)}
                                  className="w-full flex items-center justify-between gap-1.5 px-2 py-1 rounded-lg text-[12px] cursor-pointer text-left"
                                  style={{
                                    backgroundColor: isTopActive ? T.primaryLight : 'transparent',
                                    color: isTopActive ? T.primary : T.textSecondary,
                                    fontWeight: isTopActive ? 700 : 400,
                                  }}
                                >
                                  <span className="inline-flex items-center gap-1.5 min-w-0">
                                    <Folder className="w-3 h-3 shrink-0 opacity-70" />
                                    <span className="truncate">{top.name}</span>
                                  </span>
                                  <span className="text-[10px] tabular-nums opacity-60">{countDocsInTopic(top.id)}</span>
                                </button>
                              )
                            })}
                          </div>
                        )}
                      </div>
                    )
                  })}
              </div>

              {/* Flat All Files shortcut */}
              <button
                type="button"
                onClick={() => { setViewMode('ALL_FILES'); setPage(1) }}
                className="flex items-center justify-between gap-2 px-3 py-1.5 mt-1 rounded-xl text-[13px] cursor-pointer whitespace-nowrap shrink-0 xl:w-full"
                style={{
                  backgroundColor: viewMode === 'ALL_FILES' ? T.primaryLight : 'transparent',
                  color: viewMode === 'ALL_FILES' ? T.primary : T.textSecondary,
                  fontWeight: viewMode === 'ALL_FILES' ? 700 : 500,
                }}
              >
                <span className="inline-flex items-center gap-2">
                  <FileText className="w-4 h-4 shrink-0" />
                  Tất cả tệp
                </span>
                <span className="text-[11px] tabular-nums opacity-70">{docs.length}</span>
              </button>

              {canManageKb && (
                <>
                  <div className="hidden xl:block my-2 border-t" style={{ borderColor: T.cardBorder }} />
                  <button
                    type="button"
                    onClick={() => setViewMode('TAXONOMY')}
                    className="flex items-center gap-2 px-3 py-1.5 rounded-xl text-[13px] cursor-pointer whitespace-nowrap shrink-0 xl:w-full"
                    style={{
                      backgroundColor: viewMode === 'TAXONOMY' ? T.primaryLight : 'transparent',
                      color: viewMode === 'TAXONOMY' ? T.primary : T.textMuted,
                      fontWeight: viewMode === 'TAXONOMY' ? 700 : 500,
                    }}
                  >
                    <Settings2 className="w-4 h-4 shrink-0" />
                    Danh mục
                  </button>
                  <button
                    type="button"
                    onClick={() => setViewMode('CONSUMERS')}
                    className="flex items-center justify-between gap-2 px-3 py-1.5 rounded-xl text-[13px] cursor-pointer whitespace-nowrap shrink-0 xl:w-full"
                    style={{
                      backgroundColor: viewMode === 'CONSUMERS' ? T.primaryLight : 'transparent',
                      color: viewMode === 'CONSUMERS' ? T.primary : T.textMuted,
                      fontWeight: viewMode === 'CONSUMERS' ? 700 : 500,
                    }}
                  >
                    <span className="inline-flex items-center gap-2">
                      <Plug className="w-4 h-4 shrink-0" />
                      Ứng dụng kết nối
                    </span>
                    <span className="text-[11px] tabular-nums opacity-70">{consumers.length}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setViewMode('AUDIT')}
                    className="flex items-center gap-2 px-3 py-1.5 rounded-xl text-[13px] cursor-pointer whitespace-nowrap shrink-0 xl:w-full"
                    style={{
                      backgroundColor: viewMode === 'AUDIT' ? T.primaryLight : 'transparent',
                      color: viewMode === 'AUDIT' ? T.primary : T.textMuted,
                      fontWeight: viewMode === 'AUDIT' ? 700 : 500,
                    }}
                  >
                    <History className="w-4 h-4 shrink-0" />
                    Nhật ký
                  </button>
                </>
              )}
            </nav>
          </div>

          <div className="hidden xl:flex items-center justify-between px-4 py-2.5 border-t text-[11.5px]" style={{ borderColor: T.cardBorder, color: T.textMuted }}>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: connected ? '#16A34A' : '#DC2626' }} />
              {connected ? 'Sẵn sàng' : 'Ngoại tuyến'}
            </span>
            <span className="tabular-nums font-semibold">{docs.length} tệp</span>
          </div>
        </aside>

        {/* RIGHT PANEL */}
        <section className="flex-1 min-w-0 flex flex-col overflow-hidden">
          {/* GOOGLE DRIVE BREADCRUMB + SEARCH + FILTER + "+ THƯ MỤC" */}
          <div className="px-4 sm:px-5 py-3 border-b space-y-2 shrink-0" style={{ borderColor: T.cardBorder }}>
            <div className="flex flex-wrap items-center justify-between gap-2.5">
              {/* Breadcrumb Trail */}
              <div className="flex items-center gap-1 min-w-0 flex-wrap text-[14px]">
                {viewMode === 'TAXONOMY' ? (
                  <span className="font-bold" style={{ color: T.textHeading }}>Quản lý danh mục</span>
                ) : viewMode === 'CONSUMERS' ? (
                  <span className="font-bold" style={{ color: T.textHeading }}>Ứng dụng kết nối ({consumers.length})</span>
                ) : viewMode === 'AUDIT' ? (
                  <span className="font-bold" style={{ color: T.textHeading }}>Nhật ký hoạt động</span>
                ) : viewMode === 'ALL_FILES' ? (
                  <span className="font-bold" style={{ color: T.textHeading }}>
                    Tất cả tệp <span className="text-[12px] font-semibold opacity-60">({visibleFiles.length})</span>
                  </span>
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={goToDriveRoot}
                      className="px-1.5 py-0.5 rounded-lg hover:bg-black/5 cursor-pointer transition"
                      style={{
                        color: !currentDomain ? T.textHeading : T.textMuted,
                        fontWeight: !currentDomain ? 700 : 500,
                      }}
                    >
                      Kho tri thức
                    </button>
                    {currentDomain && (
                      <>
                        <ChevronRight className="w-4 h-4 shrink-0" style={{ color: T.textLight }} />
                        <button
                          type="button"
                          onClick={() => enterDomain(currentDomain.code)}
                          className="px-1.5 py-0.5 rounded-lg hover:bg-black/5 cursor-pointer transition truncate max-w-[180px]"
                          style={{
                            color: !currentTopic ? T.textHeading : T.textMuted,
                            fontWeight: !currentTopic ? 700 : 500,
                          }}
                        >
                          {shortDomain(currentDomain)}
                        </button>
                      </>
                    )}
                    {topicPath.map((tp, idx) => {
                      const isLast = idx === topicPath.length - 1
                      return (
                        <React.Fragment key={tp.id}>
                          <ChevronRight className="w-4 h-4 shrink-0" style={{ color: T.textLight }} />
                          <button
                            type="button"
                            onClick={() => setTopicPath(topicPath.slice(0, idx + 1))}
                            className="px-1.5 py-0.5 rounded-lg hover:bg-black/5 cursor-pointer transition truncate max-w-[220px]"
                            style={{
                              color: isLast ? T.textHeading : T.textMuted,
                              fontWeight: isLast ? 700 : 500,
                            }}
                          >
                            {tp.name}
                          </button>
                        </React.Fragment>
                      )
                    })}
                  </>
                )}
              </div>

              {(viewMode === 'DRIVE' || viewMode === 'ALL_FILES') && (
                <div className="flex items-center gap-2">
                  <div className="relative w-[180px] sm:w-[220px]">
                    <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2" style={{ color: T.textLight }} />
                    <input
                      value={q}
                      onChange={(e) => { setQ(e.target.value); setPage(1) }}
                      placeholder="Tìm văn bản..."
                      className="w-full h-[34px] pl-8 pr-3 rounded-xl border text-[12.5px] outline-none"
                      style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.text }}
                    />
                  </div>

                  {/* Filter Popover */}
                  <div className="relative" ref={filterBoxRef}>
                    <button
                      type="button"
                      onClick={() => setShowFilters((v) => !v)}
                      className="h-[34px] px-2.5 rounded-xl border text-[12px] font-semibold inline-flex items-center gap-1.5 cursor-pointer"
                      style={{
                        backgroundColor: activeFilterChips.length > 0 ? T.primaryLight : T.subtleBg,
                        borderColor: activeFilterChips.length > 0 ? T.primary : T.cardBorder,
                        color: activeFilterChips.length > 0 ? T.primary : T.textSecondary,
                      }}
                    >
                      <SlidersHorizontal className="w-3.5 h-3.5" />
                      <span className="hidden sm:inline">Bộ lọc</span>
                      {activeFilterChips.length > 0 && <span>({activeFilterChips.length})</span>}
                    </button>

                    {showFilters && (
                      <div
                        className="absolute right-0 mt-1.5 z-40 w-[330px] rounded-2xl border p-4 shadow-2xl space-y-3"
                        style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
                      >
                        <div className="grid grid-cols-2 gap-2.5">
                          <div>
                            <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Đơn vị</label>
                            <VabSelect
                              value={unitFilter}
                              onChange={(v) => { setUnitFilter(v); setPage(1) }}
                              options={[
                                { value: 'ALL', label: 'Tất cả' },
                                ...taxonomy.organization_units.map((u) => ({ value: u.code, label: shortUnit(u) })),
                              ]}
                              size="sm"
                            />
                          </div>
                          <div>
                            <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Độ mật</label>
                            <VabSelect
                              value={secFilter}
                              onChange={(v) => { setSecFilter(v); setPage(1) }}
                              options={[
                                { value: 'ALL', label: 'Tất cả' },
                                ...taxonomy.security_classifications.map((s) => ({ value: s.code, label: SEC_SHORT[s.code] || s.name })),
                              ]}
                              size="sm"
                            />
                          </div>
                          <div>
                            <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Loại văn bản</label>
                            <VabSelect
                              value={docTypeFilter}
                              onChange={(v) => { setDocTypeFilter(v); setPage(1) }}
                              options={[
                                { value: 'ALL', label: 'Tất cả' },
                                ...taxonomy.document_types.map((t) => ({ value: t.code, label: t.name })),
                              ]}
                              size="sm"
                            />
                          </div>
                          <div>
                            <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Loại tri thức</label>
                            <VabSelect
                              value={knowledgeTypeFilter}
                              onChange={(v) => { setKnowledgeTypeFilter(v); setPage(1) }}
                              options={[
                                { value: 'ALL', label: 'Tất cả' },
                                ...taxonomy.knowledge_types.map((t) => ({ value: t.code, label: t.name })),
                              ]}
                              size="sm"
                            />
                          </div>
                        </div>

                        <div>
                          <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Phạm vi áp dụng</label>
                          <VabSelect
                            value={scopeFilter}
                            onChange={(v) => { setScopeFilter(v); setPage(1) }}
                            options={[
                              { value: 'ALL', label: 'Tất cả' },
                              ...taxonomy.applicability_scopes.map((s) => ({ value: s.code, label: shortScope(s) })),
                            ]}
                            size="sm"
                          />
                        </div>

                        {activeFilterChips.length > 0 && (
                          <button
                            type="button"
                            onClick={() => {
                              setUnitFilter('ALL')
                              setDocTypeFilter('ALL')
                              setKnowledgeTypeFilter('ALL')
                              setScopeFilter('ALL')
                              setSecFilter('ALL')
                              setPage(1)
                            }}
                            className="w-full py-1.5 rounded-xl text-[12px] font-semibold cursor-pointer"
                            style={{ backgroundColor: T.subtleBg, color: T.primary }}
                          >
                            Xóa bộ lọc
                          </button>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Quick "+ Thư mục" button like Google Drive */}
                  {canManageKb && viewMode === 'DRIVE' && (
                    <button
                      type="button"
                      onClick={() => setShowFolderModal(true)}
                      className="h-[34px] px-2.5 rounded-xl border text-[12px] font-semibold inline-flex items-center gap-1.5 cursor-pointer hover:opacity-85"
                      style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.text }}
                      title={currentDomain ? 'Tạo thư mục con tại đây' : 'Tạo thư mục lớn mới'}
                    >
                      <FolderPlus className="w-3.5 h-3.5" style={{ color: T.primary }} />
                      <span className="hidden md:inline">Thư mục</span>
                    </button>
                  )}
                </div>
              )}
            </div>

            {activeFilterChips.length > 0 && (viewMode === 'DRIVE' || viewMode === 'ALL_FILES') && (
              <div className="flex flex-wrap items-center gap-1.5">
                {activeFilterChips.map((chip) => (
                  <span key={chip.key} className="inline-flex items-center gap-1 text-[11.5px] font-semibold px-2.5 py-0.5 rounded-full" style={{ backgroundColor: T.primaryLight, color: T.primary }}>
                    {chip.label}
                    <button type="button" onClick={chip.clear} className="cursor-pointer hover:opacity-70"><X className="w-3 h-3" /></button>
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* BODY */}
          {viewMode === 'TAXONOMY' ? (
            <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
              <div className="flex flex-wrap gap-1.5">
                {TAXONOMY_TABS.map((tab) => {
                  const active = taxTab === tab.key
                  return (
                    <button
                      key={tab.key}
                      type="button"
                      onClick={() => setTaxTab(tab.key)}
                      className="px-3 py-1.5 rounded-xl text-[12.5px] font-semibold border cursor-pointer"
                      style={{
                        backgroundColor: active ? T.primary : T.subtleBg,
                        borderColor: active ? T.primary : T.cardBorder,
                        color: active ? '#fff' : T.textSecondary,
                      }}
                    >
                      {tab.label}
                    </button>
                  )
                })}
              </div>

              <form onSubmit={handleCreateTaxonomy} className="flex flex-wrap gap-2 items-center">
                <input
                  value={taxNewCode}
                  onChange={(e) => setTaxNewCode(e.target.value)}
                  placeholder="Mã (VD: DOM_TREASURY)"
                  className="h-[34px] w-[170px] px-3 rounded-xl border text-[12.5px]"
                  style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.text }}
                />
                <input
                  value={taxNewName}
                  onChange={(e) => setTaxNewName(e.target.value)}
                  placeholder="Tên hiển thị..."
                  className="h-[34px] flex-1 min-w-[180px] px-3 rounded-xl border text-[12.5px]"
                  style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.text }}
                />
                {taxTab === 'business_topics' && (
                  <div className="w-[155px]">
                    <VabSelect
                      value={String(taxNewDomainId || taxonomy.business_domains[0]?.id || '')}
                      onChange={setTaxNewDomainId}
                      options={taxonomy.business_domains.map((d) => ({ value: String(d.id), label: shortDomain(d) }))}
                      size="sm"
                    />
                  </div>
                )}
                <button type="submit" disabled={taxSaving} className="h-[34px] px-4 rounded-xl text-[12.5px] font-bold text-white cursor-pointer disabled:opacity-50" style={{ backgroundColor: T.primary }}>
                  + Thêm
                </button>
              </form>

              <div className="rounded-xl border overflow-hidden" style={{ borderColor: T.cardBorder }}>
                <table className="w-full text-left border-collapse text-[12.5px]">
                  <thead>
                    <tr style={{ backgroundColor: T.subtleBg, borderBottom: `1px solid ${T.cardBorder}`, color: T.textMuted }}>
                      <th className="py-2.5 px-4 font-semibold">Tên</th>
                      <th className="py-2.5 px-4 font-semibold">Mã</th>
                      <th className="py-2.5 px-4 text-right font-semibold">Trạng thái</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(taxonomy[taxTab] || []).map((item) => (
                      <tr key={item.id} style={{ borderBottom: `1px solid ${T.divider}` }}>
                        <td className="py-2.5 px-4 font-semibold" style={{ color: T.textHeading }}>{item.name}</td>
                        <td className="py-2.5 px-4 font-mono text-[11.5px]" style={{ color: T.textMuted }}>{item.code}</td>
                        <td className="py-2.5 px-4 text-right">
                          <button
                            type="button"
                            onClick={() => handleToggleTaxonomy(item)}
                            className="text-[11.5px] font-semibold px-2.5 py-1 rounded-full cursor-pointer"
                            style={{
                              backgroundColor: item.status === 'ACTIVE' ? T.successBg : T.subtleBg,
                              color: item.status === 'ACTIVE' ? T.successDark : T.textMuted,
                            }}
                          >
                            {item.status === 'ACTIVE' ? 'Đang dùng' : 'Đã tắt'}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : viewMode === 'CONSUMERS' ? (
            <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
              {/* Register new connected enterprise app */}
              <form
                onSubmit={handleCreateConsumer}
                className="rounded-xl border p-4 grid grid-cols-1 md:grid-cols-12 gap-2.5 items-end"
                style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder }}
              >
                <div className="md:col-span-2">
                  <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Mã ứng dụng</label>
                  <input
                    value={newAppId}
                    onChange={(e) => setNewAppId(e.target.value)}
                    placeholder="hr_bot"
                    className="w-full h-[34px] px-2.5 rounded-lg border text-[12.5px] font-mono outline-none"
                    style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.text }}
                  />
                </div>
                <div className="md:col-span-3">
                  <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Tên ứng dụng</label>
                  <input
                    value={newAppName}
                    onChange={(e) => setNewAppName(e.target.value)}
                    placeholder="Trợ lý Nhân sự & Đào tạo"
                    className="w-full h-[34px] px-2.5 rounded-lg border text-[12.5px] outline-none"
                    style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.text }}
                  />
                </div>
                <div className="md:col-span-3">
                  <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Mô tả ngắn</label>
                  <input
                    value={newAppDesc}
                    onChange={(e) => setNewAppDesc(e.target.value)}
                    placeholder="Tra cứu nội quy, đào tạo..."
                    className="w-full h-[34px] px-2.5 rounded-lg border text-[12.5px] outline-none"
                    style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.text }}
                  />
                </div>
                <div className="md:col-span-2">
                  <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Độ mật tối đa</label>
                  <VabSelect
                    value={newAppMaxSec}
                    onChange={setNewAppMaxSec}
                    options={[
                      { value: 'PUBLIC', label: 'Công khai' },
                      { value: 'INTERNAL', label: 'Nội bộ' },
                      { value: 'RESTRICTED', label: 'Hạn chế' },
                      { value: 'CONFIDENTIAL', label: 'Mật' },
                    ]}
                    size="sm"
                  />
                </div>
                <div className="md:col-span-2 flex items-center justify-between gap-2">
                  <label className="inline-flex items-center gap-1.5 text-[11.5px] cursor-pointer" style={{ color: T.textSecondary }}>
                    <input
                      type="checkbox"
                      checked={newAppCanWrite}
                      onChange={(e) => setNewAppCanWrite(e.target.checked)}
                    />
                    Quyền ghi
                  </label>
                  <button
                    type="submit"
                    disabled={savingApp || !newAppId.trim() || !newAppName.trim()}
                    className="h-[34px] px-3 rounded-lg text-[12px] font-bold text-white cursor-pointer disabled:opacity-45 whitespace-nowrap"
                    style={{ backgroundColor: T.primary }}
                  >
                    + Thêm
                  </button>
                </div>
              </form>

              {consumersLoading ? (
                <div className="py-12 text-center text-[13px]" style={{ color: T.textMuted }}>Đang tải...</div>
              ) : (
                <div className="rounded-xl border overflow-hidden" style={{ borderColor: T.cardBorder }}>
                  <table className="w-full text-left border-collapse text-[12.5px]">
                    <thead>
                      <tr style={{ backgroundColor: T.subtleBg, borderBottom: `1px solid ${T.cardBorder}`, color: T.textMuted }}>
                        <th className="py-2.5 px-4 font-semibold">Ứng dụng</th>
                        <th className="py-2.5 px-4 font-semibold">Phạm vi lĩnh vực</th>
                        <th className="py-2.5 px-4 font-semibold">Độ mật tối đa</th>
                        <th className="py-2.5 px-4 font-semibold">Quyền</th>
                        <th className="py-2.5 px-4 font-semibold text-right">Trạng thái</th>
                      </tr>
                    </thead>
                    <tbody>
                      {consumers.map((app) => (
                        <tr key={app.app_id} style={{ borderBottom: `1px solid ${T.divider}` }}>
                          <td className="py-3 px-4">
                            <div className="font-semibold" style={{ color: T.textHeading }}>{app.name}</div>
                            <div className="text-[11.5px] mt-0.5 flex items-center gap-2" style={{ color: T.textMuted }}>
                              <span className="font-mono">{app.app_id}</span>
                              {app.description && <span className="truncate max-w-[260px]">· {app.description}</span>}
                            </div>
                          </td>
                          <td className="py-3 px-4 text-[12px]" style={{ color: T.textSecondary }}>
                            {app.allowed_domains?.includes('ALL')
                              ? 'Toàn bộ lĩnh vực'
                              : (app.allowed_domains || []).map((c) => DOMAIN_SHORT[c] || c).join(', ')}
                          </td>
                          <td className="py-3 px-4">
                            <SecurityPill code={app.max_security_code} />
                          </td>
                          <td className="py-3 px-4 text-[12px]" style={{ color: T.textSecondary }}>
                            {app.can_write ? 'Đọc & Quản trị' : 'Chỉ đọc'}
                          </td>
                          <td className="py-3 px-4 text-right">
                            <button
                              type="button"
                              onClick={() => handleToggleConsumerStatus(app)}
                              className="text-[11.5px] font-semibold px-2.5 py-1 rounded-full cursor-pointer"
                              style={{
                                backgroundColor: app.status === 'ACTIVE' ? T.successBg : T.errorBg,
                                color: app.status === 'ACTIVE' ? T.successDark : T.errorDark,
                              }}
                            >
                              {app.status === 'ACTIVE' ? 'Đang kết nối' : 'Tạm khóa'}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ) : viewMode === 'AUDIT' ? (
            <div className="flex-1 overflow-y-auto p-4 sm:p-5">
              {auditLoading ? (
                <div className="py-12 text-center text-[13px]" style={{ color: T.textMuted }}>Đang tải...</div>
              ) : (
                <div className="rounded-xl border overflow-hidden" style={{ borderColor: T.cardBorder }}>
                  <table className="w-full text-left border-collapse text-[12.5px]">
                    <thead>
                      <tr style={{ backgroundColor: T.subtleBg, borderBottom: `1px solid ${T.cardBorder}`, color: T.textMuted }}>
                        <th className="py-2.5 px-4 font-semibold">Thời gian</th>
                        <th className="py-2.5 px-4 font-semibold">Ứng dụng</th>
                        <th className="py-2.5 px-4 font-semibold">Người dùng</th>
                        <th className="py-2.5 px-4 font-semibold">Hành động</th>
                        <th className="py-2.5 px-4 font-semibold">Chi tiết</th>
                      </tr>
                    </thead>
                    <tbody>
                      {auditLogs.map((log) => (
                        <tr key={log.id} style={{ borderBottom: `1px solid ${T.divider}` }}>
                          <td className="py-2.5 px-4 whitespace-nowrap tabular-nums text-[12px]" style={{ color: T.textMuted }}>
                            {log.created_at ? new Date(log.created_at).toLocaleString('vi-VN') : '—'}
                          </td>
                          <td className="py-2.5 px-4 font-mono text-[11.5px]" style={{ color: T.textSecondary }}>
                            {log.consumer_app_id || 'vietabank_c360'}
                          </td>
                          <td className="py-2.5 px-4 font-semibold" style={{ color: T.text }}>{log.username}</td>
                          <td className="py-2.5 px-4" style={{ color: T.primary }}>{ACTION_LABELS[log.action_type] || log.action_type}</td>
                          <td className="py-2.5 px-4 truncate max-w-[260px]" style={{ color: T.textSecondary }}>
                            {log.query_text || log.detail_json?.doc_code || log.comment || `#${log.doc_id || '—'}`}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ) : (
            <>
              {/* GOOGLE DRIVE UNIFIED LIST: FOLDERS FIRST -> FILES BELOW */}
              <div className="flex-1 overflow-auto">
                {loading ? (
                  <div className="py-16 text-center text-[13px]" style={{ color: T.textMuted }}>Đang tải...</div>
                ) : pagedRows.length === 0 ? (
                  <div className="py-16 text-center space-y-2">
                    <Folder className="w-8 h-8 mx-auto opacity-30" style={{ color: T.textMuted }} />
                    <div className="text-[13px] font-medium" style={{ color: T.textMuted }}>Thư mục này chưa có tệp nào.</div>
                  </div>
                ) : (
                  <table className="w-full text-left border-collapse">
                    <thead className="sticky top-0 z-10" style={{ backgroundColor: T.subtleBg, borderBottom: `1px solid ${T.cardBorder}` }}>
                      <tr className="text-[11px] font-bold uppercase tracking-wider" style={{ color: T.textMuted }}>
                        <th className="py-2.5 pl-5 pr-3">Tên</th>
                        <th className="py-2.5 px-3 hidden md:table-cell w-[170px]">Đơn vị · Phạm vi</th>
                        <th className="py-2.5 px-3 w-[105px]">Độ mật</th>
                        <th className="py-2.5 px-3 hidden sm:table-cell w-[82px]">Bản</th>
                        <th className="py-2.5 pl-2 pr-4 w-12" />
                      </tr>
                    </thead>
                    <tbody>
                      {pagedRows.map((row) => {
                        if (row.rowType === 'FOLDER') {
                          const f = row.data
                          return (
                            <tr
                              key={row.key}
                              onClick={() => openFolderRow(f)}
                              className="cursor-pointer transition hover:bg-black/[0.03]"
                              style={{ borderBottom: `1px solid ${T.divider}` }}
                            >
                              <td className="py-2.5 pl-5 pr-3">
                                <div className="flex items-center gap-2.5 min-w-0">
                                  <span
                                    className="w-7 h-7 rounded-lg inline-flex items-center justify-center shrink-0"
                                    style={{ backgroundColor: T.primaryLight, color: T.primary }}
                                  >
                                    <Folder className="w-4 h-4" />
                                  </span>
                                  <div className="min-w-0">
                                    <div className="text-[13px] font-semibold truncate" style={{ color: T.textHeading }}>
                                      {f.name}
                                    </div>
                                    <div className="text-[11px]" style={{ color: T.textMuted }}>
                                      {f.subCount > 0 ? `${f.subCount} thư mục · ` : ''}{f.fileCount} văn bản
                                    </div>
                                  </div>
                                </div>
                              </td>
                              <td className="py-2.5 px-3 hidden md:table-cell text-[12px]" style={{ color: T.textLight }}>
                                {f.kind === 'DOMAIN' ? 'Lĩnh vực' : 'Chủ đề'}
                              </td>
                              <td className="py-2.5 px-3 text-[12px]" style={{ color: T.textLight }}>—</td>
                              <td className="py-2.5 px-3 hidden sm:table-cell text-[12px]" style={{ color: T.textLight }}>—</td>
                              <td className="py-2.5 pl-2 pr-4 text-right">
                                <ChevronRight className="w-4 h-4 inline-block" style={{ color: T.textLight }} />
                              </td>
                            </tr>
                          )
                        }

                        const doc = row.data
                        const fb = fileBadgeMeta(doc.file_format, doc.file_name)
                        const st = STATUS_META[doc.status] || STATUS_META.ACTIVE
                        const owner = (doc.units || []).find((u) => u.relationship_type === 'OWNER_UNIT') || (doc.units || [])[0]
                        const primaryScope = (doc.applicability_scopes || [])[0]
                        return (
                          <tr
                            key={row.key}
                            onClick={() => openOriginalFile(doc)}
                            className="cursor-pointer transition hover:bg-black/[0.025]"
                            style={{ borderBottom: `1px solid ${T.divider}` }}
                          >
                            <td className="py-2.5 pl-5 pr-3 max-w-[430px]">
                              <div className="flex items-center gap-2.5 min-w-0">
                                <span className="text-[10px] font-extrabold px-1.5 py-0.5 rounded shrink-0" style={{ backgroundColor: fb.bg, color: fb.color }}>
                                  {fb.label}
                                </span>
                                <div className="min-w-0">
                                  <div className="text-[13px] font-semibold truncate" style={{ color: T.textHeading }}>
                                    {doc.title}
                                  </div>
                                  <div className="text-[11px] truncate" style={{ color: T.textMuted }}>
                                    {doc.doc_code}{doc.document_type_name ? ` · ${doc.document_type_name}` : ''} · {doc.page_count || 1} tr.
                                  </div>
                                </div>
                              </div>
                            </td>

                            <td className="py-2.5 px-3 hidden md:table-cell">
                              <div className="flex items-center gap-1.5 text-[11.5px] whitespace-nowrap">
                                <span className="font-semibold px-1.5 py-0.5 rounded" style={{ backgroundColor: T.subtleBg, color: T.text }}>
                                  {shortUnit(owner) || 'Toàn hàng'}
                                </span>
                                {primaryScope && (
                                  <span style={{ color: T.textMuted }}>· {shortScope(primaryScope)}</span>
                                )}
                              </div>
                            </td>

                            <td className="py-2.5 px-3">
                              <SecurityPill code={doc.security_code} />
                            </td>

                            <td className="py-2.5 px-3 hidden sm:table-cell whitespace-nowrap">
                              <span className="inline-flex items-center gap-1.5 text-[12px] font-semibold tabular-nums" style={{ color: T.text }} title={st.label}>
                                <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: st.dot }} />
                                v{doc.version_no || 1}
                              </span>
                            </td>

                            <td className="py-2.5 pl-2 pr-4 text-right">
                              <RowActionMenu
                                doc={doc}
                                canManageKb={canManageKb}
                                onOpenFile={openOriginalFile}
                                onPreviewInfo={openDetailDrawer}
                                onNewVersion={(d) => setVersionModal(d)}
                                onApprove={handleApproveDoc}
                                onDelete={(d) => setDeleteTarget(d)}
                              />
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                )}
              </div>

              {/* PAGINATION */}
              <div className="px-4 sm:px-5 py-2.5 border-t flex items-center justify-between gap-2 text-[12px] shrink-0" style={{ borderColor: T.cardBorder, color: T.textMuted }}>
                <div className="flex items-center gap-2">
                  <div className="w-[70px]">
                    <VabSelect
                      value={String(pageSize)}
                      onChange={(v) => { setPageSize(Number(v)); setPage(1) }}
                      options={[
                        { value: '10', label: '10' },
                        { value: '20', label: '20' },
                        { value: '50', label: '50' },
                      ]}
                      size="sm"
                    />
                  </div>
                  <span>/ {combinedRows.length} mục</span>
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={safePage <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="p-1.5 rounded-lg border disabled:opacity-35 cursor-pointer"
                    style={{ borderColor: T.cardBorder, color: T.text }}
                  >
                    <ChevronLeft className="w-3.5 h-3.5" />
                  </button>
                  <span className="px-2 font-semibold tabular-nums" style={{ color: T.text }}>
                    {safePage} / {totalPages}
                  </span>
                  <button
                    type="button"
                    disabled={safePage >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className="p-1.5 rounded-lg border disabled:opacity-35 cursor-pointer"
                    style={{ borderColor: T.cardBorder, color: T.text }}
                  >
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </>
          )}
        </section>

        <KbChatPanel
          open={chatOpen}
          onClose={() => setChatOpen(false)}
          currentFolderLabel={currentTopic ? currentTopic.name : currentDomain ? shortDomain(currentDomain) : ''}
          currentDomainCode={currentDomain?.code || null}
          currentTopicCode={currentTopic?.code || null}
          onOpenSourceDoc={onOpenSourceDoc}
        />
      </div>

      {/* CREATE FOLDER MODAL (Google Drive style) */}
      {showFolderModal && (
        <div className="fixed inset-0 z-50 bg-black/45 backdrop-blur-[2px] flex items-center justify-center p-4" onClick={() => setShowFolderModal(false)}>
          <div className="w-full max-w-[400px] rounded-2xl border shadow-2xl p-5 space-y-4" style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }} onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <h3 className="text-[15px] font-bold" style={{ color: T.textHeading }}>
                {currentTopic
                  ? `Tạo thư mục con trong "${currentTopic.name}"`
                  : currentDomain
                    ? `Tạo thư mục con trong "${shortDomain(currentDomain)}"`
                    : 'Tạo thư mục lớn mới'}
              </h3>
              <button type="button" onClick={() => setShowFolderModal(false)} className="p-1 rounded-lg cursor-pointer" style={{ color: T.textMuted }}>
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleCreateFolderHere} className="space-y-3 text-[13px]">
              <input
                autoFocus
                value={newFolderName}
                onChange={(e) => setNewFolderName(e.target.value)}
                placeholder="Nhập tên thư mục..."
                className="w-full h-[38px] px-3 rounded-xl border outline-none"
                style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.text }}
              />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowFolderModal(false)} className="px-4 py-2 rounded-xl border text-[12.5px] font-semibold cursor-pointer" style={{ borderColor: T.cardBorder, color: T.textSecondary }}>Hủy</button>
                <button type="submit" disabled={creatingFolder || !newFolderName.trim()} className="px-4 py-2 rounded-xl text-[12.5px] font-bold text-white cursor-pointer disabled:opacity-50" style={{ backgroundColor: T.primary }}>
                  {creatingFolder ? 'Đang tạo...' : 'Tạo thư mục'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* UPLOAD MODAL (Auto-targets current folder!) */}
      {showUploadModal && (
        <div className="fixed inset-0 z-50 bg-black/45 backdrop-blur-[2px] flex items-center justify-center p-4" onClick={() => setShowUploadModal(false)}>
          <div className="w-full max-w-[520px] max-h-[90vh] overflow-y-auto rounded-2xl border shadow-2xl p-5 space-y-4" style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }} onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <h3 className="text-[15.5px] font-bold" style={{ color: T.textHeading }}>Tải tài liệu mới</h3>
              <button type="button" onClick={() => setShowUploadModal(false)} className="p-1 rounded-lg cursor-pointer" style={{ color: T.textMuted }}>
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleUpload} className="space-y-3 text-[12.5px]">
              <label className="flex items-center justify-center gap-2 p-4 rounded-xl border-2 border-dashed cursor-pointer" style={{ borderColor: upFile ? T.primary : T.cardBorder, backgroundColor: T.subtleBg }}>
                <Upload className="w-4 h-4" style={{ color: T.primary }} />
                <span className="truncate" style={{ color: T.text }}>{upFile ? upFile.name : 'Chọn tệp PDF, Word hoặc Excel...'}</span>
                <input
                  type="file"
                  accept=".pdf,.docx,.xlsx,.xls,.txt"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null
                    setUpFile(f)
                    if (f && !upTitle) setUpTitle(f.name.replace(/\.[^.]+$/, ''))
                  }}
                />
              </label>

              <div>
                <label className="block font-semibold mb-1" style={{ color: T.text }}>Tiêu đề</label>
                <input value={upTitle} onChange={(e) => setUpTitle(e.target.value)} placeholder="Tên văn bản..." className="w-full h-[36px] px-3 rounded-xl border outline-none" style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.text }} />
              </div>

              <div>
                <label className="block font-semibold mb-1.5" style={{ color: T.text }}>Thư mục lớn (Lĩnh vực)</label>
                <CompactMultiChips items={activeDomains} selectedCodes={upDomains} onChange={setUpDomains} labelFn={shortDomain} />
              </div>

              {availableUploadTopics.length > 0 && (
                <div>
                  <label className="block font-semibold mb-1.5" style={{ color: T.text }}>Thư mục con (Chủ đề)</label>
                  <CompactMultiChips items={availableUploadTopics} selectedCodes={upTopics} onChange={setUpTopics} />
                </div>
              )}

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="block font-semibold mb-1" style={{ color: T.text }}>Đơn vị sở hữu</label>
                  <VabSelect value={upOwnerUnit} onChange={setUpOwnerUnit} options={taxonomy.organization_units.map((u) => ({ value: u.code, label: shortUnit(u) }))} />
                </div>
                <div>
                  <label className="block font-semibold mb-1" style={{ color: T.text }}>Độ mật</label>
                  <VabSelect value={upSec} onChange={setUpSec} options={taxonomy.security_classifications.map((s) => ({ value: s.code, label: SEC_SHORT[s.code] || s.name }))} />
                </div>
              </div>

              <button type="button" onClick={() => setShowUpAdvanced((v) => !v)} className="text-[12px] font-semibold inline-flex items-center gap-1 cursor-pointer" style={{ color: T.primary }}>
                <ChevronDown className={`w-3.5 h-3.5 transition ${showUpAdvanced ? 'rotate-180' : ''}`} />
                Tùy chọn mở rộng (loại, phạm vi, ngày hiệu lực)
              </button>

              {showUpAdvanced && (
                <div className="space-y-3 p-3 rounded-xl border" style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder }}>
                  <div className="grid grid-cols-2 gap-2.5">
                    <div>
                      <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Số hiệu</label>
                      <input value={upCode} onChange={(e) => setUpCode(e.target.value)} placeholder="Tự nhận diện" className="w-full h-[34px] px-2.5 rounded-lg border text-[12px]" style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.text }} />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Ngày hiệu lực</label>
                      <input type="date" value={upEffFrom} onChange={(e) => setUpEffFrom(e.target.value)} className="w-full h-[34px] px-2.5 rounded-lg border text-[12px]" style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.text }} />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Loại văn bản</label>
                      <VabSelect value={upDocType} onChange={setUpDocType} options={taxonomy.document_types.map((t) => ({ value: t.code, label: t.name }))} size="sm" />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Loại tri thức</label>
                      <VabSelect value={upKnowledgeType} onChange={setUpKnowledgeType} options={taxonomy.knowledge_types.map((t) => ({ value: t.code, label: t.name }))} size="sm" />
                    </div>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold mb-1.5" style={{ color: T.textMuted }}>Phạm vi áp dụng</label>
                    <CompactMultiChips items={taxonomy.applicability_scopes} selectedCodes={upScopes} onChange={setUpScopes} labelFn={shortScope} />
                  </div>
                </div>
              )}

              <div className="flex justify-end gap-2 pt-1">
                <button type="button" onClick={() => setShowUploadModal(false)} className="px-4 py-2 rounded-xl border font-semibold cursor-pointer" style={{ borderColor: T.cardBorder, color: T.textSecondary }}>Hủy</button>
                <button type="submit" disabled={upLoading} className="px-5 py-2 rounded-xl font-bold text-white cursor-pointer disabled:opacity-50" style={{ backgroundColor: T.primary }}>
                  {upLoading ? 'Đang tải...' : 'Tải lên'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* NEW VERSION MODAL */}
      {versionModal && (
        <div className="fixed inset-0 z-50 bg-black/45 backdrop-blur-[2px] flex items-center justify-center p-4" onClick={() => setVersionModal(null)}>
          <div className="w-full max-w-[440px] rounded-2xl border shadow-2xl p-5 space-y-4" style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }} onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <h3 className="text-[15px] font-bold" style={{ color: T.textHeading }}>Cập nhật bản mới · {versionModal.doc_code}</h3>
              <button type="button" onClick={() => setVersionModal(null)} className="p-1 rounded-lg cursor-pointer" style={{ color: T.textMuted }}><X className="w-4 h-4" /></button>
            </div>
            <form onSubmit={handleCreateVersion} className="space-y-3 text-[12.5px]">
              <label className="flex items-center justify-center gap-2 p-4 rounded-xl border-2 border-dashed cursor-pointer" style={{ borderColor: verFile ? T.primary : T.cardBorder, backgroundColor: T.subtleBg }}>
                <Upload className="w-4 h-4" style={{ color: T.primary }} />
                <span className="truncate" style={{ color: T.text }}>{verFile ? verFile.name : 'Chọn tệp phiên bản mới...'}</span>
                <input type="file" accept=".pdf,.docx,.xlsx,.xls,.txt" className="hidden" onChange={(e) => setVerFile(e.target.files?.[0] || null)} />
              </label>
              <div>
                <label className="block text-[11.5px] font-semibold mb-1" style={{ color: T.textMuted }}>Ngày hiệu lực (tùy chọn)</label>
                <input type="date" value={verEffFrom} onChange={(e) => setVerEffFrom(e.target.value)} className="w-full h-[34px] px-2.5 rounded-xl border" style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.text }} />
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setVersionModal(null)} className="px-4 py-2 rounded-xl border font-semibold cursor-pointer" style={{ borderColor: T.cardBorder, color: T.textSecondary }}>Hủy</button>
                <button type="submit" disabled={verLoading} className="px-4 py-2 rounded-xl font-bold text-white cursor-pointer disabled:opacity-50" style={{ backgroundColor: T.primary }}>
                  {verLoading ? 'Đang lưu...' : `Lên v${(versionModal.version_no || 1) + 1}`}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* 3-TAB DETAIL DRAWER */}
      {detailDoc && (
        <div className="fixed inset-0 z-50 bg-black/45 backdrop-blur-[2px] flex justify-end" onClick={() => setDetailDoc(null)}>
          <div className="w-full max-w-[460px] h-full flex flex-col border-l shadow-2xl" style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }} onClick={(e) => e.stopPropagation()}>
            <div className="p-4 border-b flex items-start justify-between gap-3" style={{ borderColor: T.cardBorder }}>
              <div className="min-w-0">
                <div className="text-[11px] font-mono font-bold" style={{ color: T.primary }}>{detailDoc.doc_code}</div>
                <h3 className="text-[14.5px] font-bold mt-0.5 line-clamp-2" style={{ color: T.textHeading }}>{detailDoc.title}</h3>
              </div>
              <button type="button" onClick={() => setDetailDoc(null)} className="p-1 rounded-lg cursor-pointer" style={{ color: T.textMuted }}><X className="w-4 h-4" /></button>
            </div>

            <div className="px-4 pt-3 flex gap-4 border-b" style={{ borderColor: T.cardBorder }}>
              {[
                { k: 'classify', l: 'Phân loại' },
                { k: 'versions', l: `Phiên bản (${detailVersions.length})` },
                { k: 'access', l: 'Quyền truy cập' },
              ].map((t) => (
                <button
                  key={t.k}
                  type="button"
                  onClick={() => setDetailTab(t.k)}
                  className="pb-2.5 text-[12.5px] font-bold border-b-2 cursor-pointer transition"
                  style={{
                    borderColor: detailTab === t.k ? T.primary : 'transparent',
                    color: detailTab === t.k ? T.primary : T.textMuted,
                  }}
                >
                  {t.l}
                </button>
              ))}
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-4 text-[12.5px]">
              {detailTab === 'classify' ? (
                <>
                  <div className="grid grid-cols-2 gap-2.5">
                    <div>
                      <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Loại văn bản</label>
                      <VabSelect value={editDocType} onChange={setEditDocType} options={taxonomy.document_types.map((t) => ({ value: t.code, label: t.name }))} size="sm" disabled={!canManageKb} />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Loại tri thức</label>
                      <VabSelect value={editKnowledgeType} onChange={setEditKnowledgeType} options={taxonomy.knowledge_types.map((t) => ({ value: t.code, label: t.name }))} size="sm" disabled={!canManageKb} />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Độ mật</label>
                      <VabSelect value={editSec} onChange={setEditSec} options={taxonomy.security_classifications.map((s) => ({ value: s.code, label: SEC_SHORT[s.code] || s.name }))} size="sm" disabled={!canManageKb} />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold mb-1" style={{ color: T.textMuted }}>Trạng thái</label>
                      <VabSelect value={editStatus} onChange={setEditStatus} options={Object.entries(STATUS_META).map(([k, v]) => ({ value: k, label: v.label }))} size="sm" disabled={!canManageKb} />
                    </div>
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold mb-1.5" style={{ color: T.textMuted }}>Thư mục lớn (Lĩnh vực)</label>
                    <CompactMultiChips items={activeDomains} selectedCodes={editDomains} onChange={canManageKb ? setEditDomains : () => {}} labelFn={shortDomain} />
                  </div>

                  {availableEditTopics.length > 0 && (
                    <div>
                      <label className="block text-[11px] font-semibold mb-1.5" style={{ color: T.textMuted }}>Thư mục con (Chủ đề)</label>
                      <CompactMultiChips items={availableEditTopics} selectedCodes={editTopics} onChange={canManageKb ? setEditTopics : () => {}} />
                    </div>
                  )}

                  <div>
                    <label className="block text-[11px] font-semibold mb-1.5" style={{ color: T.textMuted }}>Phạm vi áp dụng</label>
                    <CompactMultiChips items={taxonomy.applicability_scopes} selectedCodes={editScopes} onChange={canManageKb ? setEditScopes : () => {}} labelFn={shortScope} />
                  </div>

                  {canManageKb && (
                    <div className="flex items-center gap-2 pt-1">
                      <button type="button" disabled={savingMeta} onClick={handleSaveMetadata} className="px-4 py-2 rounded-xl font-bold text-white cursor-pointer disabled:opacity-50" style={{ backgroundColor: T.primary }}>
                        {savingMeta ? 'Đang lưu...' : 'Lưu thay đổi'}
                      </button>
                      {(detailDoc.status === 'IN_REVIEW' || detailDoc.status === 'DRAFT') && (
                        <button type="button" onClick={() => handleApproveDoc(detailDoc)} className="px-3.5 py-2 rounded-xl font-bold border cursor-pointer" style={{ backgroundColor: T.successBg, borderColor: T.successDark, color: T.successDark }}>
                          Phê duyệt
                        </button>
                      )}
                    </div>
                  )}
                </>
              ) : detailTab === 'versions' ? (
                <div className="space-y-2">
                  {detailVersions.map((v) => (
                    <div key={v.version_id} className="p-3 rounded-xl border flex items-center justify-between gap-2" style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder }}>
                      <div className="min-w-0">
                        <div className="font-bold truncate" style={{ color: T.textHeading }}>v{v.version_no} · {v.file_name}</div>
                        <div className="text-[11px] mt-0.5" style={{ color: T.textMuted }}>
                          {v.page_count} tr. · HL: {formatDateVN(v.effective_from)} · {STATUS_META[v.status]?.label || v.status}
                        </div>
                      </div>
                      <button type="button" onClick={() => openOriginalFile(detailDoc, v.version_id)} className="px-2.5 py-1 rounded-lg border text-[11.5px] font-semibold cursor-pointer shrink-0" style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.primary }}>
                        Mở
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="space-y-2.5">
                  {(detailDoc.access_rules || []).length === 0 ? (
                    <div className="text-[12px]" style={{ color: T.textMuted }}>Áp dụng theo đơn vị sở hữu mặc định.</div>
                  ) : (
                    detailDoc.access_rules.map((r) => (
                      <div key={r.rule_id} className="p-2.5 rounded-xl border flex items-center justify-between text-[12px]" style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder }}>
                        <span className="font-semibold" style={{ color: T.text }}>
                          {r.subject_type === 'ORG_UNIT' ? `Đơn vị ${UNIT_SHORT[r.subject_value] || r.subject_value}` : `${r.subject_type}: ${r.subject_value}`}
                        </span>
                        <span
                          className="text-[11px] font-bold px-2 py-0.5 rounded-full"
                          style={{
                            backgroundColor: r.effect === 'DENY' ? T.errorBg : T.successBg,
                            color: r.effect === 'DENY' ? T.errorDark : T.successDark,
                          }}
                        >
                          {r.effect === 'DENY' ? 'Chặn' : 'Cho phép'}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Xóa văn bản"
        message={deleteTarget ? `Xóa "${deleteTarget.doc_code} — ${deleteTarget.title}" cùng các phiên bản cũ?` : ''}
        confirmLabel="Xóa"
        danger
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
      </div>
    </div>
  )
}
