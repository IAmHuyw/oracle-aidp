import React, { useEffect, useState } from 'react'
import { ArrowUpRight, BookOpen, ChevronLeft, ChevronRight, Download, FileText, X } from 'lucide-react'
import { T } from '../lib/theme'

/**
 * Slide-over Source Document Viewer (Phase 3):
 * Displays the highlighted policy article text on top + original PDF page below
 * so officers can verify every AI citation against the official VietABank document.
 */
export default function SourceDocDrawer({ docState, policies = [], onClose }) {
  const [page, setPage] = useState(1)

  useEffect(() => {
    if (docState) {
      setPage(Number(docState.page) || 1)
    }
  }, [docState])

  useEffect(() => {
    if (!docState) return
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [docState, onClose])

  if (!docState) return null

  const maxPage = Math.max(6, ...policies.map((a) => Number(a.page) || 1))
  const matchingArticle =
    (docState.title && policies.find((a) => a.title === docState.title)) ||
    (docState.code && policies.find((a) => a.title.startsWith(docState.code))) ||
    policies.find((a) => Number(a.page) === page)

  const highlightedTitle = docState.title || matchingArticle?.title || `Quy định VietABank · Trang ${page}`
  const highlightedContent = docState.full_content || docState.excerpt || matchingArticle?.content || ''

  return (
    <div className="fixed inset-0 z-50 bg-black/45 flex justify-end" onClick={onClose}>
      <div
        className="bg-white w-full max-w-[660px] h-full shadow-2xl border-l flex flex-col overflow-hidden fade-up"
        style={{ borderColor: T.cardBorder }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Top Header */}
        <div
          className="px-3.5 sm:px-5 py-3 sm:py-3.5 flex items-center justify-between gap-2 sm:gap-3 shrink-0"
          style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
        >
          <div className="flex items-center gap-2.5 min-w-0">
            <span
              className="w-8 h-8 rounded-[10px] flex items-center justify-center shrink-0"
              style={{ backgroundColor: T.primaryLight, color: T.primary }}
            >
              <BookOpen className="w-4 h-4" />
            </span>
            <div className="min-w-0">
              <div className="font-extrabold text-[13.5px] truncate" style={{ color: T.textHeading }}>
                {highlightedTitle}
              </div>
              <div className="text-[11px] truncate" style={{ color: T.textMuted }}>
                Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf · Trang {page}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <a
              href={`/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf#page=${page}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11.5px] font-semibold border bg-white hover:bg-[#f5f8fd]"
              style={{ borderColor: T.cardBorder, color: T.textSecondary }}
            >
              <span className="hidden sm:inline">Mở trang đầy đủ</span> <ArrowUpRight className="w-3.5 h-3.5" />
            </a>
            <a
              href="/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"
              download="Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"
              className="p-1.5 rounded-lg text-white"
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
              className="p-1.5 rounded-lg hover:bg-[#e8eef6] cursor-pointer"
              style={{ color: T.textMuted }}
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Highlighted Clause Text */}
        {highlightedContent && (
          <div
            className="px-3.5 sm:px-5 py-3 sm:py-3.5 shrink-0 max-h-[180px] sm:max-h-[210px] overflow-y-auto"
            style={{ backgroundColor: '#f7fafe', borderBottom: `1px solid ${T.cardBorder}` }}
          >
            <div className="flex items-center justify-between mb-1.5">
              <span
                className="inline-flex items-center gap-1 text-[10.5px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-md"
                style={{ backgroundColor: T.primaryLight, color: T.primary }}
              >
                <FileText className="w-3 h-3" /> Đoạn trích dẫn đối chiếu
              </span>
              <span className="text-[11px] font-semibold" style={{ color: T.textMuted }}>
                Trang {page} / {maxPage}
              </span>
            </div>
            <div
              className="text-[12.5px] leading-relaxed whitespace-pre-line pl-3 py-1.5 rounded-r-lg"
              style={{
                color: T.textHeading,
                borderLeft: `3px solid ${T.primary}`,
                backgroundColor: '#edf3fb',
              }}
            >
              {highlightedContent}
            </div>
          </div>
        )}

        {/* PDF Page Controls */}
        <div
          className="px-3.5 sm:px-5 py-2 flex items-center justify-between gap-2 shrink-0 bg-white"
          style={{ borderBottom: `1px solid ${T.divider}` }}
        >
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="p-1 rounded-lg border disabled:opacity-35 hover:bg-[#f5f8fd] cursor-pointer"
              style={{ borderColor: T.cardBorder, color: T.textSecondary }}
            >
              <ChevronLeft className="w-3.5 h-3.5" />
            </button>
            <span className="text-xs font-bold px-2 tabular-nums" style={{ color: T.textHeading }}>
              Trang {page} / {maxPage}
            </span>
            <button
              type="button"
              onClick={() => setPage((p) => Math.min(maxPage, p + 1))}
              disabled={page >= maxPage}
              className="p-1 rounded-lg border disabled:opacity-35 hover:bg-[#f5f8fd] cursor-pointer"
              style={{ borderColor: T.cardBorder, color: T.textSecondary }}
            >
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="flex items-center gap-1 overflow-x-auto max-w-[160px] sm:max-w-[380px]">
            {policies
              .filter((a) => Number(a.page) === page)
              .slice(0, 3)
              .map((a) => (
                <span
                  key={a.title}
                  className="text-[10.5px] font-semibold px-2 py-0.5 rounded-full whitespace-nowrap"
                  style={{ backgroundColor: T.warmBg, color: T.textSecondary, border: `1px solid ${T.cardBorder}` }}
                >
                  {a.title.split('.')[0]}
                </span>
              ))}
          </div>
        </div>

        {/* Original PDF Preview */}
        <iframe
          key={page}
          src={`/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf#page=${page}`}
          title="Văn bản Quy định VietABank PDF"
          className="w-full flex-1 border-0 bg-[#525659]"
        />
      </div>
    </div>
  )
}
