import React, { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { AlertTriangle, ArrowUpRight, FileText } from 'lucide-react'
import { T } from '../lib/theme'

/**
 * Citations of an AI answer. Each one carries `quote`: the exact words of the source, cut by the server.
 * Hovering a number shows that quote; clicking opens the original document with the quote highlighted.
 */

const MARK = /(\[\d{1,2}\])/g
const POPOVER_WIDTH = 360

const byIndex = (citations, n) => (citations || []).find((c) => c.index === n)

function place(c) {
  return [`tr. ${c.page || 1}`, c.version ? `v${c.version}` : '', c.effective_from ? `hiệu lực ${String(c.effective_from).slice(0, 10)}` : '']
    .filter(Boolean)
    .join(' · ')
}

function docTitle(c) {
  const name = c.doc_title || c.docName || c.title || ''
  return c.doc_code && !name.includes(c.doc_code) ? `${c.doc_code} · ${name}` : name || 'Tài liệu nguồn'
}

export function openCitation(onOpen, citation, citations) {
  // Chats saved before citations had quotes open the document the old way
  onOpen?.(citation.index ? { ...citation, siblings: citations } : citation)
}

function Popover({ anchor, citation, onEnter, onLeave, onOpen }) {
  const box = anchor.getBoundingClientRect()
  const left = Math.max(8, Math.min(window.innerWidth - POPOVER_WIDTH - 8, box.left - 24))
  const below = box.bottom + 260 < window.innerHeight
  return createPortal(
    <div
      role="tooltip"
      onMouseEnter={onEnter}
      onMouseLeave={onLeave}
      onClick={(e) => e.stopPropagation()}
      className="fixed z-[80] rounded-xl border shadow-2xl p-3 space-y-2 text-left"
      style={{
        left,
        width: Math.min(POPOVER_WIDTH, window.innerWidth - 16),
        ...(below ? { top: box.bottom + 6 } : { bottom: window.innerHeight - box.top + 6 }),
        backgroundColor: T.cardBg,
        borderColor: T.cardBorder,
      }}
    >
      <div className="flex items-start gap-2">
        <FileText className="w-4 h-4 mt-0.5 shrink-0" style={{ color: T.primary }} />
        <div className="min-w-0">
          <div className="text-[12.5px] font-bold leading-snug line-clamp-2" style={{ color: T.textHeading }}>
            {docTitle(citation)}
          </div>
          <div className="text-xs" style={{ color: T.textMuted }}>
            {place(citation)}
            {citation.section_title ? ` · ${citation.section_title}` : ''}
          </div>
        </div>
      </div>
      {citation.quote && (
        <blockquote
          className="text-[12.5px] leading-relaxed pl-2.5 max-h-36 overflow-y-auto whitespace-pre-line"
          style={{ borderLeft: '3px solid #eab308', color: T.textBody }}
        >
          {citation.quote}
        </blockquote>
      )}
      <WeakNotice citation={citation} />
      <button
        type="button"
        onClick={onOpen}
        className="inline-flex items-center gap-1 text-xs font-bold cursor-pointer hover:underline"
        style={{ color: T.primary }}
      >
        Mở tại tài liệu gốc <ArrowUpRight className="w-3.5 h-3.5" />
      </button>
    </div>,
    document.body
  )
}

const ISSUES = {
  figure: 'Có số liệu không thấy trong nguồn. Hãy đọc bản gốc trước khi dùng.',
  other_figure: 'Câu tương ứng trong nguồn ghi số liệu khác. Hãy đọc bản gốc trước khi dùng.',
  negation: 'Ý này có thể ngược với nguồn. Hãy đọc bản gốc trước khi dùng.',
  question_figure: 'Số liệu này lấy từ câu hỏi, nguồn không ghi.',
  wording: 'Đây là diễn giải của AI, nguồn không ghi nguyên ý này.',
}
const SERIOUS = new Set(['figure', 'other_figure', 'negation'])

/** Red: the source contradicts the statement. Amber: the source does not say it. */
function weakness(c) {
  if (c.verified || !c.index) return null
  const text = ISSUES[c.issue] || ISSUES.wording
  return SERIOUS.has(c.issue) ? { text, color: T.errorDark, bg: T.errorBg } : { text, color: T.warning, bg: T.warningBg }
}

export function WeakNotice({ citation }) {
  const weak = weakness(citation)
  if (!weak) return null
  return (
    <div className="flex items-start gap-1.5 text-xs font-semibold" style={{ color: weak.color }}>
      <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-px" />
      {weak.text}
    </div>
  )
}

export function CitationMark({ citation, citations, onOpen }) {
  const ref = useRef(null)
  const timer = useRef(null)
  const [shown, setShown] = useState(false)
  useEffect(() => () => clearTimeout(timer.current), [])

  const later = (value, ms) => {
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setShown(value), ms)
  }
  const open = (e) => {
    e.stopPropagation()
    clearTimeout(timer.current)
    setShown(false)
    openCitation(onOpen, citation, citations)
  }
  const weak = weakness(citation)
  return (
    <>
      <button
        ref={ref}
        type="button"
        onClick={open}
        onMouseEnter={() => later(true, 180)}
        onMouseLeave={() => later(false, 220)}
        onFocus={() => later(true, 180)}
        onBlur={() => later(false, 220)}
        aria-label={`Nguồn ${citation.index}: ${docTitle(citation)}, ${place(citation)}${weak ? `. ${weak.text}` : ''}`}
        className="inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 mx-0.5 rounded-md text-[11px] leading-none font-bold align-[2px] border transition hover:scale-110 cursor-pointer"
        style={{
          backgroundColor: weak ? weak.bg : T.primaryLight,
          borderColor: weak ? weak.color : T.cardBorder,
          color: weak ? weak.color : T.primary,
        }}
      >
        {citation.index}
      </button>
      {shown && ref.current && (
        <Popover
          anchor={ref.current}
          citation={citation}
          onEnter={() => clearTimeout(timer.current)}
          onLeave={() => later(false, 220)}
          onOpen={open}
        />
      )}
    </>
  )
}

/** Renders text with `renderText`, turning [1], [2]... into clickable citation numbers. */
export function renderCited(text, citations, onOpen, renderText = (t) => t) {
  return String(text || '')
    .split(MARK)
    .map((part, i) => {
      const citation = /^\[\d{1,2}\]$/.test(part) ? byIndex(citations, Number(part.slice(1, -1))) : null
      if (citation) return <CitationMark key={i} citation={citation} citations={citations} onOpen={onOpen} />
      return part ? <React.Fragment key={i}>{renderText(part)}</React.Fragment> : null
    })
}

/** The sources an answer actually cites, each with its quote. */
export function SourceList({ citations, onOpen }) {
  if (!citations?.length) return null
  return (
    <div className="space-y-1.5">
      {citations.map((c, i) => (
        <button
          key={c.index || i}
          type="button"
          onClick={(e) => {
            e.stopPropagation()
            openCitation(onOpen, c, citations)
          }}
          className="w-full text-left flex items-start gap-2 px-2.5 py-2 rounded-lg border cursor-pointer transition hover:opacity-85"
          style={{ backgroundColor: T.cardBg, borderColor: weakness(c)?.color || T.cardBorder }}
        >
          <span
            className="min-w-[18px] h-[18px] px-1 rounded-md text-[11px] font-bold inline-flex items-center justify-center shrink-0"
            style={{ backgroundColor: T.primaryLight, color: T.primary }}
          >
            {c.index || i + 1}
          </span>
          <span className="min-w-0 flex-1">
            <span className="flex items-baseline justify-between gap-2 text-xs">
              <span className="font-bold truncate" style={{ color: T.textHeading }}>
                {docTitle(c)}
              </span>
              <span className="shrink-0" style={{ color: T.textMuted }}>
                {place(c)}
              </span>
            </span>
            {c.quote && (
              <span className="text-xs leading-snug line-clamp-2 mt-0.5" style={{ color: T.textSecondary }}>
                “{c.quote}”
              </span>
            )}
          </span>
        </button>
      ))}
    </div>
  )
}

/** Plain text for the clipboard: the answer followed by its numbered sources. */
export function answerWithSources(answer, citations) {
  const cited = (citations || []).filter((c) => c.index)
  if (!cited.length) return answer
  const notes = cited.map((c) => `[${c.index}] ${docTitle(c)}, ${place(c)}: “${String(c.quote || '').replace(/\s+/g, ' ')}”`)
  return `${answer}\n\nNguồn:\n${notes.join('\n')}`
}
