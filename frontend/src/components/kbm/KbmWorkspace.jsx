import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import {
  Building2,
  CheckSquare,
  ChevronDown,
  ChevronRight,
  Clock,
  Cpu,
  FileText,
  Folder,
  Home,
  LayoutGrid,
  List,
  ListChecks,
  MoreVertical,
  PanelLeft,
  Plug,
  Plus,
  Search,
  Send,
  Shield,
  Sparkles,
  Star,
  Trash2,
  Users,
} from 'lucide-react'
import DecisionRules from './DecisionRules'
import { kbmApi } from '../../lib/kbmApi'
import { fmtDate } from '../../lib/format'
import {
  BadgeAi,
  BadgePublish,
  SideBySideDiffView,
  UserAvatar,
  fileIconClass,
  fmtTime,
  getActiveVersion,
  getDisplayName,
  getDisplayVersion,
  getFolderAncestors,
  getLatestVersion,
  getSpaceName,
  roleLabel,
  stepLabel,
} from './kbmHelpers'
import { KbmDrawer, KbmModal, KbmQuickUploadPanel } from './KbmOverlays'
import { Modal } from '../OverlayPrimitives'
import { useRefresh } from '../../lib/refresh'
import './kbm.css'
import { Select } from '../VabSelect'

/**
 * Unified 3-Section Knowledge Hub Workspace:
 * - section="vault" ('Kho tri thức'): Collapsible 220px folder-tree sidebar + Home & Drive Explorer
 * - section="work"  ('Công việc'): Full-width horizontal tabs (Hàng đợi tài liệu, Tài liệu đã gửi duyệt, Kiểm duyệt)
 * - section="admin" ('Quản trị tri thức'): Full-width horizontal tabs (Quản lý kho & thành viên, Xử lý tài liệu, Nguồn kết nối, Nhật ký)
 */
export default function KbmWorkspace({
  section = 'vault',
  initialView = '',
  onInitialViewConsumed,
  onSwitchSection,
  onOpenSourceDoc,
  showToast = () => {},
}) {
  const [ws, setWs] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadErr, setLoadErr] = useState('')

  // Sub-view states per section
  const [vaultView, setVaultView] = useState('home') // 'home' | 'my-drive' | 'shared-bank' | 'dept' | 'shared-with-me' | 'starred' | 'recent' | 'trash'
  const [currentSpaceId, setCurrentSpaceId] = useState(null)
  const [currentFolderId, setCurrentFolderId] = useState(null)
  const [workView, setWorkView] = useState('queue') // 'queue' | 'submissions' | 'reviews'
  const [adminView, setAdminView] = useState('spaces') // 'spaces' | 'processing' | 'connectors' | 'audit'

  // Shell & Explorer UI state (auto-collapse secondary sidebar on <=1360px so laptop 1280px & mobile 390px never crush document names!)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(
    () => typeof window !== 'undefined' && window.innerWidth < 1360,
  )
  const [expandedTrees, setExpandedTrees] = useState(() => new Set())
  const [viewMode, setViewMode] = useState('list')
  const [search, setSearch] = useState('')
  const [filterSource, setFilterSource] = useState('ALL')
  const [filterFormat, setFilterFormat] = useState('ALL')
  const [filterAi, setFilterAi] = useState('ALL')
  const [selectedDocIds, setSelectedDocIds] = useState(() => new Set())

  // Queue / Reviews / Admin filters
  const [queueTab, setQueueTab] = useState('ALL')
  const [queueViewMode, setQueueViewMode] = useState('jobs')
  const [queueFilterSource, setQueueFilterSource] = useState('ALL')
  const [queueFilterSpace, setQueueFilterSpace] = useState('ALL')
  const [queueFilterTime, setQueueFilterTime] = useState('ALL')

  const [reviewTab, setReviewTab] = useState('PENDING')
  const [selectedReviewId, setSelectedReviewId] = useState(null)
  const [selectedReviewBatch, setSelectedReviewBatch] = useState(() => new Set())
  const [reviewReason, setReviewReason] = useState('')
  const [reviewDecision, setReviewDecision] = useState(null) // { reviewId, docName, versionNo, decision }
  const [decidingReview, setDecidingReview] = useState(false)

  const [adminSpaceId, setAdminSpaceId] = useState('shared_bank')
  const [addMemTarget, setAddMemTarget] = useState('')
  const [addMemRole, setAddMemRole] = useState('MEMBER')
  const [auditAction, setAuditAction] = useState('ALL')
  const [auditSearch, setAuditSearch] = useState('')

  // Overlays & Floating Quick Upload Panel
  const [dropdown, setDropdown] = useState(null)
  // Pressing the same button again closes its menu
  const toggleDropdown = (next) =>
    setDropdown((old) => (old && old.type === next.type && old.id === next.id ? null : next))
  const [drawer, setDrawer] = useState(null)
  const [modal, setModal] = useState(null)
  const [aiScope, setAiScope] = useState({ type: 'all', label: 'Tất cả tài liệu được phép truy cập' })
  const [aiMessages, setAiMessages] = useState([])
  const [quickPanelVisible, setQuickPanelVisible] = useState(false)
  const [quickPanelCollapsed, setQuickPanelCollapsed] = useState(false)
  const [quickPanelBatchId, setQuickPanelBatchId] = useState(null)
  const [uploadingState, setUploadingState] = useState(null)
  const [draggingOver, setDraggingOver] = useState(false)
  const dragDepthRef = useRef(0)

  const refresh = useCallback(async (silent = false) => {
    try {
      const data = await kbmApi.getWorkspace()
      setWs(data)
      setLoadErr('')
      setAddMemTarget((prev) => prev || (data.accounts?.[0] ? `user:${data.accounts[0].username}` : ''))
    } catch (err) {
      if (!silent) setLoadErr(err.message || 'Không thể tải dữ liệu Kho tri thức.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refresh(false)
  }, [refresh])
  useRefresh(refresh)

  // Apply deep-link subview when jumping across outer sections (e.g. Home -> Mở Kiểm duyệt)
  useEffect(() => {
    if (!initialView) return
    if (section === 'work' && ['queue', 'submissions', 'reviews'].includes(initialView)) {
      setWorkView(initialView)
    } else if (section === 'admin' && ['spaces', 'processing', 'connectors', 'audit'].includes(initialView)) {
      setAdminView(initialView)
    } else if (section === 'vault' && ['home', 'my-drive', 'shared-bank', 'shared-with-me', 'starred', 'recent', 'trash'].includes(initialView)) {
      setVaultView(initialView)
      setCurrentFolderId(null)
    }
    onInitialViewConsumed?.()
  }, [section, initialView, onInitialViewConsumed])

  // Smart background polling ONLY while queue jobs are QUEUED or PROCESSING
  const hasRunningJobs = useMemo(
    () => (ws?.queueJobs || []).some((j) => j.status === 'QUEUED' || j.status === 'PROCESSING'),
    [ws?.queueJobs],
  )
  useEffect(() => {
    if (!hasRunningJobs) return
    const timer = setInterval(() => {
      refresh(true)
    }, 1100)
    return () => clearInterval(timer)
  }, [hasRunningJobs, refresh])

  // Keep the open menu fully inside the window, whatever number of items it shows
  const dropdownRef = useRef(null)
  useLayoutEffect(() => {
    const el = dropdownRef.current
    if (!el || !dropdown) return
    const box = el.getBoundingClientRect()
    el.style.left = `${Math.max(8, Math.min(dropdown.x, window.innerWidth - box.width - 8))}px`
    const fits = dropdown.y + box.height <= window.innerHeight - 8
    const top = fits ? dropdown.y : dropdown.above - box.height
    el.style.top = `${Math.max(8, Math.min(top, window.innerHeight - box.height - 8))}px`
  }, [dropdown])

  // Escape & outside-click to dismiss dropdown / modal
  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') {
        if (modal) setModal(null)
        else if (dropdown) setDropdown(null)
      }
    }
    const onClick = () => {
      if (dropdown) setDropdown(null)
    }
    // The menu does not move with the list, so it must not stay open while the list scrolls away
    const onScroll = (e) => {
      if (!dropdown || dropdownRef.current?.contains(e.target)) return
      if (Math.abs(dropdown.button.getBoundingClientRect().top - dropdown.top) > 4) setDropdown(null)
    }
    window.addEventListener('keydown', onKey)
    window.addEventListener('click', onClick)
    window.addEventListener('scroll', onScroll, true)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.removeEventListener('click', onClick)
      window.removeEventListener('scroll', onScroll, true)
    }
  }, [modal, dropdown])

  useEffect(() => {
    const onResize = () => {
      if (window.innerWidth < 1024) setSidebarCollapsed(true)
    }
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])

  // Navigation helpers
  const goVault = (view, spaceId = null, folderId = null) => {
    setDropdown(null)
    setSelectedDocIds(new Set())
    if (typeof window !== 'undefined' && window.innerWidth < 1024) setSidebarCollapsed(true)
    if (section !== 'vault') {
      onSwitchSection?.('vault', view)
    }
    setVaultView(view)
    setCurrentSpaceId(spaceId)
    setCurrentFolderId(folderId)
  }

  const goWork = (sub) => {
    setDropdown(null)
    if (section !== 'work') {
      onSwitchSection?.('work', sub)
    } else {
      setWorkView(sub)
    }
  }

  const goAdmin = (sub) => {
    setDropdown(null)
    if (section !== 'admin') {
      onSwitchSection?.('admin', sub)
    } else {
      setAdminView(sub)
    }
  }

  const toggleTree = (key, e) => {
    e?.stopPropagation()
    setExpandedTrees((prev) => {
      const next = new Set(prev)
      if (next.has(key)) next.delete(key)
      else next.add(key)
      return next
    })
  }

  // Upload runner with REAL transfer % progress
  const handleUploadEntries = async (entries, targetSpaceId, targetFolderId, opts = {}) => {
    setQuickPanelVisible(true)
    setQuickPanelCollapsed(false)
    setUploadingState({ count: entries.length, pct: 5 })
    try {
      const res = await kbmApi.uploadFiles(entries, targetSpaceId, targetFolderId, {
        ...opts,
        onProgress: (pct) => setUploadingState({ count: entries.length, pct }),
      })
      setQuickPanelBatchId(res.batchId)
      showToast(`Đã đưa ${res.jobs.length} tài liệu vào hàng đợi xử lý.`)
      await refresh(true)
    } finally {
      setUploadingState(null)
    }
  }

  // Direct Drag-and-Drop: zero friction when no conflict, Conflict Dialog when duplicates exist!
  const handleWorkspaceDrop = async (e) => {
    const fileList = e.dataTransfer?.files
    if (!fileList?.length) return
    e.preventDefault()
    dragDepthRef.current = 0
    setDraggingOver(false)
    if (!ws) return

    const spId = currentSpaceId || `personal_${ws.me.username}`
    const fldId = currentFolderId || null
    const entries = Array.from(fileList).map((file) => ({
      name: file.name,
      sizeBytes: file.size,
      file,
      relativeFolder: '',
      dupAction: '',
    }))

    const hasConflict = entries.some((en) =>
      (ws.docs || []).some(
        (d) =>
          !d.deletedAt &&
          d.spaceId === spId &&
          (d.folderId || '') === (fldId || '') &&
          d.name.toLowerCase() === en.name.toLowerCase(),
      ),
    )

    if (hasConflict) {
      setModal({ type: 'conflict', targetSpaceId: spId, targetFolderId: fldId, entries })
      return
    }
    try {
      await handleUploadEntries(entries, spId, fldId)
    } catch (err) {
      showToast(err.message, 'error')
    }
  }

  // Action handlers
  const handleDownload = (docId, versionId) => {
    window.open(kbmApi.getDownloadUrl(docId, versionId || ''), '_blank', 'noopener')
  }

  const handlePreviewDoc = (docId, versionId = null) => {
    kbmApi.recordOpen(docId).catch(() => {})
    setModal({ type: 'preview', docId, versionId })
  }

  const handleAskDoc = (doc) => {
    setAiScope({ type: 'doc', docId: doc.id, label: doc.name })
    setDrawer({ type: 'ai', docId: doc.id })
  }

  const handleOpenAskAi = () => {
    let scope = { type: 'all', label: 'Tất cả tài liệu được phép truy cập' }
    if (selectedDocIds.size > 0) {
      scope = { type: 'selected', docIds: Array.from(selectedDocIds), label: `${selectedDocIds.size} tài liệu đã chọn` }
    } else if (currentFolderId) {
      const f = (ws?.folders || []).find((x) => x.id === currentFolderId)
      scope = { type: 'folder', folderId: currentFolderId, label: `Thư mục · ${f?.name || ''}` }
    } else if (currentSpaceId === `personal_${ws?.me?.username}`) {
      scope = { type: 'personal', label: 'Kho của tôi' }
    } else if (currentSpaceId === 'shared_bank') {
      scope = { type: 'shared_bank', label: 'Kho dùng chung' }
    } else if (currentSpaceId) {
      scope = { type: 'department', spaceId: currentSpaceId, label: getSpaceName(ws?.spaces, ws?.me?.username, currentSpaceId) }
    }
    setAiScope(scope)
    setDrawer({ type: 'ai' })
  }

  const runAction = async (fn, successMsg) => {
    try {
      const res = await fn()
      if (successMsg) showToast(typeof successMsg === 'function' ? successMsg(res) : successMsg)
      await refresh(true)
      return res
    } catch (err) {
      showToast(err.message, 'error')
      return null
    }
  }

  if (loading && !ws) {
    return (
      <div className="kbm-shell" style={{ alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ color: 'var(--kbm-text-muted)', fontSize: 13 }}>Đang tải Kho tri thức VietABank...</div>
      </div>
    )
  }

  if (loadErr && !ws) {
    return (
      <div className="kbm-shell" style={{ alignItems: 'center', justifyContent: 'center', padding: 24 }}>
        <div className="kbm-empty" style={{ maxWidth: 460 }}>
          <div className="kbm-empty-title">Không thể tải phân hệ Kho tri thức</div>
          <div style={{ fontSize: 12.5, marginBottom: 12 }}>{loadErr}</div>
          <button type="button" className="kbm-btn primary sm" onClick={() => refresh(false)}>
            Thử lại
          </button>
        </div>
      </div>
    )
  }

  const me = ws.me
  const mySpaceId = `personal_${me.username}`
  const accessibleDepts = (ws.spaces || []).filter((s) => s.type === 'DEPARTMENT' && s.canAccess)
  const sharedBankSpace = (ws.spaces || []).find((s) => s.id === 'shared_bank')

  // Live counters for section tabs & attention strip
  const reviewerSpaceIds = new Set((ws.spaces || []).filter((s) => s.isReviewer).map((s) => s.id))
  const pendingReviews = (ws.reviews || []).filter((r) => r.status === 'PENDING' && reviewerSpaceIds.has(r.targetSpaceId))
  const myJobs = (ws.queueJobs || []).filter((j) => me.isSystemAdmin || j.createdBy === me.username)
  const activeJobsCount = myJobs.filter((j) => j.status === 'QUEUED' || j.status === 'PROCESSING').length
  const failedMyJobs = myJobs.filter((j) => j.status === 'FAILED')
  const failedAdminJobs = (ws.queueJobs || []).filter((j) => j.status === 'FAILED')
  const mySubsCount = (ws.reviews || []).filter((r) => r.submittedBy === me.username && ['PENDING', 'CHANGES_REQUESTED'].includes(r.status)).length

  // --- EXPLORER CONTEXT ---
  const getExplorerCtx = () => {
    if (section !== 'vault' || vaultView === 'home') return null
    if (vaultView === 'shared-with-me') {
      if (currentFolderId) {
        return {
          kind: 'shared-sub',
          folders: (ws.folders || []).filter((f) => !f.deletedAt && f.parentId === currentFolderId),
          docs: (ws.docs || []).filter((d) => !d.deletedAt && d.folderId === currentFolderId),
        }
      }
      return {
        kind: 'shared',
        folders: (ws.folders || []).filter((f) => !f.deletedAt && f.owner !== me.username && f.shareRole),
        docs: (ws.docs || []).filter((d) => !d.deletedAt && d.owner !== me.username && d.shareRole),
      }
    }
    if (vaultView === 'starred') {
      return {
        kind: 'starred',
        folders: (ws.folders || []).filter((f) => !f.deletedAt && (f.starredBy || []).includes(me.username)),
        docs: (ws.docs || []).filter((d) => !d.deletedAt && (d.starredBy || []).includes(me.username)),
      }
    }
    if (vaultView === 'recent') {
      return {
        kind: 'recent',
        folders: [],
        docs: (ws.docs || [])
          .filter((d) => !d.deletedAt)
          .slice()
          .sort((a, b) => (b.lastOpenedBy?.[me.username] || b.updatedAt) - (a.lastOpenedBy?.[me.username] || a.updatedAt))
          .slice(0, 24),
      }
    }
    if (vaultView === 'trash') {
      return {
        kind: 'trash',
        folders: (ws.folders || []).filter((f) => f.deletedAt),
        docs: (ws.docs || []).filter((d) => d.deletedAt),
      }
    }
    const spId = vaultView === 'my-drive' ? mySpaceId : vaultView === 'shared-bank' ? 'shared_bank' : currentSpaceId
    return {
      kind: 'space',
      spaceId: spId,
      folders: (ws.folders || []).filter((f) => !f.deletedAt && f.spaceId === spId && (f.parentId || null) === (currentFolderId || null)),
      docs: (ws.docs || []).filter((d) => !d.deletedAt && d.spaceId === spId && (d.folderId || null) === (currentFolderId || null)),
    }
  }

  const explorerCtx = getExplorerCtx()

  const filterItems = (folders, docs) => {
    const q = search.trim().toLowerCase()
    let fOut = folders
    let dOut = docs
    if (q) {
      fOut = fOut.filter((f) => f.name.toLowerCase().includes(q))
      dOut = dOut.filter((d) => {
        const v = getDisplayVersion(d)
        return (
          d.name.toLowerCase().includes(q) ||
          getDisplayName(ws.accounts, d.owner).toLowerCase().includes(q) ||
          (v?.content || '').toLowerCase().includes(q)
        )
      })
    }
    if (filterSource !== 'ALL') dOut = dOut.filter((d) => d.source === filterSource)
    if (filterFormat !== 'ALL') dOut = dOut.filter((d) => d.format === filterFormat)
    if (filterAi !== 'ALL') dOut = dOut.filter((d) => getLatestVersion(d)?.aiStatus === filterAi)
    return { folders: fOut, docs: dOut }
  }

  // --- RECURSIVE SIDEBAR FOLDER TREE ---
  const renderFolderBranch = (spaceId, parentId, depth = 1) => {
    if (depth > 3) return null
    const children = (ws.folders || []).filter((f) => !f.deletedAt && f.spaceId === spaceId && (f.parentId || null) === (parentId || null))
    if (!children.length) return null
    return (
      <div className="kbm-tree-children">
        {children.map((f) => {
          const isExp = expandedTrees.has(f.id)
          const hasSub = (ws.folders || []).some((x) => !x.deletedAt && x.parentId === f.id)
          const isAct = currentSpaceId === spaceId && currentFolderId === f.id
          return (
            <div key={f.id}>
              <button
                type="button"
                className={`kbm-tree-row ${isAct ? 'active' : ''}`}
                onClick={() => goVault(spaceId === mySpaceId ? 'my-drive' : spaceId === 'shared_bank' ? 'shared-bank' : 'dept', spaceId, f.id)}
              >
                <span className="kbm-nav-chevron" style={{ visibility: hasSub ? 'visible' : 'hidden' }} onClick={(e) => toggleTree(f.id, e)}>
                  {isExp ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
                </span>
                <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{f.name}</span>
              </button>
              {isExp && renderFolderBranch(spaceId, f.id, depth + 1)}
            </div>
          )
        })}
      </div>
    )
  }

  // --- DOCUMENT TABLE (Exact 6 Main Columns, High Density, Auto-Adapts When Drawer Open) ---
  const renderDocTable = (docs, isTrash = false, showSpaceHint = false) => {
    if (!docs.length) {
      return (
        <div className="kbm-empty">
          <div className="kbm-empty-title">{isTrash ? 'Thùng rác đang trống' : 'Chưa có tài liệu nào ở đây'}</div>
          <div style={{ fontSize: 12.2 }}>
            {isTrash
              ? 'Các tài liệu bạn xóa sẽ tạm lưu tại đây để khôi phục khi cần.'
              : 'Kéo thả tệp/thư mục trực tiếp vào đây hoặc bấm "Tạo mới / Tải lên".'}
          </div>
        </div>
      )
    }

    return (
      <div className="kbm-table-wrap">
        <div className="kbm-table-scroll">
          <table className="kbm-table kbm-doc-table">
            <thead>
              <tr>
                {!isTrash && (
                  <th style={{ width: 34 }}>
                    <input
                      type="checkbox"
                      aria-label="Chọn tất cả"
                      checked={docs.length > 0 && docs.every((d) => selectedDocIds.has(d.id))}
                      onChange={(e) => {
                        if (e.target.checked) setSelectedDocIds(new Set(docs.map((d) => d.id)))
                        else setSelectedDocIds(new Set())
                      }}
                    />
                  </th>
                )}
                <th>Tên tài liệu</th>
                <th className="kbm-col-secondary" style={{ width: 150 }}>
                  Chủ sở hữu
                </th>
                <th className="kbm-col-secondary" style={{ width: 76 }}>
                  Nguồn
                </th>
                <th className="kbm-col-secondary" style={{ width: 120 }}>
                  Cập nhật
                </th>
                <th style={{ width: 96 }}>Trạng thái AI</th>
                <th style={{ width: isTrash ? 176 : 136, textAlign: 'right' }}>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {docs.map((d) => {
                const dispVer = getDisplayVersion(d)
                const latestVer = getLatestVersion(d)
                const activeVer = getActiveVersion(d)
                const isStarred = (d.starredBy || []).includes(me.username)
                const selected = selectedDocIds.has(d.id)
                const hasPendingV2 = activeVer && latestVer && activeVer.id !== latestVer.id && latestVer.publishStatus === 'PENDING_REVIEW'
                const showPubChip = !d.spaceId.startsWith('personal_') && dispVer?.publishStatus !== 'APPROVED'

                return (
                  <tr key={d.id} className={selected ? 'selected' : ''}>
                    {!isTrash && (
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`Chọn ${d.name}`}
                          checked={selected}
                          onChange={(e) => {
                            setSelectedDocIds((prev) => {
                              const next = new Set(prev)
                              if (e.target.checked) next.add(d.id)
                              else next.delete(d.id)
                              return next
                            })
                          }}
                        />
                      </td>
                    )}
                    <td>
                      <div className="kbm-doc-cell">
                        <span className={`kbm-file-icon ${fileIconClass(d.format)}`}>{d.format}</span>
                        <div style={{ minWidth: 0, flex: 1 }}>
                          <div className="kbm-doc-title-row">
                            <button
                              type="button"
                              className="kbm-doc-title-btn"
                              title={d.name}
                              onClick={() => !isTrash && handlePreviewDoc(d.id)}
                            >
                              {d.name}
                            </button>
                            {isStarred && !isTrash && <Star size={12} fill="#d97706" stroke="#d97706" style={{ flexShrink: 0 }} />}
                          </div>
                          <div className="kbm-doc-sub">
                            {showSpaceHint && (
                              <>
                                <span>{getSpaceName(ws.spaces, me.username, d.spaceId)}</span>
                                <span>·</span>
                              </>
                            )}
                            <span>v{dispVer?.versionNo || 1}</span>
                            {showPubChip && (
                              <>
                                <span>·</span>
                                <BadgePublish status={dispVer?.publishStatus} />
                              </>
                            )}
                            {hasPendingV2 && (
                              <>
                                <span>·</span>
                                <span className="kbm-badge warn">v{latestVer.versionNo} chờ duyệt</span>
                              </>
                            )}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="kbm-col-secondary">
                      <span className="kbm-owner-cell">
                        <UserAvatar accounts={ws.accounts} username={d.owner} />
                        <span>{getDisplayName(ws.accounts, d.owner)}</span>
                      </span>
                    </td>
                    <td className="kbm-col-secondary" style={{ whiteSpace: 'nowrap', color: 'var(--kbm-text-muted)' }}>
                      {d.source}
                    </td>
                    <td className="kbm-col-secondary" style={{ whiteSpace: 'nowrap', color: 'var(--kbm-text-muted)' }}>
                      {fmtTime(d.updatedAt)}
                    </td>
                    <td>
                      <BadgeAi status={latestVer?.aiStatus || dispVer?.aiStatus} />
                    </td>
                    <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                      {isTrash ? (
                        <>
                          <button
                            type="button"
                            className="kbm-btn xs"
                            onClick={() => runAction(() => kbmApi.restoreFromTrash(d.id, false), 'Đã khôi phục tài liệu từ thùng rác.')}
                          >
                            Khôi phục
                          </button>{' '}
                          <button
                            type="button"
                            className="kbm-btn danger xs"
                            onClick={() => runAction(() => kbmApi.permanentDelete(d.id, false), 'Đã xóa vĩnh viễn.')}
                          >
                            Xóa vĩnh viễn
                          </button>
                        </>
                      ) : (
                        <div className="kbm-row-actions">
                          <button type="button" className="kbm-btn ghost sm icon-only" title="Hỏi AI tài liệu này" onClick={() => handleAskDoc(d)}>
                            <Sparkles size={14} />
                          </button>
                          <button
                            type="button"
                            className="kbm-btn ghost sm"
                            onClick={() => setDrawer({ type: 'info', docId: d.id, tab: 'info' })}
                          >
                            Chi tiết
                          </button>
                          <button
                            type="button"
                            className="kbm-btn ghost sm icon-only"
                            title="Thao tác khác"
                            onClick={(e) => {
                              e.stopPropagation()
                              const r = e.currentTarget.getBoundingClientRect()
                              toggleDropdown({ type: 'ctx', kind: 'doc', id: d.id, x: r.right - 210, y: r.bottom + 4, above: r.top - 4, button: e.currentTarget, top: r.top })
                            }}
                          >
                            <MoreVertical size={14} />
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    )
  }

  // --- QUEUE TABLE SECTION (Reusable for User Queue & Admin Processing) ---
  const renderQueueSection = (isAdminAll) => {
    const baseJobs = (ws.queueJobs || []).filter((j) => (isAdminAll ? true : j.createdBy === me.username))
    const counts = {
      ALL: baseJobs.length,
      QUEUED: baseJobs.filter((j) => j.status === 'QUEUED').length,
      PROCESSING: baseJobs.filter((j) => j.status === 'PROCESSING').length,
      COMPLETED: baseJobs.filter((j) => j.status === 'COMPLETED').length,
      FAILED: baseJobs.filter((j) => j.status === 'FAILED').length,
    }

    let jobs = baseJobs
    if (queueTab !== 'ALL') jobs = jobs.filter((j) => j.status === queueTab)
    if (queueFilterSource !== 'ALL') jobs = jobs.filter((j) => j.source === queueFilterSource)
    if (queueFilterSpace !== 'ALL') jobs = jobs.filter((j) => j.targetSpaceId === queueFilterSpace)
    if (queueFilterTime === '24H') jobs = jobs.filter((j) => Date.now() - j.createdAt <= 86400000)
    if (queueFilterTime === '7D') jobs = jobs.filter((j) => Date.now() - j.createdAt <= 7 * 86400000)

    const retryableCount = jobs.filter((j) => j.status === 'FAILED' && !j.invalidReason).length
    const steps = ws.pipelineSteps || []
    const simFail = !!ws.settings?.simulateNextFailure

    return (
      <>
        <div className="kbm-tabs-bar">
          <div className="kbm-tabs">
            {[
              ['ALL', `Tất cả (${counts.ALL})`],
              ['QUEUED', `Đang chờ (${counts.QUEUED})`],
              ['PROCESSING', `Đang xử lý (${counts.PROCESSING})`],
              ['COMPLETED', `Hoàn thành (${counts.COMPLETED})`],
              ['FAILED', `Thất bại (${counts.FAILED})`],
            ].map(([k, lbl]) => (
              <button key={k} type="button" className={`kbm-tab ${queueTab === k ? 'active' : ''}`} onClick={() => setQueueTab(k)}>
                {lbl}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 8, paddingBottom: 6, flexWrap: 'wrap' }}>
            <div className="kbm-seg">
              <button type="button" className={queueViewMode === 'jobs' ? 'active' : ''} onClick={() => setQueueViewMode('jobs')}>
                Theo tác vụ
              </button>
              <button type="button" className={queueViewMode === 'batches' ? 'active' : ''} onClick={() => setQueueViewMode('batches')}>
                Theo batch
              </button>
            </div>
          </div>
        </div>

        <div className="kbm-subbar">
          <div className="kbm-filters">
            <Select value={queueFilterSource} onChange={(e) => setQueueFilterSource(e.target.value)}>
              <option value="ALL">Nguồn: Tất cả</option>
              <option value="Upload">Tải lên</option>
              <option value="Tự soạn">Tự soạn</option>
              <option value="Connector">Nguồn kết nối</option>
            </Select>
            <Select value={queueFilterSpace} onChange={(e) => setQueueFilterSpace(e.target.value)}>
              <option value="ALL">Kho đích: Tất cả</option>
              <option value={mySpaceId}>Kho của tôi</option>
              {(ws.spaces || []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </Select>
            <Select value={queueFilterTime} onChange={(e) => setQueueFilterTime(e.target.value)}>
              <option value="ALL">Thời gian: Tất cả</option>
              <option value="24H">24 giờ qua</option>
              <option value="7D">7 ngày qua</option>
            </Select>
          </div>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {retryableCount > 0 && (
              <button
                type="button"
                className="kbm-btn sm primary"
                onClick={() => runAction(() => kbmApi.retryAll(isAdminAll ? 'admin' : 'mine'), (r) => `Đã đưa ${r.count} tác vụ thất bại vào hàng đợi thử lại.`)}
              >
                Thử lại hàng loạt ({retryableCount})
              </button>
            )}
          </div>
        </div>

        {queueViewMode === 'batches' ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {(ws.batches || [])
              .filter((b) => jobs.some((j) => j.batchId === b.id))
              .map((b) => {
                const bJobs = jobs.filter((j) => j.batchId === b.id)
                const done = bJobs.filter((j) => j.status === 'COMPLETED').length
                const fail = bJobs.filter((j) => j.status === 'FAILED').length
                return (
                  <div key={b.id} className="kbm-card">
                    <div className="kbm-card-head">
                      <div>
                        <div>{b.label}</div>
                        <div style={{ fontSize: 11.5, fontWeight: 400, color: 'var(--kbm-text-muted)', marginTop: 2 }}>
                          {getSpaceName(ws.spaces, me.username, b.targetSpaceId)} · {b.source} · {getDisplayName(ws.accounts, b.createdBy)} · {fmtTime(b.createdAt)}
                        </div>
                      </div>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <span className="kbm-badge ok">
                          {done}/{bJobs.length} hoàn thành
                        </span>
                        {fail > 0 && <span className="kbm-badge err">{fail} lỗi</span>}
                      </div>
                    </div>
                    <table className="kbm-table">
                      <tbody>
                        {bJobs.map((j) => (
                          <tr key={j.id}>
                            <td style={{ fontWeight: 500 }}>{j.fileName}</td>
                            <td>
                              <BadgeAi status={j.status === 'COMPLETED' ? 'READY' : j.status} />
                            </td>
                            <td style={{ textAlign: 'right' }}>
                              <button
                                type="button"
                                className="kbm-btn xs"
                                onClick={() =>
                                  j.docId
                                    ? setDrawer({ type: 'info', docId: j.docId, tab: 'pipeline', jobId: j.id })
                                    : setModal({ type: 'pipeline', jobId: j.id })
                                }
                              >
                                Chi tiết
                              </button>{' '}
                              {j.status === 'FAILED' && !j.invalidReason && (
                                <button
                                  type="button"
                                  className="kbm-btn xs primary"
                                  onClick={() => runAction(() => kbmApi.retryJob(j.id), 'Đang thử lại.')}
                                >
                                  Thử lại
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )
              })}
          </div>
        ) : !jobs.length ? (
          <div className="kbm-empty">
            <div className="kbm-empty-title">Không có tác vụ nào phù hợp bộ lọc</div>
          </div>
        ) : (
          <div className="kbm-table-wrap">
            <div className="kbm-table-scroll">
              <table className="kbm-table">
                <thead>
                  <tr>
                    <th style={{ width: '32%' }}>Tên tài liệu</th>
                    <th style={{ width: '14%' }}>Kho đích</th>
                    <th style={{ width: '8%' }}>Nguồn</th>
                    <th style={{ width: '19%' }}>Bước xử lý</th>
                    <th style={{ width: '10%' }}>Tiến độ</th>
                    <th style={{ width: '11%' }}>Thời gian</th>
                    <th className="vab-sticky-action" style={{ width: '12%', textAlign: 'right' }}>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {jobs.map((j) => {
                    const step = steps[j.currentStepIndex] || { label: 'Đang xử lý' }
                    const stepText =
                      j.status === 'COMPLETED'
                        ? ''
                        : j.status === 'QUEUED'
                          ? 'Chờ xử lý'
                          : j.status === 'CANCELLED'
                            ? ''
                            : stepLabel(step)
                    const ratio = j.status === 'COMPLETED' ? 100 : j.status === 'QUEUED' ? 0 : Math.round(((j.currentStepIndex + 1) / 12) * 100)
                    return (
                      <tr key={j.id}>
                        <td>
                          <div style={{ fontWeight: 600, color: 'var(--kbm-text)' }}>{j.fileName}</div>
                          <div style={{ fontSize: 11.2, color: 'var(--kbm-text-muted)' }}>
                            {getDisplayName(ws.accounts, j.createdBy)}
                            {j.retryCount ? ` · Thử lại ${j.retryCount}` : ''}
                          </div>
                          {j.errorMessage && <div style={{ fontSize: 11.2, color: 'var(--kbm-err-text)', marginTop: 2 }}>{j.errorMessage}</div>}
                        </td>
                        <td style={{ whiteSpace: 'nowrap' }}>{getSpaceName(ws.spaces, me.username, j.targetSpaceId)}</td>
                        <td style={{ whiteSpace: 'nowrap', color: 'var(--kbm-text-muted)' }}>{j.source}</td>
                        <td>
                          <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                            <BadgeAi status={j.status === 'COMPLETED' ? 'READY' : j.status} />
                            {stepText && <span style={{ fontSize: 11.5, color: 'var(--kbm-text-muted)' }}>{stepText}</span>}
                          </div>
                        </td>
                        <td>
                          <div className="kbm-progress">
                            <div className={`kbm-progress-bar ${j.status === 'COMPLETED' ? 'ok' : j.status === 'FAILED' ? 'err' : ''}`} style={{ width: `${ratio}%` }} />
                          </div>
                          <div style={{ fontSize: 11, color: 'var(--kbm-text-muted)', marginTop: 3 }}>
                            {j.status === 'QUEUED' ? '0/12' : `${j.status === 'COMPLETED' ? 12 : j.currentStepIndex + 1}/12`}
                          </div>
                        </td>
                        <td style={{ whiteSpace: 'nowrap', color: 'var(--kbm-text-muted)', fontSize: 12 }}>{fmtTime(j.updatedAt)}</td>
                        <td className="vab-sticky-action" style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                          <button
                            type="button"
                            className="kbm-btn xs"
                            onClick={() =>
                              j.docId
                                ? setDrawer({ type: 'info', docId: j.docId, tab: 'pipeline', jobId: j.id })
                                : setModal({ type: 'pipeline', jobId: j.id })
                            }
                          >
                            Chi tiết
                          </button>{' '}
                          {j.status === 'FAILED' && !j.invalidReason && (
                            <button
                              type="button"
                              className="kbm-btn xs primary"
                              onClick={() => runAction(() => kbmApi.retryJob(j.id), 'Đang thử lại.')}
                            >
                              Thử lại
                            </button>
                          )}
                          {['QUEUED', 'PROCESSING'].includes(j.status) && (
                            <button
                              type="button"
                              className="kbm-btn xs danger"
                              onClick={() => runAction(() => kbmApi.cancelJob(j.id), 'Đã hủy tác vụ.')}
                            >
                              Hủy
                            </button>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </>
    )
  }

  // --- MAIN CONTENT RENDERER ---
  const renderMainContent = () => {
    // SECTION 1: KHO TRI THỨC (Home + Explorer)
    if (section === 'vault') {
      if (vaultView === 'home') {
        const myDocsCount = (ws.docs || []).filter((d) => !d.deletedAt && d.spaceId === mySpaceId).length
        const sharedCount = (ws.docs || []).filter((d) => !d.deletedAt && d.spaceId === 'shared_bank').length
        let recentDocs = (ws.docs || [])
          .filter((d) => !d.deletedAt)
          .slice()
          .sort((a, b) => (b.lastOpenedBy?.[me.username] || b.updatedAt) - (a.lastOpenedBy?.[me.username] || a.updatedAt))
        if (search.trim()) {
          const q = search.trim().toLowerCase()
          recentDocs = recentDocs.filter((d) => d.name.toLowerCase().includes(q) || (getDisplayVersion(d)?.content || '').toLowerCase().includes(q))
        } else {
          recentDocs = recentDocs.slice(0, 8)
        }

        return (
          <>
            {(pendingReviews.length > 0 || failedMyJobs.length > 0) && (
              <div className={`kbm-attention ${failedMyJobs.length > 0 ? 'has-err' : ''}`}>
                <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
                  {pendingReviews.length > 0 && (
                    <span>
                      <strong>{pendingReviews.length}</strong> chờ duyệt
                    </span>
                  )}
                  {failedMyJobs.length > 0 && (
                    <span>
                      <strong>{failedMyJobs.length}</strong> lỗi xử lý
                    </span>
                  )}
                </div>
                <div style={{ display: 'flex', gap: 6 }}>
                  {pendingReviews.length > 0 && (
                    <button type="button" className="kbm-btn sm primary" onClick={() => goWork('reviews')}>
                      Kiểm duyệt
                    </button>
                  )}
                  {failedMyJobs.length > 0 && (
                    <button type="button" className="kbm-btn sm" onClick={() => goWork('queue')}>
                      Hàng đợi
                    </button>
                  )}
                </div>
              </div>
            )}

            <div className="kbm-section-head">
              <div className="kbm-section-title">Kho lưu trữ</div>
            </div>

            <div className="kbm-vault-primary-grid">
              <button type="button" className="kbm-vault-primary" onClick={() => goVault('my-drive', mySpaceId)}>
                <span className="kbm-vault-icon">
                  <Folder size={16} />
                </span>
                <div className="kbm-vault-body">
                  <div className="kbm-vault-title">Kho của tôi</div>
                </div>
                <span className="kbm-vault-count">{myDocsCount}</span>
              </button>

              {sharedBankSpace?.canAccess && (
                <button type="button" className="kbm-vault-primary" onClick={() => goVault('shared-bank', 'shared_bank')}>
                  <span className="kbm-vault-icon bank">
                    <Building2 size={16} />
                  </span>
                  <div className="kbm-vault-body">
                    <div className="kbm-vault-title">Kho dùng chung</div>
                  </div>
                  <span className="kbm-vault-count">{sharedCount}</span>
                </button>
              )}
            </div>

            {accessibleDepts.length > 0 && (
              <div className="kbm-dept-grid">
                {accessibleDepts.map((d) => {
                  const cnt = (ws.docs || []).filter((x) => !x.deletedAt && x.spaceId === d.id).length
                  return (
                    <button key={d.id} type="button" className="kbm-dept-row" title={d.name} onClick={() => goVault('dept', d.id)}>
                      <span className="kbm-dept-code">{d.code}</span>
                      <span className="kbm-dept-name">{d.name}</span>
                      <span className="kbm-dept-cnt">{cnt}</span>
                    </button>
                  )
                })}
              </div>
            )}

            <div className="kbm-section-head">
              <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
                <div className="kbm-section-title">{search.trim() ? `Kết quả (${recentDocs.length})` : 'Gần đây'}</div>
                <div className="kbm-search-box" style={{ width: 240 }}>
                  <Search size={14} />
                  <input
                    className="kbm-search-input"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Tìm kiếm..."
                  />
                  {search && (
                    <button type="button" className="kbm-search-clear" onClick={() => setSearch('')}>
                      ✕
                    </button>
                  )}
                </div>
              </div>
              <button type="button" className="kbm-btn ghost sm" onClick={() => goVault('recent')}>
                Tất cả →
              </button>
            </div>

            {renderDocTable(recentDocs, false, true)}
          </>
        )
      }

      // Explorer
      const isTrash = explorerCtx?.kind === 'trash'
      const { folders, docs } = filterItems(explorerCtx?.folders || [], explorerCtx?.docs || [])
      const selectedArr = Array.from(selectedDocIds)

      return (
        <>
          {!isTrash ? (
            <div className="kbm-subbar">
              <div className="kbm-filters">
                <div className="kbm-search-box" style={{ width: 235 }}>
                  <Search size={14} />
                  <input
                    className="kbm-search-input"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Tìm kiếm..."
                  />
                  {search && (
                    <button type="button" className="kbm-search-clear" onClick={() => setSearch('')}>
                      ✕
                    </button>
                  )}
                </div>
                <Select value={filterSource} onChange={(e) => setFilterSource(e.target.value)}>
                  <option value="ALL">Nguồn: Tất cả</option>
                  <option value="Upload">Tải lên</option>
                  <option value="Tự soạn">Tự soạn</option>
                  <option value="Connector">Nguồn kết nối</option>
                </Select>
                <Select value={filterFormat} onChange={(e) => setFilterFormat(e.target.value)}>
                  <option value="ALL">Định dạng: Tất cả</option>
                  <option value="PDF">PDF</option>
                  <option value="DOCX">DOCX</option>
                  <option value="XLSX">XLSX</option>
                  <option value="MD">MD</option>
                </Select>
                <Select value={filterAi} onChange={(e) => setFilterAi(e.target.value)}>
                  <option value="ALL">AI: Tất cả</option>
                  <option value="READY">Sẵn sàng</option>
                  <option value="PROCESSING">Đang xử lý</option>
                  <option value="QUEUED">Đang chờ</option>
                  <option value="FAILED">Thất bại</option>
                </Select>
                {(filterSource !== 'ALL' || filterFormat !== 'ALL' || filterAi !== 'ALL' || search) && (
                  <button
                    type="button"
                    className="kbm-btn ghost sm"
                    onClick={() => {
                      setFilterSource('ALL')
                      setFilterFormat('ALL')
                      setFilterAi('ALL')
                      setSearch('')
                    }}
                  >
                    Xóa lọc
                  </button>
                )}
              </div>
              {explorerCtx?.kind === 'space' && (
                <div style={{ display: 'flex', gap: 6 }}>
                  <button
                    type="button"
                    className="kbm-btn sm"
                    onClick={() => setModal({ type: 'new-folder', spaceId: explorerCtx.spaceId, parentId: currentFolderId })}
                  >
                    + Thư mục
                  </button>
                  <button
                    type="button"
                    className="kbm-btn sm primary"
                    onClick={() => setModal({ type: 'upload', mode: 'files', targetSpaceId: explorerCtx.spaceId, targetFolderId: currentFolderId || '' })}
                  >
                    Tải lên
                  </button>
                </div>
              )}
            </div>
          ) : null}

          {selectedArr.length > 0 && !isTrash && (
            <div className="kbm-bulk-bar">
              <div>
                Đã chọn <strong>{selectedArr.length}</strong> tài liệu
              </div>
              <div style={{ display: 'flex', gap: 6 }}>
                <button
                  type="button"
                  className="kbm-btn sm primary"
                  onClick={() => {
                    setAiScope({ type: 'selected', docIds: selectedArr, label: `${selectedArr.length} tài liệu đã chọn` })
                    setDrawer({ type: 'ai' })
                  }}
                >
                  <Sparkles size={13} /> Hỏi AI trên {selectedArr.length} tài liệu
                </button>
                <button type="button" className="kbm-btn sm" onClick={() => setSelectedDocIds(new Set())}>
                  Bỏ chọn
                </button>
              </div>
            </div>
          )}

          {folders.length > 0 && (
            <>
              <div className="kbm-section-head">
                <div className="kbm-section-title">Thư mục ({folders.length})</div>
              </div>
              <div className="kbm-folder-grid">
                {folders.map((f) => {
                  const subDocs = (ws.docs || []).filter((d) => !d.deletedAt && d.folderId === f.id).length
                  const sharedCnt = f.effectiveShares?.all?.length || 0
                  return (
                    <div
                      key={f.id}
                      className="kbm-folder-card"
                      onClick={() =>
                        !isTrash &&
                        goVault(
                          vaultView === 'shared-with-me'
                            ? 'shared-with-me'
                            : f.spaceId === mySpaceId
                              ? 'my-drive'
                              : f.spaceId === 'shared_bank'
                                ? 'shared-bank'
                                : 'dept',
                          f.spaceId,
                          f.id,
                        )
                      }
                    >
                      <Folder size={17} style={{ color: 'var(--kbm-text-muted)', flexShrink: 0 }} />
                      <div style={{ minWidth: 0, flex: 1 }}>
                        <div className="kbm-folder-name" title={f.name}>
                          {f.name}
                        </div>
                        <div className="kbm-folder-meta">
                          {subDocs} tài liệu{sharedCnt ? ` · Chia sẻ (${sharedCnt})` : ''}
                        </div>
                      </div>
                      {isTrash ? (
                        <button
                          type="button"
                          className="kbm-btn xs"
                          onClick={(e) => {
                            e.stopPropagation()
                            runAction(() => kbmApi.restoreFromTrash(f.id, true), 'Đã khôi phục thư mục.')
                          }}
                        >
                          Khôi phục
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="kbm-btn ghost sm icon-only"
                          onClick={(e) => {
                            e.stopPropagation()
                            const r = e.currentTarget.getBoundingClientRect()
                            toggleDropdown({ type: 'ctx', kind: 'folder', id: f.id, x: r.right - 210, y: r.bottom + 4, above: r.top - 4, button: e.currentTarget, top: r.top })
                          }}
                        >
                          <MoreVertical size={14} />
                        </button>
                      )}
                    </div>
                  )
                })}
              </div>
            </>
          )}

          {docs.length > 0 || !folders.length || search || filterSource !== 'ALL' || filterFormat !== 'ALL' || filterAi !== 'ALL' ? (
            <>
              <div className="kbm-section-head">
                <div className="kbm-section-title">Tài liệu ({docs.length})</div>
              </div>
              {viewMode === 'grid' && !isTrash ? (
                <div className="kbm-doc-grid">
                  {docs.map((d) => (
                    <div key={d.id} className="kbm-doc-card">
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                        <span className={`kbm-file-icon ${fileIconClass(d.format)}`}>{d.format}</span>
                        <button
                          type="button"
                          className="kbm-btn ghost sm icon-only"
                          onClick={(e) => {
                            e.stopPropagation()
                            const r = e.currentTarget.getBoundingClientRect()
                            toggleDropdown({ type: 'ctx', kind: 'doc', id: d.id, x: r.right - 210, y: r.bottom + 4, above: r.top - 4, button: e.currentTarget, top: r.top })
                          }}
                        >
                          <MoreVertical size={14} />
                        </button>
                      </div>
                      <button type="button" className="kbm-doc-title-btn" title={d.name} onClick={() => handlePreviewDoc(d.id)}>
                        {d.name}
                      </button>
                      <div style={{ fontSize: 11.5, color: 'var(--kbm-text-muted)' }}>
                        {getDisplayName(ws.accounts, d.owner)} · {fmtTime(d.updatedAt)}
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 'auto', paddingTop: 6, borderTop: '1px solid var(--kbm-border)' }}>
                        <BadgeAi status={getLatestVersion(d)?.aiStatus} />
                        <button type="button" className="kbm-btn ghost xs" onClick={() => handleAskDoc(d)}>
                          <Sparkles size={12} /> Hỏi AI
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                renderDocTable(docs, isTrash, explorerCtx?.kind !== 'space')
              )}
            </>
          ) : (
            <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', padding: '6px 2px' }}>
              Mở thư mục hoặc kéo thả tệp vào đây.
            </div>
          )}
        </>
      )
    }

    // SECTION 2: CÔNG VIỆC (Queue, Submissions, Reviews)
    if (section === 'work') {
      if (workView === 'rules') return <DecisionRules key={me.username} username={me.username} />
      if (workView === 'queue') {
        return renderQueueSection(false)
      }

      if (workView === 'submissions') {
        const subs = (ws.reviews || []).filter((r) => r.submittedBy === me.username)
        if (!subs.length) {
          return (
            <div className="kbm-empty">
              <div className="kbm-empty-title">Chưa có hồ sơ đã gửi</div>
            </div>
          )
        }
        return (
          <div className="kbm-table-wrap">
            <div className="kbm-table-scroll">
              <table className="kbm-table">
                <thead>
                  <tr>
                    <th>Tài liệu & Phiên bản</th>
                    <th>Kho đích</th>
                    <th>Trạng thái AI</th>
                    <th>Trạng thái duyệt</th>
                    <th>Phản hồi kiểm duyệt</th>
                    <th style={{ textAlign: 'right' }}>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {subs.map((r) => {
                    const doc = (ws.docs || []).find((d) => d.id === r.docId)
                    const ver = doc?.versions?.find((v) => v.id === r.versionId)
                    return (
                      <tr key={r.id}>
                        <td>
                          <div style={{ fontWeight: 600, color: 'var(--kbm-text)' }}>{doc?.name || r.docId}</div>
                          <div style={{ fontSize: 11.2, color: 'var(--kbm-text-muted)' }}>
                            v{ver?.versionNo || 1}
                            {r.isVersionUpdate ? ' · Cập nhật phiên bản' : ''} · {fmtTime(r.submittedAt)}
                          </div>
                        </td>
                        <td style={{ whiteSpace: 'nowrap' }}>{getSpaceName(ws.spaces, me.username, r.targetSpaceId)}</td>
                        <td>
                          <BadgeAi status={ver?.aiStatus} />
                        </td>
                        <td>
                          {r.status === 'RESUBMITTED' ? (
                            <span className="kbm-badge info">Đã gửi lại</span>
                          ) : r.status === 'REJECTED' ? (
                            <span className="kbm-badge err">Từ chối</span>
                          ) : (
                            <BadgePublish status={r.status === 'PENDING' ? 'PENDING_REVIEW' : r.status} />
                          )}
                        </td>
                        <td style={{ maxWidth: 260, fontSize: 12.2 }}>
                          {r.decisionReason ? (
                            <>
                              <div>{r.decisionReason}</div>
                              <div style={{ fontSize: 11, color: 'var(--kbm-text-muted)' }}>
                                {getDisplayName(ws.accounts, r.reviewedBy)} · {fmtTime(r.reviewedAt)}
                              </div>
                            </>
                          ) : (
                            <span style={{ color: 'var(--kbm-text-muted)' }}>—</span>
                          )}
                        </td>
                        <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                          {doc && (
                            <button type="button" className="kbm-btn xs" onClick={() => handlePreviewDoc(doc.id, r.versionId)}>
                              Xem
                            </button>
                          )}{' '}
                          {r.status === 'CHANGES_REQUESTED' && (
                            <button type="button" className="kbm-btn xs primary" onClick={() => setModal({ type: 'resubmit', reviewId: r.id })}>
                              Chỉnh sửa & Gửi lại
                            </button>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )
      }

      // Reviews Workspace
      if (!me.canReview) {
        return (
          <div className="kbm-empty">
            <div className="kbm-empty-title">Bạn không có thẩm quyền kiểm duyệt</div>
          </div>
        )
      }

      const myScoped = (ws.reviews || []).filter((r) => reviewerSpaceIds.has(r.targetSpaceId))
      const list = reviewTab === 'PENDING' ? myScoped.filter((r) => r.status === 'PENDING') : myScoped
      const activeRev = list.find((r) => r.id === selectedReviewId) || list[0] || null
      const activeDoc = activeRev ? (ws.docs || []).find((d) => d.id === activeRev.docId) : null
      const activeVer = activeDoc?.versions?.find((v) => v.id === activeRev?.versionId) || null
      const baseVer = activeDoc && activeRev?.baseVersionId ? activeDoc.versions.find((v) => v.id === activeRev.baseVersionId) : null
      const selfBlocked = activeRev && activeRev.submittedBy === me.username
      const aiReady = activeVer?.aiStatus === 'READY'

      const eligibleBatch = Array.from(selectedReviewBatch).filter((id) => {
        const r = list.find((x) => x.id === id)
        const d = r ? (ws.docs || []).find((x) => x.id === r.docId) : null
        const v = d?.versions?.find((x) => x.id === r?.versionId)
        return r && r.status === 'PENDING' && r.canReview && v?.aiStatus === 'READY'
      })

      return (
        <>
          <div className="kbm-tabs-bar">
            <div className="kbm-tabs">
              <button
                type="button"
                className={`kbm-tab ${reviewTab === 'PENDING' ? 'active' : ''}`}
                onClick={() => {
                  setReviewTab('PENDING')
                  setSelectedReviewBatch(new Set())
                }}
              >
                Chờ kiểm duyệt ({myScoped.filter((r) => r.status === 'PENDING').length})
              </button>
              <button
                type="button"
                className={`kbm-tab ${reviewTab === 'ALL' ? 'active' : ''}`}
                onClick={() => {
                  setReviewTab('ALL')
                  setSelectedReviewBatch(new Set())
                }}
              >
                Tất cả hồ sơ ({myScoped.length})
              </button>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, paddingBottom: 6 }}>
              {eligibleBatch.length > 0 && (
                <button
                  type="button"
                  className="kbm-btn primary sm"
                  onClick={() =>
                    runAction(
                      async () => {
                        const r = await kbmApi.batchApprove(eligibleBatch)
                        setSelectedReviewBatch(new Set())
                        return r
                      },
                      (r) => `Đã duyệt ${r.okCount} hồ sơ.`,
                    )
                  }
                >
                  Duyệt ({eligibleBatch.length})
                </button>
              )}
            </div>
          </div>

          {!list.length ? (
            <div className="kbm-empty">
              <div className="kbm-empty-title">Không có hồ sơ chờ duyệt</div>
            </div>
          ) : (
            <div className="kbm-split">
              <div className="kbm-card">
                <div className="kbm-card-head">
                  <span>Hồ sơ ({list.length})</span>
                </div>
                <div>
                  {list.map((r) => {
                    const doc = (ws.docs || []).find((d) => d.id === r.docId)
                    const ver = doc?.versions?.find((v) => v.id === r.versionId)
                    const canBulk = r.status === 'PENDING' && r.canReview && ver?.aiStatus === 'READY'
                    return (
                      <div
                        key={r.id}
                        className={`kbm-review-item ${r.id === activeRev?.id ? 'active' : ''}`}
                        onClick={() => {
                          setSelectedReviewId(r.id)
                          setReviewReason('')
                        }}
                      >
                        {r.status === 'PENDING' && (
                          <input
                            type="checkbox"
                            checked={selectedReviewBatch.has(r.id)}
                            disabled={!canBulk}
                            title={!canBulk ? 'Chưa sẵn sàng AI hoặc hồ sơ do chính bạn gửi' : 'Chọn duyệt hàng loạt'}
                            onClick={(e) => e.stopPropagation()}
                            onChange={(e) => {
                              setSelectedReviewBatch((prev) => {
                                const next = new Set(prev)
                                if (e.target.checked) next.add(r.id)
                                else next.delete(r.id)
                                return next
                              })
                            }}
                          />
                        )}
                        <div style={{ minWidth: 0, flex: 1 }}>
                          <div style={{ fontWeight: 600, color: 'var(--kbm-text)', fontSize: 12.8 }}>{doc?.name || r.docId}</div>
                          <div style={{ fontSize: 11.2, color: 'var(--kbm-text-muted)', marginTop: 2 }}>
                            {getSpaceName(ws.spaces, me.username, r.targetSpaceId)} · {getDisplayName(ws.accounts, r.submittedBy)}
                          </div>
                          <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', marginTop: 5 }}>
                            {r.isVersionUpdate ? (
                              <span className="kbm-badge info">Cập nhật v{ver?.versionNo}</span>
                            ) : (
                              <span className="kbm-badge neutral">Tài liệu mới</span>
                            )}
                            <BadgeAi status={ver?.aiStatus} />
                            {r.status !== 'PENDING' && (
                              <BadgePublish status={r.status === 'APPROVED' ? 'APPROVED' : r.status === 'CHANGES_REQUESTED' ? 'CHANGES_REQUESTED' : 'UNPUBLISHED'} />
                            )}
                          </div>
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>

              <div className="kbm-card">
                {activeRev && activeDoc && activeVer ? (
                  <>
                    <div className="kbm-card-head">
                      <div>
                        <div style={{ fontSize: 14 }}>
                          {activeDoc.name} · v{activeVer.versionNo}
                        </div>
                        <div style={{ fontSize: 11.5, fontWeight: 400, color: 'var(--kbm-text-muted)', marginTop: 2 }}>
                          {getDisplayName(ws.accounts, activeRev.submittedBy)} · {fmtTime(activeRev.submittedAt)} · {activeDoc.source}
                        </div>
                      </div>
                      <div style={{ display: 'flex', gap: 5 }}>
                        <BadgeAi status={activeVer.aiStatus} />
                        <BadgePublish status={activeVer.publishStatus} />
                      </div>
                    </div>
                    <div className="kbm-card-body">
                      <div className="kbm-meta-list" style={{ marginBottom: 14 }}>
                        <div className="kbm-meta-key">Kho đích</div>
                        <div className="kbm-meta-val">
                          {getSpaceName(ws.spaces, me.username, activeRev.targetSpaceId)}
                          {activeRev.targetFolderId
                            ? ` / ${getFolderAncestors(ws.folders, activeRev.targetFolderId)
                                .reverse()
                                .map((a) => a.name)
                                .join(' / ')}`
                            : ''}
                        </div>
                        <div className="kbm-meta-key">Hiệu lực</div>
                        <div className="kbm-meta-val">{fmtDate(activeVer.effectiveDate)}</div>
                        <div className="kbm-meta-key">Ghi chú</div>
                        <div className="kbm-meta-val">{activeRev.note || '—'}</div>
                      </div>

                      {activeRev.isVersionUpdate && baseVer ? (
                        <div style={{ marginBottom: 16 }}>
                          <div className="kbm-section-title" style={{ marginBottom: 8 }}>
                            So sánh v{baseVer.versionNo} → v{activeVer.versionNo}
                          </div>
                          <SideBySideDiffView docId={activeDoc.id} verAId={baseVer.id} verBId={activeVer.id} />
                        </div>
                      ) : (
                        <>
                          <div className="kbm-section-title" style={{ marginBottom: 6 }}>
                            Nội dung
                          </div>
                          <div
                            style={{
                              background: 'var(--kbm-surface-subtle)',
                              border: '1px solid var(--kbm-border)',
                              borderRadius: 8,
                              padding: '12px 14px',
                              whiteSpace: 'pre-wrap',
                              fontSize: 12.8,
                              maxHeight: 260,
                              overflowY: 'auto',
                              marginBottom: 16,
                            }}
                          >
                            {activeVer.content}
                          </div>
                        </>
                      )}

                      {activeRev.status === 'PENDING' ? (
                        selfBlocked ? (
                          <div className="kbm-notice warn">
                            <span>Không thể tự duyệt hồ sơ của chính mình.</span>
                          </div>
                        ) : (
                          <>
                            {!aiReady && (
                              <div className="kbm-notice warn">
                                <span>Chưa hoàn tất xử lý AI ({activeVer.aiStatus}).</span>
                              </div>
                            )}
                            <div className="kbm-field">
                              <label className="kbm-label">Nhận xét</label>
                              <textarea
                                className="kbm-textarea"
                                style={{ minHeight: 62 }}
                                value={reviewReason}
                                onChange={(e) => setReviewReason(e.target.value)}
                                placeholder="Bắt buộc khi yêu cầu sửa hoặc từ chối"
                              />
                            </div>
                            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                              <button
                                type="button"
                                className="kbm-btn primary"
                                disabled={!aiReady}
                                onClick={() =>
                                  runAction(
                                    () => kbmApi.decideReview(activeRev.id, 'APPROVED', reviewReason),
                                    'Đã duyệt và xuất bản.',
                                  )
                                }
                              >
                                Duyệt
                              </button>
                              <button
                                type="button"
                                className="kbm-btn"
                                onClick={() =>
                                  setReviewDecision({
                                    reviewId: activeRev.id,
                                    docName: activeDoc.name,
                                    versionNo: activeVer.versionNo,
                                    decision: 'CHANGES_REQUESTED',
                                  })
                                }
                              >
                                Yêu cầu sửa
                              </button>
                              <button
                                type="button"
                                className="kbm-btn danger"
                                onClick={() =>
                                  setReviewDecision({
                                    reviewId: activeRev.id,
                                    docName: activeDoc.name,
                                    versionNo: activeVer.versionNo,
                                    decision: 'REJECTED',
                                  })
                                }
                              >
                                Từ chối
                              </button>
                            </div>
                          </>
                        )
                      ) : (
                        <div className="kbm-notice">
                          <span>
                            Đã xử lý bởi <strong>{getDisplayName(ws.accounts, activeRev.reviewedBy)}</strong> lúc {fmtTime(activeRev.reviewedAt)}
                            {activeRev.decisionReason ? ` · "${activeRev.decisionReason}"` : ''}
                          </span>
                        </div>
                      )}
                    </div>
                  </>
                ) : (
                  <div className="kbm-card-body">
                    <div className="kbm-empty">Chọn một hồ sơ để xem chi tiết</div>
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )
    }

    // SECTION 3: QUẢN TRỊ TRI THỨC (Spaces, Processing, Connectors, Audit)
    if (!me.canAdmin) {
      return (
        <div className="kbm-empty">
          <div className="kbm-empty-title">Bạn không có quyền truy cập Quản trị tri thức</div>
        </div>
      )
    }

    if (adminView === 'spaces') {
      const manageable = (ws.spaces || []).filter((s) => s.isManager)
      const sp = manageable.find((s) => s.id === adminSpaceId) || manageable[0]
      if (!sp) return <div className="kbm-empty">Không có kho nào trong phạm vi quản lý.</div>
      return (
        <div className="kbm-split">
          <div className="kbm-card">
            <div className="kbm-card-head">
              <span>Danh sách kho ({manageable.length})</span>
            </div>
            <div>
              {manageable.map((s) => {
                const cnt = (ws.docs || []).filter((d) => !d.deletedAt && d.spaceId === s.id).length
                return (
                  <div key={s.id} className={`kbm-review-item ${s.id === sp.id ? 'active' : ''}`} onClick={() => setAdminSpaceId(s.id)}>
                    <div style={{ flex: 1 }}>
                      <div style={{ fontWeight: 600, color: 'var(--kbm-text)' }}>{s.name}</div>
                      <div style={{ fontSize: 11.2, color: 'var(--kbm-text-muted)' }}>
                        {s.type === 'SHARED' ? 'Kho dùng chung' : `Khối ${s.code}`} · {cnt} tệp · {s.members.length} phân công
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>

          <div className="kbm-card">
            <div className="kbm-card-head">
              <div>{sp.name}</div>
            </div>
            <div className="kbm-card-body">
              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  const [tType, tId] = addMemTarget.split(':')
                  if (!tType || !tId) return
                  runAction(() => kbmApi.addSpaceMember(sp.id, tType, tId, addMemRole), 'Đã thêm thành viên vào kho.')
                }}
                style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 14 }}
              >
                <Select style={{ flex: 1, minWidth: 200 }} value={addMemTarget} onChange={(e) => setAddMemTarget(e.target.value)}>
                  <optgroup label="Nhân viên">
                    {(ws.accounts || []).map((a) => (
                      <option key={a.username} value={`user:${a.username}`}>
                        {a.display_name} ({a.title})
                      </option>
                    ))}
                  </optgroup>
                  <optgroup label="Nhóm người dùng">
                    {(ws.groups || []).map((g) => (
                      <option key={g.id} value={`group:${g.id}`}>
                        {g.name}
                      </option>
                    ))}
                  </optgroup>
                </Select>
                <Select value={addMemRole} onChange={(e) => setAddMemRole(e.target.value)}>
                  <option value="MEMBER">Thành viên</option>
                  <option value="REVIEWER">Người kiểm duyệt</option>
                  <option value="MANAGER">Quản lý kho</option>
                </Select>
                <button type="submit" className="kbm-btn primary">
                  Thêm vào kho
                </button>
              </form>

              <div className="kbm-table-wrap">
                <table className="kbm-table">
                  <thead>
                    <tr>
                      <th>Thành viên / Nhóm</th>
                      <th>Loại</th>
                      <th>Vai trò trong kho</th>
                      <th style={{ textAlign: 'right' }}>Thao tác</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sp.members.map((m, idx) => {
                      const name =
                        m.targetType === 'group'
                          ? (ws.groups || []).find((g) => g.id === m.targetId)?.name || m.targetId
                          : getDisplayName(ws.accounts, m.targetId)
                      const cls = m.role === 'MANAGER' ? 'info' : m.role === 'REVIEWER' ? 'warn' : 'neutral'
                      return (
                        <tr key={idx}>
                          <td style={{ fontWeight: 500, color: 'var(--kbm-text)' }}>{name}</td>
                          <td style={{ color: 'var(--kbm-text-muted)' }}>{m.targetType === 'group' ? 'Nhóm' : 'Nhân viên'}</td>
                          <td>
                            <span className={`kbm-badge ${cls}`}>{roleLabel(m.role)}</span>
                          </td>
                          <td style={{ textAlign: 'right' }}>
                            <button
                              type="button"
                              className="kbm-btn danger xs"
                              onClick={() => runAction(() => kbmApi.removeSpaceMember(sp.id, m.targetType, m.targetId, m.role), 'Đã gỡ thành viên khỏi kho.')}
                            >
                              Gỡ bỏ
                            </button>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )
    }

    if (adminView === 'processing') {
      const st = ws.opsStats || {}
      return (
        <>
          <div className="kbm-metric-strip" role="region" aria-label="Thống kê vận hành xử lý tài liệu">
            <div className="kbm-metric-cell">
              <div className="kbm-metric-lbl">Tổng tài liệu</div>
              <div className="kbm-metric-val">{st.totalDocs ?? 0}</div>
            </div>
            <div className="kbm-metric-cell">
              <div className="kbm-metric-lbl">Đang chờ</div>
              <div className="kbm-metric-val">{st.queued ?? 0}</div>
            </div>
            <div className="kbm-metric-cell">
              <div className="kbm-metric-lbl">Đang xử lý</div>
              <div className="kbm-metric-val">{st.processing ?? 0}</div>
            </div>
            <div className="kbm-metric-cell">
              <div className="kbm-metric-lbl">Thành công</div>
              <div className="kbm-metric-val">{st.ready ?? 0}</div>
            </div>
            <div className="kbm-metric-cell">
              <div className="kbm-metric-lbl">Tài liệu lỗi</div>
              <div className={`kbm-metric-val ${st.failed ? 'err' : ''}`}>{st.failed ?? 0}</div>
            </div>
            <div className="kbm-metric-cell">
              <div className="kbm-metric-lbl">Chờ kiểm duyệt</div>
              <div className={`kbm-metric-val ${st.pendingReviews ? 'warn' : ''}`}>{st.pendingReviews ?? 0}</div>
            </div>
            <div className="kbm-metric-cell">
              <div className="kbm-metric-lbl">Token sử dụng</div>
              <div className="kbm-metric-val">{(st.totalTokens || 0).toLocaleString('vi-VN')}</div>
            </div>
          </div>
          {renderQueueSection(true)}
        </>
      )
    }

    if (adminView === 'connectors') {
      return (
        <>
          <div className="kbm-subbar">
            <div className="kbm-section-title">{(ws.connectors || []).length} nguồn kết nối</div>
            <button type="button" className="kbm-btn primary sm" onClick={() => setModal({ type: 'add-connector' })}>
              + Thêm nguồn
            </button>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {(ws.connectors || []).map((c) => (
              <div key={c.id} className="kbm-card">
                <div className="kbm-card-head">
                  <div>
                    <div>
                      {c.name}{' '}
                      <span className="kbm-badge neutral" style={{ marginLeft: 6 }}>
                        {c.type}
                      </span>
                    </div>
                    <div style={{ fontSize: 11.5, fontWeight: 400, color: 'var(--kbm-text-muted)', marginTop: 2 }}>
                      Nguồn: <code>{c.endpoint}</code> · Đích: <strong>{getSpaceName(ws.spaces, me.username, c.targetSpaceId)}</strong> · Lịch: {c.schedule}
                    </div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span className="kbm-badge ok">
                      <span className="dot" />
                      Hoạt động
                    </span>
                    <button
                      type="button"
                      className="kbm-btn primary sm"
                      onClick={() =>
                        runAction(async () => {
                          const r = await kbmApi.syncConnector(c.id)
                          setQuickPanelVisible(true)
                          setQuickPanelCollapsed(false)
                          setQuickPanelBatchId(r.batchId)
                          return r
                        }, (r) => `Đã đưa ${r.count} tài liệu từ nguồn kết nối vào hàng đợi xử lý.`)
                      }
                    >
                      Đồng bộ ngay
                    </button>
                  </div>
                </div>
                <div className="kbm-card-body">
                  <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', marginBottom: 8 }}>
                    Đồng bộ gần nhất: <strong>{c.lastSyncAt ? fmtTime(c.lastSyncAt) : 'Chưa chạy'}</strong> · {c.lastSyncResult}
                  </div>
                  {c.history?.length > 0 && (
                    <div style={{ fontSize: 12, borderTop: '1px solid var(--kbm-border)', paddingTop: 8 }}>
                      <div style={{ fontWeight: 600, color: 'var(--kbm-text)', marginBottom: 4 }}>Lịch sử đồng bộ gần đây</div>
                      {c.history.slice(0, 4).map((h, i) => (
                        <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '3px 0', color: 'var(--kbm-text-muted)' }}>
                          <span>
                            {fmtTime(h.at)} · {h.note} ({h.filesCount} tệp)
                          </span>
                          <span className="kbm-badge ok">Thành công</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </>
      )
    }

    // Audit Logs
    let logs = ws.auditLogs || []
    if (auditAction !== 'ALL') logs = logs.filter((l) => l.action.startsWith(auditAction))
    if (auditSearch.trim()) {
      const q = auditSearch.trim().toLowerCase()
      logs = logs.filter(
        (l) =>
          (l.target || '').toLowerCase().includes(q) ||
          (l.detail || '').toLowerCase().includes(q) ||
          getDisplayName(ws.accounts, l.user).toLowerCase().includes(q),
      )
    }
    return (
      <>
        <div className="kbm-subbar">
          <div className="kbm-filters">
            <div className="kbm-search-box" style={{ width: 240 }}>
              <Search size={14} />
              <input className="kbm-search-input" value={auditSearch} onChange={(e) => setAuditSearch(e.target.value)} placeholder="Lọc người dùng, tài liệu..." />
            </div>
            <Select value={auditAction} onChange={(e) => setAuditAction(e.target.value)}>
              <option value="ALL">Tất cả hoạt động</option>
              <option value="UPLOAD">Upload / Tiếp nhận</option>
              <option value="SHARE">Chia sẻ</option>
              <option value="REVIEW">Kiểm duyệt</option>
              <option value="NEW_VERSION">Phiên bản</option>
              <option value="PIPELINE">Xử lý tài liệu</option>
              <option value="ASK_AI">Hỏi AI</option>
              <option value="DELETE">Xóa / Thùng rác</option>
            </Select>
          </div>
          <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)' }}>{logs.length} bản ghi</div>
        </div>

        <div className="kbm-table-wrap">
          <div className="kbm-table-scroll">
            <table className="kbm-table">
              <thead>
                <tr>
                  <th>Thời gian</th>
                  <th>Người thực hiện</th>
                  <th>Hành động</th>
                  <th>Đối tượng</th>
                  <th>Chi tiết</th>
                </tr>
              </thead>
              <tbody>
                {logs.slice(0, 80).map((l) => (
                  <tr key={l.id}>
                    <td style={{ whiteSpace: 'nowrap', fontSize: 12, color: 'var(--kbm-text-muted)' }}>{fmtTime(l.at)}</td>
                    <td style={{ whiteSpace: 'nowrap', fontWeight: 500 }}>{getDisplayName(ws.accounts, l.user)}</td>
                    <td>
                      <span className="kbm-badge neutral">{l.action}</span>
                    </td>
                    <td style={{ fontWeight: 500, color: 'var(--kbm-text)' }}>{l.target}</td>
                    <td style={{ fontSize: 12.2, color: 'var(--kbm-text-muted)' }}>{l.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </>
    )
  }

  // --- CONTEXTUAL TOPBAR ---
  const renderTopbar = () => {
    if (section === 'work') {
      return (
        <header className="kbm-topbar">
          <nav className="kbm-section-nav" aria-label="Điều hướng Công việc">
            <button type="button" className={`kbm-section-nav-btn ${workView === 'queue' ? 'active' : ''}`} onClick={() => setWorkView('queue')}>
              <ListChecks size={15} />
              <span>Hàng đợi tài liệu</span>
              {activeJobsCount > 0 ? (
                <span className="kbm-nav-badge info">{activeJobsCount}</span>
              ) : failedMyJobs.length > 0 ? (
                <span className="kbm-nav-badge err">{failedMyJobs.length} lỗi</span>
              ) : null}
            </button>
            <button type="button" className={`kbm-section-nav-btn ${workView === 'submissions' ? 'active' : ''}`} onClick={() => setWorkView('submissions')}>
              <Send size={15} />
              <span>Tài liệu đã gửi duyệt</span>
              {mySubsCount > 0 && <span className="kbm-nav-badge">{mySubsCount}</span>}
            </button>
            {['HO_ADMIN', 'BRANCH_MANAGER'].includes(me.role_name) && (
              <button type="button" className={`kbm-section-nav-btn ${workView === 'rules' ? 'active' : ''}`} onClick={() => setWorkView('rules')}>
                <CheckSquare size={15} /> Luật NBA/NBO
              </button>
            )}
            {me.canReview && (
              <button type="button" className={`kbm-section-nav-btn ${workView === 'reviews' ? 'active' : ''}`} onClick={() => setWorkView('reviews')}>
                <CheckSquare size={15} />
                <span>Kiểm duyệt</span>
                {pendingReviews.length > 0 && <span className="kbm-nav-badge warn">{pendingReviews.length}</span>}
              </button>
            )}
          </nav>
          <div className="kbm-topbar-actions">
            <button type="button" className="kbm-btn sm" onClick={() => setModal({ type: 'upload', mode: 'files', targetSpaceId: mySpaceId, targetFolderId: '' })}>
              <Plus size={14} /> Tải tài liệu
            </button>
            <button type="button" className="kbm-btn ai-trigger sm" onClick={handleOpenAskAi}>
              <Sparkles size={14} /> Hỏi AI
            </button>
          </div>
        </header>
      )
    }

    if (section === 'admin') {
      return (
        <header className="kbm-topbar">
          <nav className="kbm-section-nav" aria-label="Điều hướng Quản trị tri thức">
            <button type="button" className={`kbm-section-nav-btn ${adminView === 'spaces' ? 'active' : ''}`} onClick={() => setAdminView('spaces')}>
              <Shield size={15} />
              <span>Quản lý kho và thành viên</span>
            </button>
            <button type="button" className={`kbm-section-nav-btn ${adminView === 'processing' ? 'active' : ''}`} onClick={() => setAdminView('processing')}>
              <Cpu size={15} />
              <span>Xử lý tài liệu</span>
              {failedAdminJobs.length > 0 && <span className="kbm-nav-badge err">{failedAdminJobs.length}</span>}
            </button>
            <button type="button" className={`kbm-section-nav-btn ${adminView === 'connectors' ? 'active' : ''}`} onClick={() => setAdminView('connectors')}>
              <Plug size={15} />
              <span>Nguồn kết nối</span>
            </button>
            <button type="button" className={`kbm-section-nav-btn ${adminView === 'audit' ? 'active' : ''}`} onClick={() => setAdminView('audit')}>
              <FileText size={15} />
              <span>Nhật ký hoạt động</span>
            </button>
          </nav>
          <div className="kbm-topbar-actions">
            <button type="button" className="kbm-btn ai-trigger sm" onClick={handleOpenAskAi}>
              <Sparkles size={14} /> Hỏi AI
            </button>
          </div>
        </header>
      )
    }

    // Vault Breadcrumb Topbar
    const crumbs = []
    if (vaultView === 'home') crumbs.push({ label: 'Trang chủ', current: true })
    else if (vaultView === 'shared-with-me') {
      crumbs.push({ label: 'Được chia sẻ với tôi', onClick: () => goVault('shared-with-me'), current: !currentFolderId })
    } else if (vaultView === 'starred') crumbs.push({ label: 'Yêu thích', current: true })
    else if (vaultView === 'recent') crumbs.push({ label: 'Gần đây', current: true })
    else if (vaultView === 'trash') crumbs.push({ label: 'Thùng rác', current: true })
    else {
      const spId = vaultView === 'my-drive' ? mySpaceId : vaultView === 'shared-bank' ? 'shared_bank' : currentSpaceId
      crumbs.push({
        label: getSpaceName(ws.spaces, me.username, spId),
        onClick: () => goVault(vaultView, spId, null),
        current: !currentFolderId,
      })
    }
    if (currentFolderId) {
      const ancs = getFolderAncestors(ws.folders, currentFolderId).reverse()
      ancs.forEach((a, i) =>
        crumbs.push({
          label: a.name,
          onClick: () => goVault(vaultView, a.spaceId, a.id),
          current: i === ancs.length - 1,
        }),
      )
    }

    return (
      <header className="kbm-topbar">
        <div className="kbm-topbar-left">
          <button
            type="button"
            className="kbm-btn ghost sm icon-only"
            onClick={() => setSidebarCollapsed((c) => !c)}
            title={sidebarCollapsed ? 'Mở danh mục kho' : 'Thu gọn danh mục kho'}
            aria-label="Thu gọn hoặc mở danh mục kho"
          >
            <PanelLeft size={15} />
          </button>
          <nav className="kbm-breadcrumb" aria-label="Đường dẫn thư mục">
            {crumbs.map((c, idx) => (
              <React.Fragment key={idx}>
                {idx > 0 && <span className="kbm-crumb-sep">/</span>}
                {c.current ? (
                  <h2 className="kbm-crumb-current">{c.label}</h2>
                ) : (
                  <button type="button" className="kbm-crumb-btn" onClick={c.onClick}>
                    {c.label}
                  </button>
                )}
              </React.Fragment>
            ))}
          </nav>
        </div>

        <div className="kbm-topbar-actions">
          {explorerCtx && vaultView !== 'trash' && (
            <div className="kbm-seg" role="group" aria-label="Chế độ hiển thị">
              <button type="button" className={viewMode === 'list' ? 'active' : ''} onClick={() => setViewMode('list')} title="Danh sách">
                <List size={14} />
              </button>
              <button type="button" className={viewMode === 'grid' ? 'active' : ''} onClick={() => setViewMode('grid')} title="Lưới">
                <LayoutGrid size={14} />
              </button>
            </div>
          )}
          <button type="button" className="kbm-btn ai-trigger sm" onClick={handleOpenAskAi}>
            <Sparkles size={14} /> Hỏi AI
          </button>
        </div>
      </header>
    )
  }

  const submitReviewDecision = async (e) => {
    e.preventDefault()
    const { reviewId, decision } = reviewDecision
    setDecidingReview(true)
    const ok = await runAction(
      () => kbmApi.decideReview(reviewId, decision, reviewReason.trim()),
      decision === 'REJECTED' ? 'Đã từ chối.' : 'Đã yêu cầu chỉnh sửa.',
    )
    setDecidingReview(false)
    if (ok) {
      setReviewDecision(null)
      setReviewReason('')
    }
  }

  // --- CONTEXT & NEW DROPDOWN ---
  const renderDropdown = () => {
    if (!dropdown) return null
    const { x: left, y: top } = dropdown

    if (dropdown.type === 'new') {
      const spId = currentSpaceId || mySpaceId
      return (
        <div ref={dropdownRef} className="kbm-dropdown" style={{ left, top }} onClick={(e) => e.stopPropagation()}>
          <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); setModal({ type: 'upload', mode: 'single', targetSpaceId: spId, targetFolderId: currentFolderId || '' }) }}>
            Tải một tệp
          </button>
          <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); setModal({ type: 'upload', mode: 'files', targetSpaceId: spId, targetFolderId: currentFolderId || '' }) }}>
            Tải nhiều tệp cùng lúc
          </button>
          <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); setModal({ type: 'upload', mode: 'folder', targetSpaceId: spId, targetFolderId: currentFolderId || '' }) }}>
            Tải cả thư mục
          </button>
          <div className="kbm-dropdown-sep" />
          <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); setModal({ type: 'compose', targetSpaceId: spId, targetFolderId: currentFolderId || '' }) }}>
            Tự soạn tài liệu
          </button>
          <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); setModal({ type: 'new-folder', spaceId: spId, parentId: currentFolderId || null }) }}>
            Tạo thư mục mới
          </button>
          <div className="kbm-dropdown-sep" />
          <button
            type="button"
            className="kbm-dropdown-item"
            onClick={() => {
              setDropdown(null)
              if (me.canAdmin) goAdmin('connectors')
              else showToast('Chỉ Quản trị kho mới được cấu hình và chạy đồng bộ nguồn kết nối.', 'error')
            }}
          >
            Nhập từ nguồn kết nối
          </button>
        </div>
      )
    }

    if (dropdown.type === 'ctx') {
      const isFolder = dropdown.kind === 'folder'
      const item = isFolder ? (ws.folders || []).find((f) => f.id === dropdown.id) : (ws.docs || []).find((d) => d.id === dropdown.id)
      if (!item) return null
      const acc = item.access || {}
      const isStarred = (item.starredBy || []).includes(me.username)
      const canSubmitOrg = item.spaceId.startsWith('personal_') && item.owner === me.username

      return (
        <div ref={dropdownRef} className="kbm-dropdown" style={{ left, top }} onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            className="kbm-dropdown-item"
            onClick={() => {
              setDropdown(null)
              if (isFolder) goVault(item.spaceId === mySpaceId ? 'my-drive' : item.spaceId === 'shared_bank' ? 'shared-bank' : 'dept', item.spaceId, item.id)
              else handlePreviewDoc(item.id)
            }}
          >
            Mở / Xem trước
          </button>
          <button
            type="button"
            className="kbm-dropdown-item"
            onClick={() => {
              setDropdown(null)
              if (isFolder) {
                setAiScope({ type: 'folder', folderId: item.id, label: `Thư mục · ${item.name}` })
                setDrawer({ type: 'ai' })
              } else {
                handleAskDoc(item)
              }
            }}
          >
            Hỏi AI
          </button>
          {acc.canShare && (
            <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); setModal({ type: 'share', kind: dropdown.kind, id: item.id }) }}>
              Chia sẻ
            </button>
          )}
          {canSubmitOrg && (
            <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); setModal({ type: 'submit-org', kind: dropdown.kind, id: item.id, targetSpaceId: 'shared_bank' }) }}>
              Gửi vào kho tổ chức
            </button>
          )}
          <div className="kbm-dropdown-sep" />
          {acc.canEdit && (
            <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); setModal({ type: 'rename', kind: dropdown.kind, id: item.id, initialName: item.name }) }}>
              Đổi tên
            </button>
          )}
          {acc.canEdit && (
            <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); setModal({ type: 'move', kind: dropdown.kind, id: item.id, targetSpaceId: item.spaceId, targetFolderId: (isFolder ? item.parentId : item.folderId) || '' }) }}>
              Di chuyển
            </button>
          )}
          {!isFolder && (
            <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); runAction(() => kbmApi.copyDoc(item.id), (r) => `Đã sao chép "${r.name}" vào Kho của tôi.`) }}>
              Sao chép vào Kho của tôi
            </button>
          )}
          {!isFolder && (
            <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); handleDownload(item.id) }}>
              Tải xuống
            </button>
          )}
          <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); runAction(() => kbmApi.toggleStar(item.id, isFolder)) }}>
            {isStarred ? 'Bỏ khỏi yêu thích' : 'Thêm vào yêu thích'}
          </button>
          <div className="kbm-dropdown-sep" />
          {!isFolder && (
            <button type="button" className="kbm-dropdown-item" onClick={() => { setDropdown(null); setDrawer({ type: 'info', docId: item.id, tab: 'info' }) }}>
              Thông tin & phiên bản ({item.versions.length})
            </button>
          )}
          {acc.canDelete && (
            <button
              type="button"
              className="kbm-dropdown-item danger"
              onClick={() => {
                setDropdown(null)
                if (drawer?.docId === item.id) setDrawer(null)
                runAction(() => kbmApi.softDelete(item.id, isFolder), 'Đã chuyển vào thùng rác và loại khỏi phạm vi AI.')
              }}
            >
              Xóa vào thùng rác
            </button>
          )}
        </div>
      )
    }
    return null
  }

  return (
    <div
      className="kbm-shell"
      onDragEnter={(e) => {
        if (e.dataTransfer?.types?.includes('Files')) {
          e.preventDefault()
          dragDepthRef.current += 1
          setDraggingOver(true)
        }
      }}
      onDragOver={(e) => {
        if (e.dataTransfer?.types?.includes('Files')) e.preventDefault()
      }}
      onDragLeave={() => {
        dragDepthRef.current = Math.max(0, dragDepthRef.current - 1)
        if (dragDepthRef.current === 0) setDraggingOver(false)
      }}
      onDrop={handleWorkspaceDrop}
    >
      {/* Collapsible Vault Folder-Tree Sidebar (off-canvas drawer on <1024px) */}
      {section === 'vault' && !sidebarCollapsed && (
        <div
          className="kbm-sidebar-backdrop"
          onClick={() => setSidebarCollapsed(true)}
        />
      )}
      {section === 'vault' && (
        <aside className={`kbm-sidebar ${sidebarCollapsed ? 'collapsed' : ''}`} aria-label="Điều hướng Kho tri thức">
          <div className="kbm-sidebar-top">
            <button
              type="button"
              className="kbm-btn primary full"
              onClick={(e) => {
                e.stopPropagation()
                const r = e.currentTarget.getBoundingClientRect()
                toggleDropdown({ type: 'new', x: r.left, y: r.bottom + 6, above: r.top - 6, button: e.currentTarget, top: r.top })
              }}
            >
              <Plus size={14} /> Tạo mới / Tải lên
            </button>
          </div>

          <div className="kbm-sidebar-scroll">
            <div className="kbm-nav-group">
              <button type="button" className={`kbm-nav-item ${vaultView === 'home' ? 'active' : ''}`} onClick={() => goVault('home')}>
                <Home size={15} />
                <span className="kbm-nav-text">Trang chủ</span>
              </button>

              <button
                type="button"
                className={`kbm-nav-item ${vaultView === 'my-drive' && !currentFolderId ? 'active' : ''}`}
                onClick={() => goVault('my-drive', mySpaceId)}
              >
                <span className="kbm-nav-chevron" onClick={(e) => toggleTree(mySpaceId, e)}>
                  {expandedTrees.has(mySpaceId) ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
                </span>
                <Folder size={15} />
                <span className="kbm-nav-text">Kho của tôi</span>
              </button>
              {expandedTrees.has(mySpaceId) && renderFolderBranch(mySpaceId, null)}

              {sharedBankSpace?.canAccess && (
                <>
                  <button
                    type="button"
                    className={`kbm-nav-item ${vaultView === 'shared-bank' && !currentFolderId ? 'active' : ''}`}
                    onClick={() => goVault('shared-bank', 'shared_bank')}
                  >
                    <span className="kbm-nav-chevron" onClick={(e) => toggleTree('shared_bank', e)}>
                      {expandedTrees.has('shared_bank') ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
                    </span>
                    <Building2 size={15} />
                    <span className="kbm-nav-text">Kho dùng chung</span>
                  </button>
                  {expandedTrees.has('shared_bank') && renderFolderBranch('shared_bank', null)}
                </>
              )}

              <button
                type="button"
                className={`kbm-nav-item ${vaultView === 'dept' && !expandedTrees.has('departments') ? 'active' : ''}`}
                onClick={(e) => toggleTree('departments', e)}
              >
                <span className="kbm-nav-chevron">
                  {expandedTrees.has('departments') ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
                </span>
                <LayoutGrid size={15} />
                <span className="kbm-nav-text">Kho theo khối</span>
                <span className="kbm-nav-badge">{accessibleDepts.length}</span>
              </button>
              {expandedTrees.has('departments') && (
                <div className="kbm-tree-children">
                  {accessibleDepts.map((d) => {
                    const isAct = vaultView === 'dept' && currentSpaceId === d.id && !currentFolderId
                    const isExp = expandedTrees.has(d.id)
                    return (
                      <div key={d.id}>
                        <button type="button" className={`kbm-tree-row ${isAct ? 'active' : ''}`} onClick={() => goVault('dept', d.id)}>
                          <span className="kbm-nav-chevron" onClick={(e) => toggleTree(d.id, e)}>
                            {isExp ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
                          </span>
                          <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{d.name}</span>
                        </button>
                        {isExp && renderFolderBranch(d.id, null)}
                      </div>
                    )
                  })}
                </div>
              )}
            </div>

            <div className="kbm-nav-group divided">
              <button type="button" className={`kbm-nav-item ${vaultView === 'shared-with-me' ? 'active' : ''}`} onClick={() => goVault('shared-with-me')}>
                <Users size={15} />
                <span className="kbm-nav-text">Được chia sẻ với tôi</span>
              </button>
              <button type="button" className={`kbm-nav-item ${vaultView === 'starred' ? 'active' : ''}`} onClick={() => goVault('starred')}>
                <Star size={15} />
                <span className="kbm-nav-text">Yêu thích</span>
              </button>
              <button type="button" className={`kbm-nav-item ${vaultView === 'recent' ? 'active' : ''}`} onClick={() => goVault('recent')}>
                <Clock size={15} />
                <span className="kbm-nav-text">Gần đây</span>
              </button>
              <button type="button" className={`kbm-nav-item ${vaultView === 'trash' ? 'active' : ''}`} onClick={() => goVault('trash')}>
                <Trash2 size={15} />
                <span className="kbm-nav-text">Thùng rác</span>
              </button>
            </div>
          </div>
        </aside>
      )}

      {/* Main Content Area + Right Drawer */}
      <div className="kbm-main">
        {renderTopbar()}
        <div className={`kbm-body-wrap ${drawer ? 'drawer-open' : ''}`}>
          <div className="kbm-content">{renderMainContent()}</div>
          <KbmDrawer
            ws={ws}
            drawer={drawer}
            setDrawer={setDrawer}
            aiScope={aiScope}
            setAiScope={setAiScope}
            aiMessages={aiMessages}
            setAiMessages={setAiMessages}
            selectedDocIds={selectedDocIds}
            currentFolderId={currentFolderId}
            onOpenModal={setModal}
            onDownload={handleDownload}
            onAskDoc={handleAskDoc}
            onRestoreVersion={(docId, verId) =>
              runAction(
                () => kbmApi.restoreVersion(docId, verId),
                'Đã tạo phiên bản mới từ nội dung lịch sử (không ghi đè lịch sử).',
              )
            }
            onUnpublish={(docId) => runAction(() => kbmApi.unpublishDoc(docId), 'Đã ngừng xuất bản khỏi kho tổ chức & AI chung.')}
            onSetDomains={(docId, codes) => runAction(() => kbmApi.setDomains(docId, codes), 'Đã cập nhật nghiệp vụ của tài liệu.')}
            onRetryJob={(jobId) => runAction(() => kbmApi.retryJob(jobId), 'Đang thử lại từ bước thất bại (không tạo trùng).')}
            onCancelJob={(jobId) => runAction(() => kbmApi.cancelJob(jobId), 'Đã hủy tác vụ.')}
            onOpenCitation={onOpenSourceDoc}
            showToast={showToast}
          />
        </div>

        {draggingOver && (
          <div className="kbm-drag-overlay">
            <div style={{ fontSize: 15 }}>Thả tệp vào đây để tải lên ngay</div>
            <div style={{ fontSize: 12.2, fontWeight: 400 }}>
              Lưu vào {getSpaceName(ws.spaces, me.username, currentSpaceId || mySpaceId)}
            </div>
          </div>
        )}
      </div>

      {renderDropdown()}

      <KbmQuickUploadPanel
        ws={ws}
        visible={quickPanelVisible}
        collapsed={quickPanelCollapsed}
        batchId={quickPanelBatchId}
        uploadingState={uploadingState}
        hasDrawer={!!drawer}
        onToggleCollapse={() => setQuickPanelCollapsed((c) => !c)}
        onHide={() => setQuickPanelVisible(false)}
        onRetryJob={(jobId) => runAction(() => kbmApi.retryJob(jobId), 'Đang thử lại từ bước thất bại.')}
        onOpenQueue={() => goWork('queue')}
      />

      <Modal
        open={Boolean(reviewDecision)}
        onClose={() => setReviewDecision(null)}
        title={reviewDecision?.decision === 'REJECTED' ? 'Từ chối tài liệu?' : 'Yêu cầu chỉnh sửa?'}
        subtitle={reviewDecision ? `${reviewDecision.docName} · v${reviewDecision.versionNo}` : ''}
        maxWidthClass="max-w-md"
        zIndexClass="z-[950]"
      >
        {reviewDecision && (
          <form onSubmit={submitReviewDecision}>
            <div className="px-5 pb-4">
              <p className="kbm-help" style={{ margin: '0 0 12px' }}>
                {reviewDecision.decision === 'REJECTED'
                  ? 'Hồ sơ sẽ đóng lại và phiên bản này không được xuất bản.'
                  : 'Hồ sơ được trả về cho người gửi để chỉnh sửa và gửi duyệt lại.'}
              </p>
              <label className="kbm-label" htmlFor="review-decision-reason">
                Lý do *
              </label>
              <textarea
                id="review-decision-reason"
                data-autofocus
                required
                className="kbm-textarea"
                value={reviewReason}
                onChange={(e) => setReviewReason(e.target.value)}
                placeholder="Người gửi sẽ đọc được lý do này"
              />
            </div>
            <div className="kbm-modal-foot">
              <button type="button" className="kbm-btn" onClick={() => setReviewDecision(null)}>
                Hủy
              </button>
              <button
                type="submit"
                className={`kbm-btn ${reviewDecision.decision === 'REJECTED' ? 'danger-solid' : 'primary'}`}
                disabled={decidingReview || !reviewReason.trim()}
              >
                {decidingReview ? 'Đang gửi...' : reviewDecision.decision === 'REJECTED' ? 'Từ chối' : 'Gửi yêu cầu sửa'}
              </button>
            </div>
          </form>
        )}
      </Modal>

      <KbmModal
        ws={ws}
        modal={modal}
        onClose={() => setModal(null)}
        onRefresh={() => refresh(true)}
        onUploadEntries={handleUploadEntries}
        onOpenModal={setModal}
        onAskDoc={handleAskDoc}
        onDownload={handleDownload}
        onRestoreVersion={(docId, verId) =>
          runAction(() => kbmApi.restoreVersion(docId, verId), 'Đã tạo phiên bản mới từ nội dung lịch sử.')
        }
        onRetryJob={(jobId) => runAction(() => kbmApi.retryJob(jobId), 'Đang thử lại từ bước thất bại.')}
        onCancelJob={(jobId) => runAction(() => kbmApi.cancelJob(jobId), 'Đã hủy tác vụ.')}
        showToast={showToast}
      />
    </div>
  )
}
