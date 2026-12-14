import React, { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  FileText,
  Folder,
  HardDrive,
  Lock,
  RefreshCw,
  Search,
  Shield,
  Sparkles,
  Users,
} from 'lucide-react'
import { api } from '../lib/api'
import VabSelect from '../components/VabSelect'
import KbChatPanel from '../components/KbChatPanel'
import { T } from '../lib/theme'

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

const SEC_SHORT = {
  PUBLIC: 'Công khai',
  INTERNAL: 'Nội bộ',
  RESTRICTED: 'Hạn chế',
  CONFIDENTIAL: 'Mật',
}

const STATUS_META = {
  ACTIVE: { label: 'Hiệu lực', dot: '#16A34A' },
  IN_REVIEW: { label: 'Chờ duyệt', dot: '#D97706' },
  DRAFT: { label: 'Nháp', dot: '#94A3B8' },
  EXPIRED: { label: 'Hết hạn', dot: '#DC2626' },
  SUPERSEDED: { label: 'Đã thay thế', dot: '#94A3B8' },
  ARCHIVED: { label: 'Lưu trữ', dot: '#94A3B8' },
}

function shortDomain(d) {
  return DOMAIN_SHORT[d?.code] || d?.name || ''
}

function shortUnit(u) {
  return UNIT_SHORT[u?.code] || u?.name || ''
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

/**
 * VietABank C360 — Lean Google Drive Knowledge Base Consumer View (Option A).
 * Browses hierarchically: Kho tri thức -> Thư mục lớn (Domain) -> Thư mục con (Topic) -> ... -> Tài liệu,
 * with direct preview in SourceDocDrawer and one-click launch to standalone KBM Platform Portal (/kbm-portal).
 */
export default function KnowledgeBasePage({ canManageKb = false, onOpenSourceDoc }) {
  const [docs, setDocs] = useState([])
  const [domains, setDomains] = useState([])
  const [topics, setTopics] = useState([])
  const [securityLevels, setSecurityLevels] = useState([])
  const [loading, setLoading] = useState(false)
  const [connected, setConnected] = useState(true)
  const [offlineMsg, setOfflineMsg] = useState('')

  // Google Drive drill-down path: root -> domain -> topic -> subtopic -> ...
  const [currentDomainCode, setCurrentDomainCode] = useState(null)
  const [topicPath, setTopicPath] = useState([]) // [topicObj1, topicObj2, ...]

  const [q, setQ] = useState('')
  const [secFilter, setSecFilter] = useState('ALL')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [chatOpen, setChatOpen] = useState(false)

  const loadData = async () => {
    setLoading(true)
    setOfflineMsg('')
    try {
      const [taxRes, docRes] = await Promise.all([
        api.getKbTaxonomy(false).catch(() => ({})),
        api.listKbDocuments(),
      ])
      setDomains((taxRes.business_domains || []).filter((d) => d.status === 'ACTIVE'))
      setTopics((taxRes.business_topics || []).filter((t) => t.status === 'ACTIVE'))
      setSecurityLevels(taxRes.security_classifications || [])
      setDocs(docRes.documents || [])
      setConnected(true)
    } catch (err) {
      setConnected(false)
      setOfflineMsg(friendlyErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const currentDomain = useMemo(
    () => (currentDomainCode ? domains.find((d) => d.code === currentDomainCode) || null : null),
    [domains, currentDomainCode]
  )
  const currentTopic = topicPath.length > 0 ? topicPath[topicPath.length - 1] : null

  const getTopicSubtreeCodes = (topicId) => {
    const out = new Set()
    const queue = [topicId]
    while (queue.length) {
      const id = queue.shift()
      const t = topics.find((x) => x.id === id)
      if (!t || out.has(t.code)) continue
      out.add(t.code)
      for (const child of topics) {
        if (child.parent_id === id) queue.push(child.id)
      }
    }
    return out
  }

  const isSearchingOrFiltering = Boolean(q.trim() || secFilter !== 'ALL')

  const globallyFilteredDocs = useMemo(() => {
    const query = q.trim().toLowerCase()
    return docs.filter((d) => {
      if (secFilter !== 'ALL' && String(d.security_code || d.security_level || '').toUpperCase() !== secFilter) {
        return false
      }
      if (query) {
        const hay = [
          d.doc_code,
          d.title,
          d.file_name,
          ...(d.domains || []).map((x) => `${x.code} ${x.name} ${shortDomain(x)}`),
          ...(d.topics || []).map((x) => `${x.code} ${x.name}`),
          ...(d.units || []).map((x) => `${x.code} ${x.name} ${shortUnit(x)}`),
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase()
        if (!hay.includes(query)) return false
      }
      return true
    })
  }, [docs, q, secFilter])

  const countDocsInDomain = (domCode) =>
    globallyFilteredDocs.filter((d) => (d.domains || []).some((x) => x.code === domCode)).length

  const countSubfoldersInDomain = (domId) =>
    topics.filter((t) => t.domain_id === domId && !t.parent_id).length

  const countDocsInTopic = (topicId) => {
    const codes = getTopicSubtreeCodes(topicId)
    return globallyFilteredDocs.filter((d) => (d.topics || []).some((t) => codes.has(t.code))).length
  }

  const countSubfoldersInTopic = (topicId) =>
    topics.filter((t) => t.parent_id === topicId).length

  // Google Drive items at current level: folders first, then direct files
  const { visibleFolders, visibleFiles } = useMemo(() => {
    if (isSearchingOrFiltering) {
      return { visibleFolders: [], visibleFiles: globallyFilteredDocs }
    }

    // Level 0: Root ("Kho tri thức") -> Business Domains (big folders) + uncategorized files
    if (!currentDomain) {
      const folders = domains
        .map((dom) => ({
          kind: 'DOMAIN',
          id: dom.id,
          code: dom.code,
          name: shortDomain(dom),
          fileCount: countDocsInDomain(dom.code),
          subCount: countSubfoldersInDomain(dom.id),
          raw: dom,
        }))
        .filter((f) => f.fileCount > 0 || f.subCount > 0)
      const uncategorized = globallyFilteredDocs.filter((d) => !(d.domains || []).length)
      return { visibleFolders: folders, visibleFiles: uncategorized }
    }

    // Level 1: Inside a Domain -> Root Topics + files directly in domain (not in any child topic)
    if (!currentTopic) {
      const rootTopics = topics.filter((t) => t.domain_id === currentDomain.id && !t.parent_id)
      const allDomainTopicCodes = new Set(topics.filter((t) => t.domain_id === currentDomain.id).map((t) => t.code))
      const folders = rootTopics
        .map((top) => ({
          kind: 'TOPIC',
          id: top.id,
          code: top.code,
          name: top.name,
          fileCount: countDocsInTopic(top.id),
          subCount: countSubfoldersInTopic(top.id),
          raw: top,
        }))
        .filter((f) => f.fileCount > 0 || f.subCount > 0)
      const directFiles = globallyFilteredDocs.filter((d) => {
        const inDomain = (d.domains || []).some((x) => x.code === currentDomain.code)
        const inAnyTopic = (d.topics || []).some((t) => allDomainTopicCodes.has(t.code))
        return inDomain && !inAnyTopic
      })
      return { visibleFolders: folders, visibleFiles: directFiles }
    }

    // Level 2+: Inside a Topic -> Child Topics (recursive depth) + files directly in this topic
    const childTopics = topics.filter((t) => t.parent_id === currentTopic.id)
    const childSubCodes = new Set()
    for (const ct of childTopics) {
      for (const c of getTopicSubtreeCodes(ct.id)) childSubCodes.add(c)
    }
    const folders = childTopics
      .map((top) => ({
        kind: 'TOPIC',
        id: top.id,
        code: top.code,
        name: top.name,
        fileCount: countDocsInTopic(top.id),
        subCount: countSubfoldersInTopic(top.id),
        raw: top,
      }))
      .filter((f) => f.fileCount > 0 || f.subCount > 0)
    const directFiles = globallyFilteredDocs.filter((d) => {
      const hasThisTopic = (d.topics || []).some((t) => t.code === currentTopic.code)
      const inChildTopic = (d.topics || []).some((t) => childSubCodes.has(t.code))
      return hasThisTopic && !inChildTopic
    })
    return { visibleFolders: folders, visibleFiles: directFiles }
  }, [isSearchingOrFiltering, globallyFilteredDocs, currentDomain, currentTopic, domains, topics])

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

  const goToRoot = () => {
    setCurrentDomainCode(null)
    setTopicPath([])
    setPage(1)
  }

  const goUpOneLevel = () => {
    if (topicPath.length > 0) {
      setTopicPath(topicPath.slice(0, -1))
    } else if (currentDomainCode) {
      setCurrentDomainCode(null)
    }
    setPage(1)
  }

  const openFolderRow = (folder) => {
    if (folder.kind === 'DOMAIN') {
      setCurrentDomainCode(folder.code)
      setTopicPath([])
    } else {
      setTopicPath((prev) => [...prev, folder.raw])
    }
    setPage(1)
  }

  const openDocument = (doc) => {
    onOpenSourceDoc?.({
      doc_id: doc.doc_id,
      doc_code: doc.doc_code,
      title: doc.title,
      file_name: doc.file_name,
      page: 1,
    })
  }

  const openKbmPortal = () => {
    window.open('/kbm-portal', '_blank', 'noopener,noreferrer')
  }

  const isInsideFolder = Boolean(currentDomain)

  return (
    <div className="space-y-3 fade-up">
      {offlineMsg && (
        <div
          className="rounded-xl px-4 py-3 border flex items-center justify-between gap-2 text-[13px]"
          style={{ backgroundColor: T.errorBg, borderColor: T.error, color: T.errorDark }}
        >
          <span className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" /> {offlineMsg}
          </span>
          <button
            type="button"
            onClick={loadData}
            className="px-3 py-1 rounded-lg border text-[12px] font-semibold cursor-pointer"
            style={{ backgroundColor: T.cardBg, borderColor: T.error }}
          >
            Thử lại
          </button>
        </div>
      )}

      <div
        className="rounded-2xl border overflow-hidden flex flex-col lg:flex-row h-[calc(100vh-116px)] min-h-[540px]"
        style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
      >
        <div className="flex-1 min-w-0 flex flex-col min-h-0 overflow-hidden">
        {/* TOP BAR: GOOGLE DRIVE BREADCRUMB + SEARCH + SECURITY + OPEN KBM PORTAL */}
        <div
          className="px-4 sm:px-5 py-3 border-b flex flex-wrap items-center justify-between gap-2.5 shrink-0"
          style={{ borderColor: T.cardBorder }}
        >
          {/* Breadcrumb Trail */}
          <div className="flex items-center gap-1 min-w-0 flex-wrap text-[14px]">
            {isInsideFolder && !isSearchingOrFiltering && (
              <button
                type="button"
                onClick={goUpOneLevel}
                className="w-7 h-7 mr-1 rounded-lg border flex items-center justify-center hover:bg-black/5 cursor-pointer shrink-0 transition"
                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                title="Quay lại thư mục trước"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
              </button>
            )}

            <button
              type="button"
              onClick={() => {
                setQ('')
                setSecFilter('ALL')
                goToRoot()
              }}
              className="inline-flex items-center gap-1.5 px-2 py-1 rounded-lg hover:bg-black/5 cursor-pointer transition"
              style={{
                color: !currentDomain && !isSearchingOrFiltering ? T.textHeading : T.textMuted,
                fontWeight: !currentDomain && !isSearchingOrFiltering ? 700 : 500,
              }}
            >
              <HardDrive className="w-4 h-4 shrink-0" style={{ color: T.primary }} />
              <span>Kho tri thức</span>
            </button>

            {isSearchingOrFiltering ? (
              <>
                <ChevronRight className="w-4 h-4 shrink-0" style={{ color: T.textLight }} />
                <span className="px-1.5 py-0.5 font-bold text-[13.5px]" style={{ color: T.textHeading }}>
                  Kết quả tìm kiếm ({visibleFiles.length})
                </span>
              </>
            ) : (
              <>
                {currentDomain && (
                  <>
                    <ChevronRight className="w-4 h-4 shrink-0" style={{ color: T.textLight }} />
                    <button
                      type="button"
                      onClick={() => {
                        setTopicPath([])
                        setPage(1)
                      }}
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
                        onClick={() => {
                          setTopicPath(topicPath.slice(0, idx + 1))
                          setPage(1)
                        }}
                        className="px-1.5 py-0.5 rounded-lg hover:bg-black/5 cursor-pointer transition truncate max-w-[200px]"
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

          {/* Right Controls */}
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <div className="relative w-[190px] sm:w-[230px]">
              <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2" style={{ color: T.textLight }} />
              <input
                value={q}
                onChange={(e) => {
                  setQ(e.target.value)
                  setPage(1)
                }}
                placeholder="Tìm văn bản, mã hiệu..."
                className="w-full h-[34px] pl-8 pr-3 rounded-xl border text-[12.5px] outline-none"
                style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.text }}
              />
            </div>

            <div className="w-[132px]">
              <VabSelect
                value={secFilter}
                onChange={(v) => {
                  setSecFilter(v)
                  setPage(1)
                }}
                options={[
                  { value: 'ALL', label: 'Tất cả độ mật' },
                  ...securityLevels.map((s) => ({ value: s.code, label: SEC_SHORT[s.code] || s.name })),
                ]}
                size="sm"
              />
            </div>

            <button
              type="button"
              onClick={loadData}
              disabled={loading}
              className="w-[34px] h-[34px] rounded-xl border flex items-center justify-center cursor-pointer hover:opacity-80 transition"
              style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.textMuted }}
              title="Làm mới"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            </button>

            <button
              type="button"
              onClick={() => setChatOpen((v) => !v)}
              className="h-[34px] px-3 rounded-xl border text-[12.5px] font-bold inline-flex items-center gap-1.5 cursor-pointer transition whitespace-nowrap"
              style={{
                backgroundColor: chatOpen ? T.primaryLight : T.subtleBg,
                borderColor: chatOpen ? T.primary : T.cardBorder,
                color: chatOpen ? T.primary : T.textHeading,
              }}
              title="Mở Trợ lý AI hỏi đáp trực tiếp trên kho tri thức"
            >
              <Sparkles className="w-3.5 h-3.5" style={{ color: T.primary }} />
              <span>Hỏi AI</span>
            </button>

            <button
              type="button"
              onClick={openKbmPortal}
              className="h-[34px] px-3.5 rounded-xl text-[12.5px] font-bold inline-flex items-center gap-1.5 cursor-pointer text-white shadow-sm hover:opacity-95 transition whitespace-nowrap"
              style={{ backgroundColor: T.primary }}
              title="Mở Cổng quản trị kho tri thức độc lập"
            >
              <span>{canManageKb ? 'Quản trị KBM Portal' : 'Mở KBM Portal'}</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* GOOGLE DRIVE LIST VIEW (FOLDERS FIRST, THEN FILES) */}
        <div className="flex-1 min-h-0 overflow-auto">
          <table className="w-full text-left border-collapse">
            <thead className="sticky top-0 z-10">
              <tr
                className="border-b text-[11px] font-bold uppercase tracking-wider"
                style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.textMuted }}
              >
                <th className="py-2.5 pl-5 pr-3">Tên</th>
                <th className="py-2.5 px-3 hidden md:table-cell w-[130px]">Đơn vị</th>
                <th className="py-2.5 px-3 w-[115px]">Độ mật</th>
                <th className="py-2.5 px-3 hidden sm:table-cell w-[115px]">Trạng thái</th>
                <th className="py-2.5 pl-2 pr-4 w-[52px] text-right" />
              </tr>
            </thead>
            <tbody>
              {loading && docs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-12 text-center text-[13px]" style={{ color: T.textMuted }}>
                    Đang tải kho tri thức...
                  </td>
                </tr>
              ) : pagedRows.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-12 text-center">
                    <FileText className="w-8 h-8 mx-auto mb-2 opacity-35" style={{ color: T.textMuted }} />
                    <div className="text-[13.5px] font-semibold" style={{ color: T.textSecondary }}>
                      {isSearchingOrFiltering ? 'Không tìm thấy văn bản phù hợp' : 'Thư mục này chưa có tài liệu'}
                    </div>
                  </td>
                </tr>
              ) : (
                pagedRows.map((row) => {
                  if (row.rowType === 'FOLDER') {
                    const folder = row.data
                    const summaryParts = []
                    if (folder.subCount > 0) summaryParts.push(`${folder.subCount} thư mục`)
                    summaryParts.push(`${folder.fileCount} tài liệu`)
                    return (
                      <tr
                        key={row.key}
                        onClick={() => openFolderRow(folder)}
                        className="cursor-pointer transition-colors hover:bg-black/[0.025] border-b"
                        style={{ borderColor: T.cardBorder }}
                      >
                        <td className="py-3 pl-5 pr-3">
                          <div className="flex items-center gap-3">
                            <div
                              className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
                              style={{ backgroundColor: T.primaryLight, color: T.primary }}
                            >
                              <Folder className="w-4 h-4 fill-current opacity-85" />
                            </div>
                            <div className="min-w-0">
                              <div className="text-[13.5px] font-semibold leading-snug truncate" style={{ color: T.textHeading }}>
                                {folder.name}
                              </div>
                              <div className="text-[11.5px] mt-0.5" style={{ color: T.textMuted }}>
                                {summaryParts.join(' · ')}
                              </div>
                            </div>
                          </div>
                        </td>
                        <td className="py-3 px-3 hidden md:table-cell text-[12px]" style={{ color: T.textLight }}>
                          Thư mục
                        </td>
                        <td className="py-3 px-3 text-[12px]" style={{ color: T.textLight }}>
                          —
                        </td>
                        <td className="py-3 px-3 hidden sm:table-cell text-[12px]" style={{ color: T.textLight }}>
                          —
                        </td>
                        <td className="py-3 pl-2 pr-4 text-right">
                          <span className="inline-flex items-center justify-center w-8 h-8 rounded-lg" style={{ color: T.textLight }}>
                            <ChevronRight className="w-4 h-4" />
                          </span>
                        </td>
                      </tr>
                    )
                  }

                  const doc = row.data
                  const badge = fileBadgeMeta(doc.file_format, doc.file_name)
                  const st = STATUS_META[doc.status] || { label: doc.status || 'Hiệu lực', dot: '#16A34A' }
                  const ownerUnit = (doc.units || []).find((u) => u.relationship_type === 'OWNER_UNIT') || (doc.units || [])[0]
                  return (
                    <tr
                      key={row.key}
                      onClick={() => openDocument(doc)}
                      className="cursor-pointer transition-colors hover:bg-black/[0.025] border-b"
                      style={{ borderColor: T.cardBorder }}
                    >
                      <td className="py-3 pl-5 pr-3 min-w-[240px]">
                        <div className="flex items-start gap-2.5">
                          <span
                            className="mt-0.5 px-1.5 py-0.5 rounded text-[10px] font-extrabold shrink-0 tracking-tight"
                            style={{ backgroundColor: badge.bg, color: badge.color }}
                          >
                            {badge.label}
                          </span>
                          <div className="min-w-0">
                            <div className="text-[13.5px] font-semibold leading-snug line-clamp-1" style={{ color: T.textHeading }}>
                              {doc.title}
                            </div>
                            <div className="text-[11.5px] mt-0.5 flex items-center gap-2 flex-wrap" style={{ color: T.textMuted }}>
                              <span className="font-mono">{doc.doc_code}</span>
                              {doc.version_no > 1 && <span>· v{doc.version_no}</span>}
                              {doc.effective_from && <span>· HL {formatDateVN(doc.effective_from)}</span>}
                            </div>
                          </div>
                        </div>
                      </td>

                      <td className="py-3 px-3 hidden md:table-cell text-[12.5px]" style={{ color: T.textSecondary }}>
                        {ownerUnit ? shortUnit(ownerUnit) : '—'}
                      </td>

                      <td className="py-3 px-3">
                        <SecurityPill code={doc.security_code || doc.security_level} />
                      </td>

                      <td className="py-3 px-3 hidden sm:table-cell">
                        <span className="inline-flex items-center gap-1.5 text-[12px] font-medium whitespace-nowrap" style={{ color: T.textSecondary }}>
                          <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: st.dot }} />
                          {st.label}
                        </span>
                      </td>

                      <td className="py-3 pl-2 pr-4 text-right">
                        <a
                          href={api.kbFileDownloadUrl(doc.doc_id)}
                          target="_blank"
                          rel="noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="inline-flex items-center justify-center w-8 h-8 rounded-lg hover:bg-black/5 transition"
                          style={{ color: T.textMuted }}
                          title="Tải tệp gốc"
                        >
                          <Download className="w-4 h-4" />
                        </a>
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>

        {/* FOOTER: STATUS + PAGINATION (PINNED AT BOTTOM) */}
        <div
          className="px-4 sm:px-5 py-2.5 border-t flex flex-wrap items-center justify-between gap-2 text-[12px] shrink-0"
          style={{ borderColor: T.cardBorder, color: T.textMuted, backgroundColor: T.cardBg }}
        >
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: connected ? '#16A34A' : '#DC2626' }} />
              {connected ? 'Sẵn sàng' : 'Ngoại tuyến'}
            </span>
            <span className="tabular-nums font-semibold">
              {visibleFolders.length > 0 ? `${visibleFolders.length} thư mục · ` : ''}
              {visibleFiles.length} văn bản
            </span>
          </div>

          <div className="flex items-center gap-2">
            <div className="w-[82px]">
              <VabSelect
                value={String(pageSize)}
                onChange={(v) => {
                  setPageSize(Number(v))
                  setPage(1)
                }}
                options={[
                  { value: '10', label: '10 / tr' },
                  { value: '20', label: '20 / tr' },
                  { value: '50', label: '50 / tr' },
                ]}
                size="sm"
              />
            </div>

            <div className="flex items-center gap-1">
              <button
                type="button"
                disabled={safePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="w-7 h-7 rounded-lg border flex items-center justify-center disabled:opacity-35 cursor-pointer"
                style={{ borderColor: T.cardBorder }}
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <span className="px-2 tabular-nums font-semibold" style={{ color: T.textHeading }}>
                {safePage} / {totalPages}
              </span>
              <button
                type="button"
                disabled={safePage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="w-7 h-7 rounded-lg border flex items-center justify-center disabled:opacity-35 cursor-pointer"
                style={{ borderColor: T.cardBorder }}
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
        </div>

        <KbChatPanel
          open={chatOpen}
          onClose={() => setChatOpen(false)}
          currentFolderLabel={currentTopic ? currentTopic.name : currentDomain ? shortDomain(currentDomain) : ''}
          currentDomainCode={currentDomain?.code || null}
          currentTopicCode={currentTopic?.code || null}
          onOpenSourceDoc={onOpenSourceDoc}
        />
      </div>
    </div>
  )
}
