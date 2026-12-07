import React, { useEffect, useState } from 'react'
import {
  ArrowUpRight,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Download,
  FileText,
  Maximize2,
  Minimize2,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react'
import { T, useTheme } from '../lib/theme'

/**
 * Wide Executive Source Document Viewer:
 * - Side-by-side split (Collapsible Citation & Clause Index on left + Full-Height Fit-Width PDF on right).
 * - Uses `#page=N&navpanes=0&view=FitH` so Chrome/Brave hides the thumbnail sidebar and fits full PDF width.
 * - Supports 1-click Fullscreen expansion, sidebar collapse, quick page jump, Esc close, and Light/Dark modes.
 */
export default function SourceDocDrawer({ docState, policies = [], onClose }) {
  const { isDark } = useTheme()
  const [page, setPage] = useState(1)
  const [activeTitle, setActiveTitle] = useState('')
  const [activeContent, setActiveContent] = useState('')
  const [showSidebar, setShowSidebar] = useState(true)
  const [expanded, setExpanded] = useState(false)

  useEffect(() => {
    if (!docState) return
    const pno = Number(docState.page) || 1
    setPage(pno)
    const matched =
      (docState.title && policies.find((a) => a.title === docState.title)) ||
      (docState.code && policies.find((a) => a.title.startsWith(docState.code))) ||
      policies.find((a) => Number(a.page) === pno)
    setActiveTitle(docState.title || matched?.title || `Quy định VietABank · Trang ${pno}`)
    setActiveContent(docState.full_content || docState.excerpt || matched?.content || '')
  }, [docState, policies])

  useEffect(() => {
    if (!docState) return
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [docState, onClose])

  if (!docState) return null

  const maxPage = Math.max(1, ...policies.map((a) => Number(a.page) || 1), page)
  const pdfUrl = `/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf#page=${page}&navpanes=0&view=FitH`

  const handleSelectArticle = (art) => {
    const pno = Number(art.page) || 1
    setPage(pno)
    setActiveTitle(art.title)
    setActiveContent(art.content || '')
  }

  const handleGoPage = (nextPage) => {
    const clamped = Math.max(1, Math.min(maxPage, nextPage))
    setPage(clamped)
    const firstOnPage = policies.find((a) => Number(a.page) === clamped)
    if (firstOnPage) {
      setActiveTitle(firstOnPage.title)
      setActiveContent(firstOnPage.content || '')
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 bg-black/55 backdrop-blur-[2px] flex items-center justify-center p-2 sm:p-4"
      onClick={onClose}
    >
      <div
        className={`rounded-2xl shadow-2xl border flex flex-col overflow-hidden fade-up transition-all duration-200 ${
          expanded
            ? 'w-[98vw] h-[96vh] max-w-none'
            : 'w-[96vw] lg:w-[92vw] max-w-[1280px] h-[92vh]'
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
              <div className="text-[11px] truncate" style={{ color: T.textMuted }}>
                Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf · Trang {page} / {maxPage}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={() => setShowSidebar((s) => !s)}
              title={showSidebar ? 'Ẩn cột trích dẫn để xem PDF rộng hơn' : 'Hiện cột trích dẫn & mục lục'}
              className="hidden lg:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11.5px] font-semibold border transition cursor-pointer hover:opacity-90"
              style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
            >
              {showSidebar ? <PanelLeftClose className="w-3.5 h-3.5" /> : <PanelLeftOpen className="w-3.5 h-3.5" />}
              <span>{showSidebar ? 'Ẩn trích dẫn' : 'Hiện trích dẫn'}</span>
            </button>

            <button
              type="button"
              onClick={() => setExpanded((e) => !e)}
              title={expanded ? 'Thu gọn khung xem' : 'Phóng to toàn màn hình'}
              className="hidden sm:inline-flex p-1.5 rounded-lg border transition cursor-pointer hover:opacity-90"
              style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
            >
              {expanded ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
            </button>

            <a
              href={pdfUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11.5px] font-semibold border transition hover:opacity-90"
              style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
            >
              <span className="hidden md:inline">Mở tab mới</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </a>

            <a
              href="/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"
              download="Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"
              className="p-1.5 rounded-lg text-white transition hover:opacity-90"
              style={{ backgroundColor: T.primary }}
              title="Tải PDF gốc"
            >
              <Download className="w-3.5 h-3.5" />
            </a>

            <button
              type="button"
              aria-label="Đóng tài liệu"
              title="Đóng (Esc)"
              onClick={onClose}
              className="p-1.5 rounded-lg transition cursor-pointer hover:opacity-80"
              style={{ backgroundColor: T.warmBg, color: T.textMuted }}
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Main Split Body: Left Citation + Index | Right Full-Height PDF Viewer */}
        <div className="flex-1 min-h-0 flex flex-col lg:flex-row overflow-hidden">
          {/* LEFT PANEL: Highlighted Excerpt + Clickable Clause Index */}
          {showSidebar && (
            <div
              className="w-full lg:w-[320px] xl:w-[350px] shrink-0 flex flex-col overflow-hidden border-b lg:border-b-0 lg:border-r max-h-[34vh] lg:max-h-none"
              style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
            >
              {/* Highlighted Excerpt */}
              {activeContent && (
                <div
                  className="p-3.5 sm:p-4 shrink-0 max-h-[48%] overflow-y-auto"
                  style={{ borderBottom: `1px solid ${T.cardBorder}` }}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span
                      className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-md"
                      style={{ backgroundColor: T.primaryLight, color: isDark ? '#93c5fd' : T.primary }}
                    >
                      <FileText className="w-3 h-3" /> Đoạn trích dẫn đối chiếu
                    </span>
                    <span className="text-[11px] font-bold tabular-nums" style={{ color: T.textMuted }}>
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

              {/* Clause Index (Desktop) */}
              {policies.length > 0 && (
                <div className="hidden lg:flex flex-col flex-1 min-h-0 overflow-hidden">
                  <div
                    className="px-4 py-2 text-[10.5px] font-bold uppercase tracking-wider shrink-0"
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
                            <span className="text-[11.5px] font-bold">{code}</span>
                            {rest && (
                              <span className="text-[11.5px] font-medium opacity-85"> · {rest}</span>
                            )}
                          </div>
                          <span
                            className="text-[10px] font-bold px-1.5 py-0.5 rounded-md shrink-0 tabular-nums"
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
              )}
            </div>
          )}

          {/* RIGHT PANEL: Full-Height, Full-Width PDF Viewer */}
          <div className="flex-1 min-w-0 flex flex-col overflow-hidden">
            {/* Compact Page Navigation Bar */}
            <div
              className="px-3.5 sm:px-4 py-2 flex items-center justify-between gap-2 shrink-0"
              style={{ backgroundColor: T.cardBg, borderBottom: `1px solid ${T.divider}` }}
            >
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => handleGoPage(page - 1)}
                  disabled={page <= 1}
                  className="p-1 rounded-lg border disabled:opacity-35 cursor-pointer transition hover:opacity-80"
                  style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                </button>
                <div className="flex items-center gap-1">
                  {Array.from({ length: maxPage }, (_, i) => i + 1).map((pno) => {
                    const active = pno === page
                    return (
                      <button
                        key={pno}
                        type="button"
                        onClick={() => handleGoPage(pno)}
                        className="w-7 h-7 rounded-lg text-xs font-bold tabular-nums transition cursor-pointer"
                        style={{
                          backgroundColor: active ? T.primary : 'transparent',
                          color: active ? '#ffffff' : T.textSecondary,
                        }}
                      >
                        {pno}
                      </button>
                    )
                  })}
                </div>
                <button
                  type="button"
                  onClick={() => handleGoPage(page + 1)}
                  disabled={page >= maxPage}
                  className="p-1 rounded-lg border disabled:opacity-35 cursor-pointer transition hover:opacity-80"
                  style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
                >
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>

              <div className="flex items-center gap-1 overflow-x-auto">
                {policies
                  .filter((a) => Number(a.page) === page)
                  .map((a) => {
                    const active = a.title === activeTitle
                    return (
                      <button
                        key={a.title}
                        type="button"
                        onClick={() => handleSelectArticle(a)}
                        className="text-[10.5px] font-semibold px-2 py-0.5 rounded-full whitespace-nowrap cursor-pointer transition"
                        style={{
                          backgroundColor: active ? T.primaryLight : T.warmBg,
                          color: active ? (isDark ? '#93c5fd' : T.primary) : T.textSecondary,
                          border: `1px solid ${active ? T.primary : T.cardBorder}`,
                        }}
                      >
                        {a.title.split('.')[0]}
                      </button>
                    )
                  })}
              </div>
            </div>

            {/* Full-Width Fit-H PDF Preview (navpanes=0 hides left thumbnail bar) */}
            <iframe
              key={`${page}-${showSidebar}-${expanded}`}
              src={pdfUrl}
              title="Văn bản Quy định VietABank PDF"
              className="w-full flex-1 border-0 bg-[#323639]"
            />
          </div>
        </div>
      </div>
    </div>
  )
}
