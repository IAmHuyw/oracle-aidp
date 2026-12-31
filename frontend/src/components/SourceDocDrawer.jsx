import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { renderAsync } from 'docx-preview'
import * as XLSX from 'xlsx'
import {
  AlertTriangle,
  ArrowUpRight,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Highlighter,
  Download,
  FileText,
  Loader2,
  Maximize2,
  Minimize2,
  PanelLeftClose,
  PanelLeftOpen,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import { T, useTheme } from '../lib/theme'
import { kbmApi } from '../lib/kbmApi'
import { api } from '../lib/api'
import { clearDomHighlight, highlightInDom, matchingRows, quoteParts, scrollToPlace } from '../lib/quoteLocator'
import { WeakNotice } from './Citations'
import PdfHighlightViewer from './PdfHighlightViewer'

const DOCK_MIN_WIDTH = 1180

const LOCATE_TEXT = {
  exact: (page) => `Đã tô vàng đoạn trích trong tệp gốc${page ? ` ở trang ${page}` : ''}`,
  approx: (page) => `Bản scan khó đọc: đã tô vị trí khớp gần đúng${page ? ` ở trang ${page}` : ''}`,
  'no-text': () => 'Trang này là ảnh chụp, không có lớp chữ để tô. Hãy so bằng mắt với đoạn trích ở trên.',
  missing: () => 'Chưa tìm thấy đúng câu này trong tệp gốc. Đang mở trang được dẫn.',
  unavailable: () => 'Không mở được tệp gốc nên chưa chỉ ra được vị trí câu này.',
}

/** What the answer says next to what the source says, and steps through the answer's citations. */
function QuoteCard({ citation, located, onPick }) {
  const siblings = citation.siblings || []
  const at = siblings.findIndex((c) => c.index === citation.index)
  const step = (d) => onPick({ ...siblings[at + d], siblings })
  const found = located?.status === 'exact' || located?.status === 'approx'
  return (
    <div className="px-4 py-3 space-y-2 shrink-0" style={{ backgroundColor: T.cardBg, borderBottom: `1px solid ${T.cardBorder}` }}>
      <div className="flex items-center justify-between gap-2">
        <div className="text-xs font-bold truncate" style={{ color: T.textHeading }}>
          Nguồn [{citation.index}]{citation.section_title ? ` · ${citation.section_title}` : ''}
        </div>
        {siblings.length > 1 && (
          <div className="flex items-center gap-1 shrink-0 text-xs font-bold tabular-nums" style={{ color: T.textSecondary }}>
            <button type="button" aria-label="Trích dẫn trước" title="Trích dẫn trước" disabled={at <= 0} onClick={() => step(-1)} className="p-1 rounded-md border cursor-pointer disabled:opacity-35" style={{ borderColor: T.cardBorder }}>
              <ChevronLeft className="w-3.5 h-3.5" />
            </button>
            <span className="px-1">
              {at + 1}/{siblings.length}
            </span>
            <button type="button" aria-label="Trích dẫn sau" title="Trích dẫn sau" disabled={at >= siblings.length - 1} onClick={() => step(1)} className="p-1 rounded-md border cursor-pointer disabled:opacity-35" style={{ borderColor: T.cardBorder }}>
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>
        )}
      </div>
      <div className="grid sm:grid-cols-2 gap-2.5 text-[12.5px] leading-relaxed">
        <div>
          <div className="text-xs font-semibold" style={{ color: T.textMuted }}>
            Câu trả lời nói
          </div>
          <div className="max-h-24 overflow-y-auto" style={{ color: T.textBody }}>
            {citation.claim}
          </div>
        </div>
        <div>
          <div className="text-xs font-semibold" style={{ color: T.textMuted }}>
            Tài liệu ghi
          </div>
          <div className="max-h-24 overflow-y-auto whitespace-pre-line pl-2" style={{ color: T.textHeading, borderLeft: '3px solid #eab308' }}>
            {citation.quote ||
              (citation.verified ? 'Ý này nhắc tới chính văn bản đang mở.' : 'Không có câu nào trong đoạn này khớp với ý bên trái.')}
          </div>
        </div>
      </div>
      <WeakNotice citation={citation} />
      {citation.quote && (
        <div className="flex items-center gap-1.5 text-xs font-semibold" role="status" style={{ color: found ? T.success : T.textSecondary }}>
          {!located ? (
            <>
              <Loader2 className="w-3.5 h-3.5 animate-spin" /> Đang tìm câu này trong tệp gốc...
            </>
          ) : (
            <>
              {found ? <Highlighter className="w-3.5 h-3.5 shrink-0" /> : <AlertTriangle className="w-3.5 h-3.5 shrink-0" />}
              {LOCATE_TEXT[located.status](located.page)}
            </>
          )}
        </div>
      )}
    </div>
  )
}

/** Excel stores dates as day counts; write them out the way the search index does. */
function showDates(sheet) {
  for (const cell of Object.values(sheet)) {
    if (cell?.t !== 'n' || !cell.z || !XLSX.SSF.is_date(cell.z)) continue
    cell.v = XLSX.SSF.format('yyyy-mm-dd hh:mm:ss', cell.v).replace(' 00:00:00', '')
    cell.t = 's'
  }
}

function useWideScreen() {
  const query = `(min-width: ${DOCK_MIN_WIDTH}px)`
  const [wide, setWide] = useState(() => window.matchMedia(query).matches)
  useEffect(() => {
    const media = window.matchMedia(query)
    const onChange = () => setWide(media.matches)
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [query])
  return wide
}

/**
 * Wide Executive Source Document Viewer:
 * - Renders the REAL original binary file from MinIO via authenticated KBM proxy:
 *   - PDF: pdf.js pages with highlight boxes
 *   - DOCX: faithful Microsoft Word page-by-page layout via `docx-preview` (tables, fonts, logos, headers, footers)
 *   - XLSX/XLS: multi-sheet spreadsheet viewer via SheetJS (`xlsx`)
 *   - TXT: direct original text file viewer
 * - Left collapsible outline sidebar jumps straight to the matching page or section.
 * - Opened from a citation, it docks beside the chat and highlights the citation's exact quote.
 */
const emptyPolicies = []

export default function SourceDocDrawer({ docState: opened, policies = emptyPolicies, onClose, embedded = false, hub = false }) {
  const { isDark } = useTheme()
  // Stepping through citations replaces what was opened, until something else is opened
  const [stepped, setStepped] = useState(null)
  const docState = stepped?.from === opened ? stepped.citation : opened
  const isCitation = Boolean(docState?.index)
  const quote = isCitation ? docState.quote : ''
  const wide = useWideScreen()
  const [page, setPage] = useState(1)
  const [activeTitle, setActiveTitle] = useState('')
  const [activeContent, setActiveContent] = useState('')
  const [showSidebar, setShowSidebar] = useState(true)
  const [expanded, setExpanded] = useState(false)
  const docked = isCitation && wide && !expanded
  const [located, setLocated] = useState(null) // { status, page } of the quote in the original file
  const [quoteSheet, setQuoteSheet] = useState(-1)
  const [quoteRows, setQuoteRows] = useState([])
  const [pdfUnreadable, setPdfUnreadable] = useState(false)
  const [zoom, setZoom] = useState(90)

  // KBM document metadata & outline chunks
  const docKey = docState ? `${docState.doc_id || 'legacy'}:${docState.version_id || ''}` : ''
  const [loadedDoc, setLoadedDoc] = useState(null) // { key, ...metadata }
  // Metadata of the previous document must not decide how the next one is shown
  const kbmDoc = loadedDoc?.key === docKey ? loadedDoc : null
  const [kbmChunks, setKbmChunks] = useState([])
  const [kbmOutlineLoading, setKbmOutlineLoading] = useState(false)
  const [activeOutlineKey, setActiveOutlineKey] = useState('')

  // Binary file rendering states (DOCX / XLSX / TXT)
  const [fileLoading, setFileLoading] = useState(false)
  const [fileError, setFileError] = useState('')
  const [txtContent, setTxtContent] = useState('')
  const [xlsxSheets, setXlsxSheets] = useState([]) // [{ name, rows }]
  const [activeSheetIdx, setActiveSheetIdx] = useState(0)
  const [docxRenderTick, setDocxRenderTick] = useState(0)
  const [pdfHighlightSpec, setPdfHighlightSpec] = useState(null)
  const [pdfNumPages, setPdfNumPages] = useState(0)

  const docxHostRef = useRef(null)
  const docxScrollRef = useRef(null)
  const lastHighlightRef = useRef({ el: null, timer: null, prevBg: '', prevRadius: '' })
  const txtHostRef = useRef(null)
  const loadedKeyRef = useRef(null)
  const autoJumpedDocRef = useRef(null)

  const isKbm = Boolean(docState?.doc_id)

  useEffect(() => {
    if (!docState) return
    const pno = Number(docState.page) || 1
    setPage(pno)
    setLocated(null)
    setQuoteRows([])
    autoJumpedDocRef.current = null

    // Another citation of the same document keeps the open file and only moves the highlight
    const sameDoc = loadedKeyRef.current === docKey
    loadedKeyRef.current = docKey
    if (!sameDoc) {
      setActiveOutlineKey('')
      setZoom(90)
      setFileError('')
      setTxtContent('')
      setXlsxSheets([])
      setActiveSheetIdx(0)
      setDocxRenderTick(0)
      setPdfNumPages(0)
      setPdfUnreadable(false)
      setShowSidebar(!embedded && !docState.index)
    }

    const hasCitationTarget = Boolean(docState.full_content || docState.excerpt || pno > 1)
    setPdfHighlightSpec(
      hasCitationTarget
        ? {
            key: `init-${docState.doc_id || 'legacy'}-${pno}-${Date.now()}`,
            page: pno,
            title: docState.title || '',
            excerpt: docState.excerpt || '',
            content: docState.full_content || '',
            quote: docState.index ? quoteParts(docState) : [],
          }
        : null
    )

    if (docState.doc_id) {
      setActiveTitle(docState.title || docState.file_name || 'Văn bản Kho tri thức')
      setActiveContent(docState.index ? '' : docState.full_content || docState.excerpt || '')
      if (sameDoc) return
      setKbmChunks([])
      if (hub) {
        let cancelled = false
        let blobUrl
        kbmApi.fetchFileBlob(docState.doc_id, docState.version_id).then(file => {
          blobUrl = file.blobUrl
          if (cancelled) return URL.revokeObjectURL(blobUrl)
          setLoadedDoc({
            key: docKey, blobUrl, mime_type: file.contentType,
            file_name: file.fileName || docState.title,
          })
        }).catch(err => {
          if (cancelled) return
          setLoadedDoc({ key: docKey, unavailable: true })
          setFileError(err.message)
        })
        return () => {
          cancelled = true
          if (blobUrl) URL.revokeObjectURL(blobUrl)
        }
      }
      setKbmOutlineLoading(true)
      const current = () => loadedKeyRef.current === docKey
      api
        .previewKbChunks(docState.doc_id, docState.version_id)
        .then((res) => {
          if (!current()) return
          setLoadedDoc({ ...res.document, key: docKey })
          setKbmChunks(res.chunks || [])
        })
        .catch((err) => {
          if (!current()) return
          setLoadedDoc({ key: docKey, unavailable: true })
          setFileError(err?.message || 'Không mở được tài liệu này.')
        })
        .finally(() => {
          if (current()) setKbmOutlineLoading(false)
        })
      return
    }

    setKbmChunks([])
    const matched =
      (docState.title && policies.find((a) => a.title === docState.title)) ||
      (docState.code && policies.find((a) => a.title.startsWith(docState.code))) ||
      policies.find((a) => Number(a.page) === pno)
    setActiveTitle(docState.title || matched?.title || `Quy định VietABank · Trang ${pno}`)
    setActiveContent(docState.full_content || docState.excerpt || matched?.content || '')
  }, [docState, docKey, policies, hub])

  useEffect(() => {
    if (!opened) loadedKeyRef.current = null
    // A new version of the document may have been read since: ask again next time
    if (!opened) setLoadedDoc(null)
  }, [opened])

  useEffect(() => {
    if (!fileError) return
    setLocated({ status: 'unavailable' })
    loadedKeyRef.current = null // the next citation tries again
  }, [fileError])

  useEffect(() => {
    document.documentElement.classList.toggle('vab-doc-docked', docked)
    return () => document.documentElement.classList.remove('vab-doc-docked')
  }, [docked])

  useEffect(() => {
    if (!docState || embedded) return
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      if (lastHighlightRef.current.timer) clearTimeout(lastHighlightRef.current.timer)
    }
  }, [docState, onClose, embedded])

  const fileName = useMemo(() => {
    if (!isKbm) return 'Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf'
    return docState?.file_name || kbmDoc?.file_name || (hub ? docState.title : `${docState?.doc_code || 'van-ban'}.pdf`)
  }, [isKbm, docState, kbmDoc, hub])

  const mimeType = useMemo(() => {
    if (!isKbm) return 'application/pdf'
    return String(docState?.mime_type || kbmDoc?.mime_type || '').toLowerCase()
  }, [isKbm, docState, kbmDoc])

  const fileKind = useMemo(() => {
    if (!isKbm) return 'PDF'
    if (hub && !kbmDoc) return null
    // Citations carry no file name; wait for the metadata instead of guessing PDF
    if (!docState?.file_name && !docState?.mime_type && !kbmDoc) return null
    if (kbmDoc?.unavailable) return 'ERROR'
    if (pdfUnreadable) return 'TEXT'
    if (hub && mimeType.startsWith('text/')) return 'TXT'
    const lower = String(fileName || '').toLowerCase()
    if (lower.endsWith('.pdf') || mimeType.includes('pdf')) return 'PDF'
    if (lower.endsWith('.docx') || mimeType.includes('wordprocessingml')) return 'DOCX'
    if (lower.endsWith('.xlsx') || lower.endsWith('.xls') || mimeType.includes('sheet') || mimeType.includes('excel')) {
      return 'XLSX'
    }
    if (lower.endsWith('.txt') || mimeType.includes('text/plain')) return 'TXT'
    return 'PDF'
  }, [isKbm, fileName, mimeType, docState, kbmDoc, pdfUnreadable, hub])

  const downloadUrl = useMemo(() => {
    if (!docState) return ''
    if (hub) return kbmDoc?.blobUrl || ''
    return isKbm ? api.kbFileDownloadUrl(docState.doc_id, docState.version_id) : '/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf'
  }, [docState, isKbm, hub, kbmDoc])

  // Build deduplicated, clean heading outline from KBM chunks (merging "(Phần 2..N)" sub-chunks)
  const kbmOutline = useMemo(() => {
    if (!kbmChunks.length) return []
    const items = []
    for (let idx = 0; idx < kbmChunks.length; idx++) {
      const ch = kbmChunks[idx]
      const rawTitle = String(ch.section_title || `Mục #${idx + 1}`).trim()
      const baseTitle = rawTitle.replace(/\s*\(Phần\s+\d+\)\s*$/i, '').trim() || rawTitle
      const prev = items[items.length - 1]
      if (prev && prev.baseTitle === baseTitle) {
        prev.partCount += 1
        continue
      }

      // Display clean label (shorten "CHƯƠNG II — Điều 4. ..." -> "Điều 4. ...")
      const displayLabel = baseTitle.replace(/^CHƯƠNG\s+[IVXLC\d]+\s*[—\-–]\s*(?=Điều\s+\d)/i, '').trim() || baseTitle

      let level = 1
      if (/^(?:CHƯƠNG|Chương|PHẦN|Phần|PHỤ\s+LỤC|Phụ\s+lục)\b/i.test(baseTitle) && !/—\s*Điều/i.test(baseTitle)) {
        level = 0
      } else if (/^[IVXLC]{1,5}\.\s+/i.test(baseTitle)) {
        level = 0
      } else if (/^(?:\d{1,2}\.\d{1,2}|[a-z]\.)\s*/.test(displayLabel)) {
        level = 2
      } else if (/^Phần mở đầu$/i.test(baseTitle)) {
        level = 0
      }

      items.push({
        key: `${ch.chunk_id || idx}-${items.length}`,
        baseTitle,
        displayLabel,
        page: Number(ch.page_number) || 1,
        level,
        partCount: 1,
        chunk: ch,
      })
    }
    return items
  }, [kbmChunks])

  const hasTopLevelOutline = useMemo(() => kbmOutline.some((it) => it.level === 0), [kbmOutline])

  const highlightDocxElement = useCallback((el) => {
    const prev = lastHighlightRef.current
    if (prev.timer) clearTimeout(prev.timer)
    if (prev.el) {
      prev.el.style.backgroundColor = prev.prevBg || ''
      prev.el.style.borderRadius = prev.prevRadius || ''
    }
    const prevBg = el.style.backgroundColor
    const prevRadius = el.style.borderRadius
    el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    el.style.backgroundColor = '#FEF08A'
    el.style.borderRadius = '4px'
    el.style.transition = 'background-color 0.35s ease'
    const timer = setTimeout(() => {
      el.style.backgroundColor = prevBg || ''
      el.style.borderRadius = prevRadius || ''
    }, 2200)
    lastHighlightRef.current = { el, timer, prevBg, prevRadius }
  }, [])

  const scrollToDocxSection = useCallback(
    (baseTitle, fallbackContent = '') => {
      if (!docxHostRef.current) return false
      const norm = (s) =>
        String(s || '')
          .replace(/\u00a0/g, ' ')
          .replace(/\s+/g, ' ')
          .trim()
          .toLowerCase()

      const fullNorm = norm(baseTitle)
      if (fullNorm === 'phần mở đầu') {
        if (docxScrollRef.current) {
          docxScrollRef.current.scrollTo({ top: 0, behavior: 'smooth' })
        }
        return true
      }

      // Strip "CHƯƠNG X — " and Word auto-numbering prefix ("1. ", "2.1. ", "I. ", "a. ") since CSS ::before isn't in textContent
      const strippedNorm = norm(
        String(baseTitle || '')
          .replace(/^CHƯƠNG\s+[IVXLC\d]+\s*[—\-–]\s*/i, '')
          .replace(/^(?:[IVXLC]{1,5}\.|[a-zA-Z]\.|\d{1,2}(?:\.\d{1,2})*\.?)\s+/, '')
      )

      const contentLines = String(fallbackContent || '')
        .split('\n')
        .map((l) => norm(l))
        .filter((l) => l.length >= 12)
      const fallbackLine = (contentLines[1] || contentLines[0] || '').slice(0, 48)

      const candidates = Array.from(docxHostRef.current.querySelectorAll('p, h1, h2, h3, h4, td'))
      const isTocNode = (el, txt) => {
        if (el.closest('[class*="toc" i]')) return true
        if (el.querySelector('a[href^="#"]')) return true
        if (/(?:\.{3,}|…{2,})\s*\d{1,4}\s*$/.test(txt)) return true
        return false
      }

      let bestEl = null
      let bestScore = -1

      const tryMatch = (needle, baseBonus) => {
        if (!needle || needle.length < 3 || needle === 'phần mở đầu') return
        const shortNeedle = needle.slice(0, 55)
        for (const el of candidates) {
          const txt = norm(el.textContent)
          if (!txt || txt.length > 420 || isTocNode(el, txt)) continue
          let score = -1
          if (txt === needle) {
            score = baseBonus + 100
          } else if (txt.startsWith(shortNeedle) && txt.length <= shortNeedle.length + 50) {
            score = baseBonus + 80
          } else if (txt.includes(shortNeedle)) {
            // Prefer tighter heading nodes over long body paragraphs/cells
            score = baseBonus + Math.max(10, 55 - Math.floor((txt.length - shortNeedle.length) / 8))
          }
          if (score > bestScore) {
            bestScore = score
            bestEl = el
          }
        }
      }

      tryMatch(fullNorm, 20)
      if (strippedNorm && strippedNorm !== fullNorm) {
        tryMatch(strippedNorm, 15)
      }
      if (!bestEl && fallbackLine) {
        tryMatch(fallbackLine, 0)
      }

      if (bestEl) {
        highlightDocxElement(bestEl)
        return true
      }
      return false
    },
    [highlightDocxElement]
  )

  // Highlight matching outline entry when opening from an AI citation
  useEffect(() => {
    if (!kbmOutline.length) return
    const targetTitle = String(docState?.section_title || docState?.title || '').replace(/\s*\(Phần\s+\d+\)\s*$/i, '').trim().toLowerCase()
    const targetPage = Number(docState?.page) || 0
    const found =
      (targetTitle && kbmOutline.find((it) => it.baseTitle.toLowerCase() === targetTitle)) ||
      (targetPage > 1 && kbmOutline.find((it) => it.page === targetPage)) ||
      kbmOutline[0]
    if (found) setActiveOutlineKey(found.key)
  }, [kbmOutline, docState?.section_title, docState?.title, docState?.page])

  // Auto-scroll & highlight inside rendered DOCX when opened directly from an AI citation
  useEffect(() => {
    if (fileKind !== 'DOCX' || docxRenderTick === 0 || !docState) return
    if (autoJumpedDocRef.current === docState || quote) return
    const hasCitationTarget = Boolean(
      docState.full_content || docState.excerpt || (Number(docState.page) || 0) > 1
    )
    if (!hasCitationTarget) return

    const targetTitle = String(docState.title || '').replace(/\s*\(Phần\s+\d+\)\s*$/i, '').trim()
    const matchedOutline =
      (targetTitle && kbmOutline.find((it) => it.baseTitle.toLowerCase() === targetTitle.toLowerCase())) ||
      ((Number(docState.page) || 0) > 1 && kbmOutline.find((it) => it.page === Number(docState.page))) ||
      null

    const titleToJump = matchedOutline?.baseTitle || targetTitle
    const fallbackText = docState.full_content || docState.excerpt || matchedOutline?.chunk?.content || ''
    if (!titleToJump && !fallbackText) return

    autoJumpedDocRef.current = docState
    requestAnimationFrame(() => {
      scrollToDocxSection(titleToJump, fallbackText)
    })
  }, [fileKind, docxRenderTick, docState, quote, kbmOutline, scrollToDocxSection])

  const extractedText = useMemo(() => kbmChunks.map((c) => c.content).join('\n\n'), [kbmChunks])

  // Highlight the citation's quote in Word files, plain text and the extracted text of an unreadable PDF
  useEffect(() => {
    if (!quote) return
    const root = fileKind === 'DOCX' ? docxHostRef.current : txtHostRef.current
    const ready = { DOCX: docxRenderTick > 0, TXT: Boolean(txtContent), TEXT: Boolean(extractedText) }[fileKind]
    if (!ready || !root) return
    const target = highlightInDom(root, quoteParts(docState))
    setLocated({ status: target ? 'exact' : 'missing' })
    if (target) requestAnimationFrame(() => scrollToPlace(root.closest('[data-doc-scroll]'), target))
    return () => clearDomHighlight(root)
  }, [quote, fileKind, docxRenderTick, txtContent, extractedText, docState])

  // Highlight the citation's rows in Excel files, on the cited sheet first
  useEffect(() => {
    if (!quote || fileKind !== 'XLSX' || !xlsxSheets.length) return
    const cited = (Number(docState.page) || 1) - 1
    const order = xlsxSheets.map((_, i) => i).sort((a, b) => (b === cited) - (a === cited))
    const sheet = order.find((i) => matchingRows(xlsxSheets[i].rows, quote).length)
    setQuoteRows(sheet === undefined ? [] : matchingRows(xlsxSheets[sheet].rows, quote))
    setQuoteSheet(sheet ?? -1)
    setActiveSheetIdx(sheet ?? Math.max(0, Math.min(cited, xlsxSheets.length - 1)))
    setLocated({ status: sheet === undefined ? 'missing' : 'exact' })
  }, [quote, fileKind, xlsxSheets, docState])

  const scrollRowRef = useCallback((el) => el?.scrollIntoView({ block: 'center' }), [])

  // Fetch & render the REAL original binary file from MinIO for DOCX / XLSX / TXT
  useEffect(() => {
    if (!docState?.doc_id || !['DOCX', 'XLSX', 'TXT'].includes(fileKind)) return
    let cancelled = false
    setFileLoading(true)
    setFileError('')

    fetch(downloadUrl, { credentials: 'include' })
      .then(async (res) => {
        if (!res.ok) throw new Error(`Không tải được tệp gốc (HTTP ${res.status})`)
        if (fileKind === 'TXT') {
          const text = await res.text()
          if (!cancelled) setTxtContent(text)
          return
        }
        const buf = await res.arrayBuffer()
        if (cancelled) return

        if (fileKind === 'DOCX') {
          if (docxHostRef.current) {
            docxHostRef.current.innerHTML = ''
            await renderAsync(buf, docxHostRef.current, null, {
              className: 'vab-docx',
              inWrapper: true,
              ignoreWidth: false,
              ignoreHeight: false,
              ignoreFonts: false,
              breakPages: true,
              ignoreLastRenderedPageBreak: false,
              experimental: false,
              trimXmlWhitespace: true,
              useBase64URL: true,
              renderHeaders: true,
              renderFooters: true,
              renderFootnotes: true,
              renderEndnotes: true,
            })
            if (!cancelled) setDocxRenderTick((t) => t + 1)
          }
        } else if (fileKind === 'XLSX') {
          const wb = XLSX.read(buf, { type: 'array', cellNF: true })
          const sheets = wb.SheetNames.map((name) => {
            const ws = wb.Sheets[name]
            showDates(ws)
            const rows = XLSX.utils.sheet_to_json(ws, { header: 1, defval: '' })
            return { name, rows }
          })
          if (!cancelled) {
            setXlsxSheets(sheets)
            setActiveSheetIdx(0)
          }
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setFileError(err?.message || 'Không thể hiển thị tệp gốc.')
        }
      })
      .finally(() => {
        if (!cancelled) setFileLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [docState?.doc_id, fileKind, downloadUrl])

  if (!docState) return null

  // A file that arrives but cannot be parsed is damaged; anything else is a failed request
  const handlePdfError = (damaged) => (damaged ? setPdfUnreadable(true) : setFileError('Không tải được tệp PDF gốc. Vui lòng thử lại.'))

  const pickCitation = (citation) => setStepped({ from: opened, citation })

  const maxPage = isKbm
    ? Math.max(1, pdfNumPages || Number(docState.page_count) || Number(kbmDoc?.page_count) || page)
    : Math.max(1, pdfNumPages || 1, ...policies.map((a) => Number(a.page) || 1), page)

  const pdfUrl = hub ? `${downloadUrl}#page=${page}` : isKbm
    ? api.kbFileUrl(docState.doc_id, page, docState.version_id)
    : `/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf#page=${page}&navpanes=0&view=FitH`

  const handleSelectArticle = (art) => {
    const pno = Number(art.page) || 1
    setPage(pno)
    setActiveTitle(art.title)
    setActiveContent(art.content || '')
    setPdfHighlightSpec({
      key: `art-${art.title}-${Date.now()}`,
      page: pno,
      title: art.title,
      content: art.content || '',
    })
  }

  const handleSelectOutlineItem = (item) => {
    setActiveOutlineKey(item.key)
    const pno = Number(item.page) || 1
    setPage(pno)

    // PDF: scroll smoothly to the matching section and highlight it in translucent yellow
    if (fileKind === 'PDF') {
      setPdfHighlightSpec({
        key: `${item.key}-${Date.now()}`,
        page: pno,
        title: item.baseTitle,
        content: item.chunk?.content || '',
      })
      return
    }

    // XLSX: jump directly to matching sheet tab
    if (fileKind === 'XLSX' && xlsxSheets.length > 0) {
      const targetSheet = Math.max(0, Math.min(xlsxSheets.length - 1, pno - 1))
      setActiveSheetIdx(targetSheet)
      return
    }

    // DOCX: jump straight to the matching body heading inside rendered Word pages (skipping TOC entries)
    if (fileKind === 'DOCX') {
      scrollToDocxSection(item.baseTitle, item.chunk?.content || '')
    }
  }

  const activeSheet = xlsxSheets[activeSheetIdx] || null
  const isQuoteRow = (i) => activeSheetIdx === quoteSheet && quoteRows.includes(i)

  const viewer = (
    <div
      className={
        embedded ? 'h-full min-w-0' : docked
          ? 'fixed inset-y-0 right-0 z-50 w-[46vw]'
          : 'fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-[2px] flex items-center justify-center p-2 sm:p-4'
      }
      role="presentation"
      onClick={docked ? undefined : onClose}
    >
      {/* Clean Word paper styles scoped inside the DOCX viewer */}
      <style>{`
        .vab-docx-wrapper {
          background: transparent !important;
          padding: 20px 16px 36px !important;
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 18px;
        }
        .vab-docx-wrapper > section.vab-docx {
          background: #ffffff !important;
          color: #111827 !important;
          box-shadow: 0 8px 28px rgba(0, 0, 0, 0.35) !important;
          border-radius: 4px;
          margin-bottom: 0 !important;
        }
        .vab-docx-wrapper table {
          border-collapse: collapse;
        }
      `}</style>

      <div
        role={embedded ? 'region' : 'dialog'}
        aria-modal={embedded ? undefined : !docked}
        aria-label={activeTitle || 'Trình xem tài liệu nguồn'}
        className={embedded ? 'flex flex-col overflow-hidden w-full h-full' : `shadow-2xl border flex flex-col overflow-hidden ${docked ? 'w-full h-full' : 'rounded-2xl fade-up transition-all duration-200'} ${
          docked
            ? ''
            : expanded
            ? 'w-[98vw] h-[96vh] max-w-none'
            : 'w-[96vw] lg:w-[92vw] max-w-[1320px] h-[92vh]'
        }`}
        style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Top Header */}
        <div
          className="px-4 sm:px-5 py-3 flex items-center justify-between gap-3 shrink-0"
          style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
        >
          <div className="flex items-center gap-2.5 min-w-0">
            <span
              className="w-8 h-8 rounded-[10px] flex items-center justify-center shrink-0"
              style={{ backgroundColor: T.primaryLight, color: isDark ? '#93c5fd' : T.primary }}
            >
              <BookOpen className="w-4 h-4" />
            </span>
            <div className="min-w-0">
              <div className="font-extrabold text-[13.5px] sm:text-[14px] truncate" style={{ color: T.textHeading }}>
                {activeTitle}
              </div>
              <div className="text-xs truncate" style={{ color: T.textMuted }}>
                {fileName !== activeTitle && fileName}
                {fileKind === 'PDF'
                  ? ` · PDF gốc · Trang ${page} / ${maxPage}`
                  : fileKind === 'DOCX'
                    ? ` · Tài liệu Word gốc (${maxPage} trang)`
                    : fileKind === 'XLSX'
                      ? ` · Bảng tính Excel gốc (${xlsxSheets.length} trang tính)`
                      : fileKind === 'TEXT'
                        ? ' · Nội dung chữ đã trích xuất'
                        : fileKind === 'TXT' && hub
                          ? ' · Nội dung văn bản'
                          : fileKind === 'TXT' ? ' · Tệp văn bản gốc' : ''}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            {!embedded && <button
              type="button"
              onClick={() => setShowSidebar((s) => !s)}
              title={showSidebar ? 'Ẩn mục lục để xem rộng hơn' : 'Hiện mục lục & trích dẫn'}
              className={`${docked ? 'hidden' : 'hidden lg:inline-flex'} items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition cursor-pointer hover:opacity-90`}
              style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
            >
              {showSidebar ? <PanelLeftClose className="w-3.5 h-3.5" /> : <PanelLeftOpen className="w-3.5 h-3.5" />}
              <span>{showSidebar ? 'Ẩn mục lục' : 'Hiện mục lục'}</span>
            </button>}

            {!embedded && <button
              type="button"
              onClick={() => setExpanded((e) => !e)}
              title={expanded ? 'Thu gọn khung xem' : 'Phóng to toàn màn hình'}
              aria-label={expanded ? 'Thu gọn khung xem' : 'Phóng to toàn màn hình'}
              className="hidden sm:inline-flex p-1.5 rounded-lg border transition cursor-pointer hover:opacity-90"
              style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
            >
              {expanded ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
            </button>}

            {fileKind === 'PDF' && (
              <a
                href={pdfUrl}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition hover:opacity-90"
                style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
              >
                <span className="hidden md:inline">Mở tab mới</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </a>
            )}

            {downloadUrl && <a
              href={downloadUrl}
              download={fileName}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-white transition hover:opacity-90"
              style={{ backgroundColor: T.primary }}
              title={`Tải tệp gốc (${fileName})`}
            >
              <Download className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">{hub && fileKind === 'TXT' ? 'Tải văn bản' : 'Tải tệp gốc'}</span>
            </a>}

            {!embedded && <button
              type="button"
              aria-label="Đóng tài liệu"
              title="Đóng (Esc)"
              onClick={onClose}
              className="p-1.5 rounded-lg transition cursor-pointer hover:opacity-80"
              style={{ backgroundColor: T.warmBg, color: T.textMuted }}
            >
              <X className="w-4 h-4" />
            </button>}
          </div>
        </div>

        {/* Main Split Body */}
        <div className="flex-1 min-h-0 flex flex-col lg:flex-row overflow-hidden">
          {/* LEFT PANEL: Highlighted Excerpt + Document Outline */}
          {showSidebar && !docked && (
            <div
              className="w-full lg:w-[300px] xl:w-[330px] shrink-0 flex flex-col overflow-hidden border-b lg:border-b-0 lg:border-r max-h-[32vh] lg:max-h-none"
              style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
            >
              {activeContent && (
                <div
                  className="p-3.5 sm:p-4 shrink-0 max-h-[45%] overflow-y-auto"
                  style={{ borderBottom: `1px solid ${T.cardBorder}` }}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span
                      className="inline-flex items-center gap-1 text-xs font-bold uppercase tracking-wider px-2 py-0.5 rounded-md"
                      style={{ backgroundColor: T.primaryLight, color: isDark ? '#93c5fd' : T.primary }}
                    >
                      <FileText className="w-3 h-3" /> Đoạn trích dẫn đối chiếu
                    </span>
                    <span className="text-xs font-bold tabular-nums" style={{ color: T.textMuted }}>
                      Tr.{page}
                    </span>
                  </div>
                  <div
                    className="text-[12px] leading-relaxed whitespace-pre-line pl-3 pr-2 py-2 rounded-r-lg"
                    style={{
                      color: T.textHeading,
                      borderLeft: `3px solid ${T.primary}`,
                      backgroundColor: T.cardBg,
                    }}
                  >
                    {activeContent}
                  </div>
                </div>
              )}

              {/* Outline */}
              {isKbm ? (
                <div className="hidden lg:flex flex-col flex-1 min-h-0 overflow-hidden">
                  <div
                    className="px-4 py-2 text-xs font-bold uppercase tracking-wider shrink-0"
                    style={{ color: T.textMuted, borderBottom: `1px solid ${T.divider}` }}
                  >
                    Mục lục văn bản ({kbmOutline.length})
                  </div>
                  <div className="flex-1 overflow-y-auto p-2 space-y-0.5">
                    {kbmOutlineLoading ? (
                      <div className="py-8 flex items-center justify-center gap-2 text-[12px]" style={{ color: T.textMuted }}>
                        <Loader2 className="w-3.5 h-3.5 animate-spin" /> Đang tải mục lục...
                      </div>
                    ) : kbmOutline.length === 0 ? (
                      <div className="py-6 px-3 text-center text-[12px]" style={{ color: T.textMuted }}>
                        Không có mục lục chi tiết.
                      </div>
                    ) : (
                      kbmOutline.map((item) => {
                        const isSel = item.key === activeOutlineKey
                        const indentClass =
                          item.level === 2
                            ? 'pl-6 pr-2.5'
                            : item.level === 1 && hasTopLevelOutline
                              ? 'pl-4 pr-2.5'
                              : 'px-2.5'
                        return (
                          <button
                            key={item.key}
                            type="button"
                            title={item.baseTitle}
                            onClick={() => handleSelectOutlineItem(item)}
                            className={`w-full text-left ${indentClass} py-1.5 rounded-xl transition flex items-start justify-between gap-2 cursor-pointer hover:opacity-90`}
                            style={{
                              backgroundColor: isSel ? T.primaryLight : 'transparent',
                              color: isSel ? (isDark ? '#93c5fd' : T.primary) : T.textBody,
                            }}
                          >
                            <div
                              className={`min-w-0 flex-1 text-xs line-clamp-2 ${
                                item.level === 0 ? 'font-bold' : item.level === 1 ? 'font-medium' : 'font-normal opacity-90'
                              }`}
                            >
                              {item.displayLabel}
                            </div>
                            <span
                              className="text-xs font-bold px-1.5 py-0.5 rounded-md shrink-0 tabular-nums"
                              style={{
                                backgroundColor: isSel
                                  ? isDark
                                    ? 'rgba(147,197,253,0.16)'
                                    : 'rgba(30,68,133,0.12)'
                                  : T.cardBg,
                                color: isSel ? (isDark ? '#bfdbfe' : T.primary) : T.textMuted,
                              }}
                            >
                              {fileKind === 'XLSX' ? `Sh.${item.page}` : `Tr.${item.page}`}
                            </span>
                          </button>
                        )
                      })
                    )}
                  </div>
                </div>
              ) : (
                policies.length > 0 && (
                  <div className="hidden lg:flex flex-col flex-1 min-h-0 overflow-hidden">
                    <div
                      className="px-4 py-2 text-xs font-bold uppercase tracking-wider shrink-0"
                      style={{ color: T.textMuted, borderBottom: `1px solid ${T.divider}` }}
                    >
                      Mục lục văn bản ({policies.length} điều khoản)
                    </div>
                    <div className="flex-1 overflow-y-auto p-2 space-y-1">
                      {policies.map((art) => {
                        const isSel = art.title === activeTitle
                        const code = art.title.split('.')[0]
                        const rest = art.title.slice(code.length + 1).trim()
                        return (
                          <button
                            key={art.title}
                            type="button"
                            onClick={() => handleSelectArticle(art)}
                            className="w-full text-left px-2.5 py-2 rounded-xl transition flex items-start justify-between gap-2 cursor-pointer"
                            style={{
                              backgroundColor: isSel ? T.primaryLight : 'transparent',
                              color: isSel ? (isDark ? '#93c5fd' : T.primary) : T.textBody,
                            }}
                          >
                            <div className="min-w-0 flex-1">
                              <span className="text-xs font-bold">{code}</span>
                              {rest && (
                                <span className="text-xs font-medium opacity-85"> · {rest}</span>
                              )}
                            </div>
                            <span
                              className="text-xs font-bold px-1.5 py-0.5 rounded-md shrink-0 tabular-nums"
                              style={{
                                backgroundColor: isSel
                                  ? isDark
                                    ? 'rgba(147,197,253,0.16)'
                                    : 'rgba(30,68,133,0.12)'
                                  : T.cardBg,
                                color: isSel ? (isDark ? '#bfdbfe' : T.primary) : T.textMuted,
                              }}
                            >
                              Tr.{art.page}
                            </span>
                          </button>
                        )
                      })}
                    </div>
                  </div>
                )
              )}
            </div>
          )}

          {/* RIGHT PANEL: REAL ORIGINAL FILE RENDERER */}
          <div className="flex-1 min-w-0 min-h-0 flex flex-col overflow-hidden">
            {isCitation && <QuoteCard citation={docState} located={located} onPick={pickCitation} />}
            {/* CASE 1: REAL PDF WITH PDF.JS CANVAS & YELLOW HIGHLIGHT OVERLAY */}
            {fileKind === 'PDF' && !fileError && (
              <PdfHighlightViewer
                downloadUrl={downloadUrl}
                fallbackIframeUrl={pdfUrl}
                title={activeTitle}
                targetPage={page}
                highlightSpec={pdfHighlightSpec}
                onPageChange={setPage}
                onNumPagesLoaded={setPdfNumPages}
                onQuoteLocated={setLocated}
                onLoadError={isKbm ? handlePdfError : undefined}
              />
            )}

            {/* CASE 2: REAL MICROSOFT WORD (.DOCX) RENDERED FROM ORIGINAL BINARY */}
            {fileKind === 'DOCX' && (
              <>
                <div
                  className="px-4 py-2 flex items-center justify-between gap-2 shrink-0"
                  style={{ backgroundColor: T.cardBg, borderBottom: `1px solid ${T.divider}` }}
                >
                  <span className="text-[12px] font-medium" style={{ color: T.textMuted }}>
                    Hiển thị nguyên bản tệp Word (.docx)
                  </span>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => setZoom((z) => Math.max(60, z - 10))}
                      className="p-1.5 rounded-lg border cursor-pointer hover:opacity-80"
                      style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
                      title="Thu nhỏ"
                      aria-label="Thu nhỏ"
                    >
                      <ZoomOut className="w-3.5 h-3.5" />
                    </button>
                    <span className="text-[12px] font-bold tabular-nums w-11 text-center" style={{ color: T.text }}>
                      {zoom}%
                    </span>
                    <button
                      type="button"
                      onClick={() => setZoom((z) => Math.min(140, z + 10))}
                      className="p-1.5 rounded-lg border cursor-pointer hover:opacity-80"
                      style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
                      title="Phóng to"
                      aria-label="Phóng to"
                    >
                      <ZoomIn className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                <div
                  ref={docxScrollRef}
                  data-doc-scroll
                  className="flex-1 overflow-auto relative"
                  style={{ backgroundColor: '#525659' }}
                >
                  {fileLoading && (
                    <div className="absolute inset-0 flex flex-col items-center justify-center gap-2.5 text-white bg-[#525659]/90 z-10">
                      <Loader2 className="w-6 h-6 animate-spin" />
                      <span className="text-[13px] font-medium">Đang mở tệp Word gốc...</span>
                    </div>
                  )}
                  {fileError && (
                    <div className="m-6 p-4 rounded-xl bg-red-50 text-red-700 border border-red-200 flex items-center justify-between gap-3 text-[13px]">
                      <div className="flex items-center gap-2">
                        <AlertTriangle className="w-4 h-4 shrink-0" />
                        <span>{fileError}</span>
                      </div>
                      <a href={downloadUrl} download={fileName} className="font-bold underline shrink-0">
                        Tải tệp gốc
                      </a>
                    </div>
                  )}
                  <div
                    style={{
                      transform: `scale(${zoom / 100})`,
                      transformOrigin: 'top center',
                    }}
                  >
                    <div ref={docxHostRef} />
                  </div>
                </div>
              </>
            )}

            {/* CASE 3: REAL EXCEL (.XLSX / .XLS) RENDERED FROM ORIGINAL BINARY */}
            {fileKind === 'XLSX' && (
              <>
                <div
                  className="px-4 py-2 flex items-center justify-between gap-2 shrink-0 overflow-x-auto"
                  style={{ backgroundColor: T.cardBg, borderBottom: `1px solid ${T.divider}` }}
                >
                  <div className="flex items-center gap-1.5">
                    {xlsxSheets.map((sh, i) => (
                      <button
                        key={sh.name}
                        type="button"
                        onClick={() => setActiveSheetIdx(i)}
                        className="px-3 py-1 rounded-lg text-[12px] font-semibold cursor-pointer transition whitespace-nowrap"
                        style={{
                          backgroundColor: i === activeSheetIdx ? T.primary : T.subtleBg,
                          color: i === activeSheetIdx ? '#ffffff' : T.textSecondary,
                        }}
                      >
                        {sh.name}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex-1 overflow-auto p-4" style={{ backgroundColor: T.subtleBg }}>
                  {fileLoading ? (
                    <div className="py-16 flex items-center justify-center gap-2 text-[13px]" style={{ color: T.textMuted }}>
                      <Loader2 className="w-5 h-5 animate-spin" /> Đang mở bảng tính Excel gốc...
                    </div>
                  ) : fileError ? (
                    <div className="p-4 rounded-xl border text-[13px]" style={{ backgroundColor: T.errorBg, color: T.errorDark }}>
                      {fileError}
                    </div>
                  ) : activeSheet ? (
                    <div className="rounded-xl border overflow-auto" style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}>
                      <table className="w-full text-[12px] border-collapse">
                        <tbody>
                          {activeSheet.rows.map((row, rIdx) => (
                            <tr
                              key={rIdx}
                              ref={isQuoteRow(rIdx) && rIdx === quoteRows[0] ? scrollRowRef : undefined}
                              style={{
                                backgroundColor: isQuoteRow(rIdx) ? 'rgba(253, 224, 71, 0.45)' : rIdx === 0 ? T.subtleBg : 'transparent',
                                borderBottom: `1px solid ${T.divider}`,
                              }}
                            >
                              <td
                                className="px-2 py-1.5 text-xs font-semibold text-right select-none border-r w-10"
                                style={{ color: T.textLight, borderColor: T.divider, backgroundColor: T.subtleBg }}
                              >
                                {rIdx + 1}
                              </td>
                              {row.map((cell, cIdx) => (
                                <td
                                  key={cIdx}
                                  className={`px-3 py-1.5 border-r whitespace-pre-wrap ${rIdx === 0 ? 'font-bold' : ''}`}
                                  style={{ color: T.text, borderColor: T.divider }}
                                >
                                  {String(cell ?? '')}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : null}
                </div>
              </>
            )}

            {(fileKind === 'ERROR' || (fileKind === 'PDF' && fileError)) && (
              <div role="alert" className="m-6 p-4 rounded-xl border flex items-center gap-2 text-[13px]" style={{ backgroundColor: T.errorBg, color: T.errorDark, borderColor: T.error }}>
                <AlertTriangle className="w-4 h-4 shrink-0" />
                {fileError}
              </div>
            )}

            {!fileKind && (
              <div className="flex-1 flex items-center justify-center gap-2 text-[13px]" style={{ color: T.textMuted }}>
                <Loader2 className="w-5 h-5 animate-spin" /> Đang mở tài liệu...
              </div>
            )}

            {/* The original PDF is damaged: show the text that was extracted from it */}
            {fileKind === 'TEXT' && (
              <div data-doc-scroll className="flex-1 overflow-auto p-6" style={{ backgroundColor: '#525659' }}>
                <div className="max-w-[820px] mx-auto space-y-3">
                  <div className="p-3 rounded-lg text-[13px] flex items-center gap-2" style={{ backgroundColor: T.cardBg, color: T.textBody }}>
                    <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />
                    Tệp PDF gốc bị lỗi nên không hiển thị được. Dưới đây là phần chữ hệ thống đã trích từ tệp.
                  </div>
                  <div ref={txtHostRef} className="bg-[#fefefe] text-[#111827] rounded shadow-xl p-8 text-[13.5px] leading-relaxed whitespace-pre-wrap">
                    {extractedText}
                  </div>
                </div>
              </div>
            )}

            {/* CASE 4: REAL TEXT (.TXT) */}
            {fileKind === 'TXT' && (
              <div data-doc-scroll className="flex-1 overflow-auto p-6" style={{ backgroundColor: '#525659' }}>
                {fileLoading ? (
                  <div className="py-16 flex items-center justify-center gap-2 text-white text-[13px]">
                    <Loader2 className="w-5 h-5 animate-spin" /> Đang tải tệp gốc...
                  </div>
                ) : fileError ? (
                  <div className="p-4 rounded-xl bg-red-50 text-red-700 text-[13px]">{fileError}</div>
                ) : (
                  <div ref={txtHostRef} className="max-w-[820px] mx-auto bg-[#fefefe] text-[#111827] rounded shadow-xl p-8 text-[13.5px] leading-relaxed whitespace-pre-wrap font-sans">
                    {txtContent}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
  return embedded ? viewer : createPortal(viewer, document.body)
}
