import { PanelLeft, SquarePen, ArrowUp, Pin, Copy, Check } from 'lucide-react'
import { Modal } from '../components/OverlayPrimitives'
import '../components/assistant.css'
import React, { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Database,
  FileText,
  Lock,
  Plus,
  Search,
  Send,
  Shield,
  SlidersHorizontal,
  Sparkles,
  Table2,
  ThumbsDown,
  ThumbsUp,
  UserCheck,
  X,
} from 'lucide-react'
import { SourceList, answerWithSources, renderCited } from '../components/Citations'
import { api } from '../lib/api'
import { plainAgentText } from '../lib/format'
import VabSelect from '../components/VabSelect'
import CustomerQuickDrawer from '../components/CustomerQuickDrawer'
import { ROLE_LABELS, T } from '../lib/theme'

/**
 * Renders inline bold (**text**), inline code (`code`), clickable CIF badges, and interactive PDF citation chips ([Điều X · Tr.Y]).
 */
const TECH_CODE_LABELS = {
  VAB_TD_ONLINE: 'Tiết kiệm Trực tuyến Lãi suất Ưu đãi',
  VAB_TD_RENEWAL_VIP: 'Tái tục Tiết kiệm Ưu đãi VIP',
  VAB_VISA_PLATINUM: 'Thẻ tín dụng VietABank Visa Platinum',
  VAB_VISA_CLASSIC: 'Thẻ tín dụng VietABank Visa Classic',
  VAB_CREDIT_LIMIT_UP: 'Nâng hạn mức Thẻ tín dụng',
  VAB_BANCASSURANCE: 'Bảo hiểm nhân thọ Bancassurance',
  VAB_PRIORITY_PKG: 'Gói Đặc quyền Priority Banking',
  SERVICE_RECOVERY: 'Khôi phục trải nghiệm dịch vụ',
  HOLD_SALES_AND_APOLOGIZE: 'Tạm dừng chào bán & gọi xin lỗi',
  PROACTIVE_RETENTION_CALL: 'Gọi giữ chân tái tục tiết kiệm',
  CROSS_SELL_CALL: 'Gọi tư vấn bán chéo',
  UPSELL_PRIORITY_CARD: 'Tư vấn nâng hạng thẻ ưu tiên',
  LOCKED_ATM_RETAINED: 'Khóa thẻ do nuốt thẻ ATM',
  BALANCE_MISMATCH: 'Lệch số dư Core Banking – CRM',
  MISSING_IN_CORE: 'Thiếu đồng bộ hồ sơ Core Banking',
}

function sanitizeBusinessText(raw) {
  let out = String(raw || '')
  // Clean robotic "anh/chị" -> natural "bạn"
  out = out.replace(/\bAnh\/[Cc]hị\b/g, 'Bạn').replace(/\banh\/[Cc]hị\b/g, 'bạn')
  // Replace "(Mã sản phẩm: `VAB_...`)" or "(Mã SP: VAB_...)" cleanly so no redundant "(Mã sản phẩm: Tên SP)" appears
  out = out.replace(/\s*\((?:mã\s*(?:sản\s*phẩm|sp|gói|hành\s*động)\s*[:：]\s*)?`?(?:VAB_[A-Z0-9_]+|[A-Z]{2,}_[A-Z0-9_]+)`?\)/gi, '')
  // Replace any remaining bare known technical enum codes with Vietnamese labels
  for (const [code, label] of Object.entries(TECH_CODE_LABELS)) {
    out = out.replace(new RegExp(`\\b${code}\\b`, 'g'), label)
  }
  return out
}

function InlineFormatted({ text, citations = [], onOpenCitation, onSelectCustomer }) {
  const renderText = (part) => <InlineText text={part} onSelectCustomer={onSelectCustomer} />
  return renderCited(sanitizeBusinessText(text), citations, onOpenCitation, renderText)
}

function InlineText({ text, onSelectCustomer }) {
  const regex = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*|\bCIF\s+2\d{5}\b|\b2\d{5}\b)/g
  const parts = text.split(regex)

  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={i} className="font-bold" style={{ color: T.textHeading }}>
          {part.slice(2, -2)}
        </strong>
      )
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      const inner = part.slice(1, -1)
      const cifInCode = inner.match(/^(?:CIF\s*)?(2\d{5})$/i)
      if (cifInCode && onSelectCustomer) {
        return (
          <button
            key={i}
            type="button"
            onClick={(e) => {
              e.stopPropagation()
              onSelectCustomer(cifInCode[1])
            }}
            title={`Bấm xem nhanh hồ sơ khách hàng CIF ${cifInCode[1]}`}
            className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md text-xs font-mono font-bold border transition hover:shadow-xs cursor-pointer"
            style={{
              backgroundColor: T.primaryLight,
              borderColor: '#b8cce8',
              color: T.primaryDark,
            }}
          >
            {inner}
          </button>
        )
      }
      if (TECH_CODE_LABELS[inner]) {
        return (
          <strong key={i} className="font-semibold" style={{ color: T.textHeading }}>
            {TECH_CODE_LABELS[inner]}
          </strong>
        )
      }
      return (
        <span
          key={i}
          className="px-1.5 py-0.5 rounded text-xs font-semibold"
          style={{ backgroundColor: T.deepWarmBg, color: T.textHeading }}
        >
          {inner}
        </span>
      )
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={i} className="italic" style={{ color: T.textSecondary }}>
          {part.slice(1, -1)}
        </em>
      )
    }
    const bareCif = part.match(/^(?:CIF\s+)?(2\d{5})$/i)
    if (bareCif && onSelectCustomer) {
      return (
        <button
          key={i}
          type="button"
          onClick={(e) => {
            e.stopPropagation()
            onSelectCustomer(bareCif[1])
          }}
          title={`Bấm xem nhanh hồ sơ khách hàng CIF ${bareCif[1]}`}
          className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md text-xs font-mono font-bold border transition hover:shadow-xs cursor-pointer"
          style={{
            backgroundColor: T.primaryLight,
            borderColor: '#b8cce8',
            color: T.primaryDark,
          }}
        >
          {part}
        </button>
      )
    }
    return <React.Fragment key={i}>{part}</React.Fragment>
  })
}

function formatShortVnd(val) {
  const n = Number(val)
  if (!Number.isFinite(n) || n <= 0) return null
  if (n >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(2)} tỷ VND`
  if (n >= 1_000_000) return `${Math.round(n / 1_000_000)} triệu VND`
  return `${n.toLocaleString('vi-VN')} VND`
}

/**
 * Structured Rich UI Cards rendered directly from verified tool outputs (zero LLM hallucination).
 */
function RichUiCards({ cards = [], onSelectCustomer }) {
  if (!cards?.length) return null
  return (
    <div className="space-y-2 my-1" onClick={(e) => e.stopPropagation()}>
      {cards.map((card, idx) => {
        if (card.type === 'customer_summary') {
          const assetsStr = formatShortVnd(card.total_assets)
          return (
            <div
              key={`cs-${idx}`}
              className="rounded-xl border px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2.5 bg-white"
              style={{ borderColor: card.sales_suppressed ? '#f3c6c6' : T.cardBorder }}
            >
              <div className="flex items-center gap-2.5 min-w-0 flex-wrap">
                <button
                  type="button"
                  onClick={() => onSelectCustomer?.(card.cif)}
                  title="Bấm xem hồ sơ 360"
                  aria-label="Bấm xem hồ sơ 360"
                  className="text-[13px] font-extrabold hover:underline cursor-pointer"
                  style={{ color: T.textHeading }}
                >
                  {card.full_name}
                </button>
                <button
                  type="button"
                  onClick={() => onSelectCustomer?.(card.cif)}
                  className="px-1.5 py-0.5 rounded-md text-xs font-mono font-bold border cursor-pointer hover:opacity-85"
                  style={{ backgroundColor: T.primaryLight, borderColor: '#b8cce8', color: T.primaryDark }}
                >
                  {card.cif}
                </button>
                <span className="text-xs" style={{ color: T.textMuted }}>
                  {[
                    card.segment,
                    card.branch_id,
                    card.rm_name
                      ? card.rm_name.startsWith('RM ')
                        ? card.rm_name
                        : `RM ${card.rm_name}`
                      : null,
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </span>
              </div>

              <div className="flex items-center gap-2 flex-wrap">
                {assetsStr && (
                  <span
                    className="text-xs font-bold px-2 py-0.5 rounded-md"
                    style={{ backgroundColor: T.warmBg, color: T.textHeading }}
                  >
                    {assetsStr}
                  </span>
                )}
                {card.sales_suppressed ? (
                  <span
                    className="inline-flex items-center gap-1 text-xs font-bold px-2 py-0.5 rounded-full"
                    style={{ backgroundColor: T.errorBg, color: T.errorDark }}
                  >
                    <AlertTriangle className="w-3 h-3" /> Đang chặn bán
                  </span>
                ) : (
                  <span
                    className="inline-flex items-center gap-1 text-xs font-bold px-2 py-0.5 rounded-full"
                    style={{ backgroundColor: T.successBg, color: T.successDark }}
                  >
                    <CheckCircle2 className="w-3 h-3" /> Sẵn sàng tư vấn
                  </span>
                )}
                {!card.sales_suppressed && card.next_best_offer && (
                  <span
                    className="text-xs font-semibold px-2 py-0.5 rounded-md border"
                    style={{ backgroundColor: T.primaryLight, borderColor: '#c7daf7', color: T.primaryDark }}
                  >
                    Gợi ý: {card.next_best_offer}
                  </span>
                )}
              </div>
            </div>
          )
        }

        if (card.type === 'incident_stepper') {
          return (
            <div
              key={`inc-${idx}`}
              className="rounded-xl border px-3.5 py-3 space-y-2.5"
              style={{ backgroundColor: '#fff9f5', borderColor: '#f5cfa8' }}
            >
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-2 min-w-0">
                  <AlertTriangle className="w-4 h-4 shrink-0" style={{ color: T.error }} />
                  <span className="text-[12px] font-bold" style={{ color: T.textHeading }}>
                    {card.summary}
                  </span>
                </div>
                <span
                  className="text-xs font-mono font-bold px-2 py-0.5 rounded-md bg-white border shrink-0"
                  style={{ borderColor: '#f5cfa8', color: T.errorDark }}
                >
                  {card.incident_id}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2">
                {(card.steps || []).map((st, si) => {
                  const isActive = st.state === 'active'
                  return (
                    <div
                      key={si}
                      className="rounded-lg px-2.5 py-1.5 border flex items-center gap-1.5 text-xs font-semibold"
                      style={{
                        backgroundColor: isActive ? '#ffffff' : 'rgba(255,255,255,0.55)',
                        borderColor: isActive ? T.warning : '#ecd8c4',
                        color: isActive ? T.textHeading : T.textMuted,
                      }}
                    >
                      <span
                        className="w-4 h-4 rounded-full text-xs font-extrabold flex items-center justify-center shrink-0"
                        style={{
                          backgroundColor: isActive ? T.warning : '#e7e0d8',
                          color: isActive ? '#ffffff' : T.textSecondary,
                        }}
                      >
                        {si + 1}
                      </span>
                      <span className="truncate">{st.label}</span>
                    </div>
                  )
                })}
              </div>
            </div>
          )
        }

        return null
      })}
    </div>
  )
}

/**
 * Rich Markdown renderer supporting headings, bullets, blockquotes, clickable customer tables, and inline clickable citations.
 */
function AgentMarkdown({ text, citations = [], onOpenCitation, onSelectCustomer, selectedCif }) {
  const lines = String(text || '').split('\n')
  const blocks = []
  let idx = 0

  while (idx < lines.length) {
    const line = lines[idx]
    // Detect Markdown table
    if (line.trim().startsWith('|') && idx + 1 < lines.length && lines[idx + 1].trim().startsWith('|')) {
      const tableLines = []
      while (idx < lines.length && lines[idx].trim().startsWith('|')) {
        tableLines.push(lines[idx].trim())
        idx += 1
      }
      const parseRow = (rowStr) =>
        rowStr
          .replace(/^\|/, '')
          .replace(/\|$/, '')
          .split('|')
          .map((c) => c.trim())
      const header = parseRow(tableLines[0])
      const bodyRows = tableLines.slice(2).map(parseRow)
      const hasCustomerRows = bodyRows.some((row) =>
        row.some((cell) => /\b2\d{5}\b/.test(cell))
      )

      const colTypes = header.map((h) => {
        const hl = h.toLowerCase()
        if (hl === 'stt' || hl === '#') return 'stt'
        if (hl.includes('cif')) return 'cif'
        if (hl.includes('họ') || hl.includes('tên')) return 'name'
        if (hl.includes('tài sản') || hl.includes('số dư') || hl.includes('tiền') || hl.includes('aum')) return 'money'
        if (hl.includes('phân khúc') || hl.includes('chi nhánh') || hl.includes('rm')) return 'nowrap'
        if (hl.includes('nbo') || hl.includes('gợi ý') || hl.includes('khuyến nghị') || hl.includes('trạng thái') || hl.includes('lưu ý')) return 'status'
        return 'other'
      })

      const isSuppressedText = (txt) =>
        /(tạm dừng chào bán|chặn bán|sự cố mở|điều 11)/i.test(String(txt || ''))

      const suppressedRowCount = bodyRows.filter((row) => row.some(isSuppressedText)).length

      blocks.push(
        <div key={`tbl-${idx}`} className="my-2 rounded-xl border overflow-hidden" style={{ borderColor: T.cardBorder }}>
          {hasCustomerRows && onSelectCustomer && (
            <div
              className="px-3 py-1.5 text-xs font-semibold flex items-center justify-between gap-2 flex-wrap"
              style={{ backgroundColor: T.primaryLight, color: T.primaryDark, borderBottom: `1px solid ${T.divider}` }}
            >
              <span>Bấm vào dòng khách hàng để mở nhanh hồ sơ bên phải</span>
              {suppressedRowCount > 0 && (
                <span className="font-bold" style={{ color: T.errorDark }}>
                  Lưu ý: {suppressedRowCount} KH đang tạm dừng chào bán
                </span>
              )}
            </div>
          )}
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}>
                  {header.map((h, hi) => (
                    <th
                      key={hi}
                      className={`px-2.5 py-2 font-bold whitespace-nowrap ${
                        colTypes[hi] === 'money'
                          ? 'text-right'
                          : colTypes[hi] === 'stt'
                          ? 'text-center'
                          : 'text-left'
                      }`}
                      style={{ color: T.textHeading }}
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {bodyRows.map((row, ri) => {
                  const cifCell = row.find((cell) => /\b(2\d{5})\b/.test(cell))
                  const rowCif = cifCell ? cifCell.match(/\b(2\d{5})\b/)?.[1] : null
                  const isSelected = Boolean(rowCif && selectedCif && String(selectedCif) === String(rowCif))
                  const isRowSuppressed = row.some(isSuppressedText)
                  return (
                    <tr
                      key={ri}
                      onClick={
                        rowCif && onSelectCustomer
                          ? (e) => {
                              e.stopPropagation()
                              onSelectCustomer(rowCif)
                            }
                          : undefined
                      }
                      title={rowCif && onSelectCustomer ? `Xem nhanh hồ sơ khách hàng CIF ${rowCif}` : undefined}
                      className={
                        rowCif && onSelectCustomer
                          ? 'transition-colors cursor-pointer hover:bg-[#e8effa]/60'
                          : 'bg-white'
                      }
                      style={{
                        backgroundColor: isSelected
                          ? T.primaryLight
                          : isRowSuppressed
                          ? '#fff6f6'
                          : T.cardBg,
                        boxShadow: isRowSuppressed ? 'inset 2.5px 0 0 #d9383a' : undefined,
                        borderBottom: ri < bodyRows.length - 1 ? `1px solid ${T.divider}` : 'none',
                      }}
                    >
                      {row.map((cell, ci) => {
                        const cType = colTypes[ci] || 'other'
                        const isAlertCell = isSuppressedText(cell)
                        return (
                          <td
                            key={ci}
                            className={`px-2.5 py-2 align-middle ${
                              cType === 'money'
                                ? 'text-right font-bold tabular-nums whitespace-nowrap'
                                : cType === 'stt'
                                ? 'text-center whitespace-nowrap'
                                : cType === 'name'
                                ? 'font-semibold whitespace-nowrap'
                                : cType === 'nowrap' || cType === 'cif'
                                ? 'whitespace-nowrap'
                                : ''
                            }`}
                            style={{
                              color: isAlertCell
                                ? T.errorDark
                                : cType === 'money' || cType === 'name'
                                ? T.textHeading
                                : cType === 'stt'
                                ? T.textMuted
                                : T.textBody,
                              fontWeight: isAlertCell ? 700 : undefined,
                            }}
                          >
                            <InlineFormatted
                              text={cell}
                              citations={citations}
                              onOpenCitation={onOpenCitation}
                              onSelectCustomer={onSelectCustomer}
                            />
                          </td>
                        )
                      })}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )
      continue
    }

    const trimmed = line.trim()
    const headingMatch = trimmed.match(/^(#{1,6})\s+(.+)$/)
    if (!trimmed) {
      blocks.push(<div key={`sp-${idx}`} className="h-1" />)
    } else if (/^-{3,}$/.test(trimmed)) {
      blocks.push(<hr key={`hr-${idx}`} className="my-2 border-0 border-t" style={{ borderColor: T.divider }} />)
    } else if (headingMatch) {
      const level = headingMatch[1].length
      const headingText = headingMatch[2]
      if (level <= 3) {
        blocks.push(
          <div
            key={`h-${idx}`}
            className="text-[13.5px] font-extrabold pt-2 pb-1 flex items-center gap-2"
            style={{ color: T.textHeading, borderBottom: `1px solid ${T.divider}` }}
          >
            <span className="w-1 h-4 rounded-xs shrink-0" style={{ backgroundColor: T.primary }} />
            <span className="min-w-0 break-words">
              <InlineFormatted
                text={headingText}
                citations={citations}
                onOpenCitation={onOpenCitation}
                onSelectCustomer={onSelectCustomer}
              />
            </span>
          </div>
        )
      } else {
        blocks.push(
          <div
            key={`h-${idx}`}
            className="text-[12.5px] font-bold pt-2 pb-0.5 break-words"
            style={{ color: T.textHeading }}
          >
            <InlineFormatted
              text={headingText}
              citations={citations}
              onOpenCitation={onOpenCitation}
              onSelectCustomer={onSelectCustomer}
            />
          </div>
        )
      }
    } else if (trimmed === '>' || trimmed.startsWith('> ')) {
      // Group consecutive blockquote lines (including empty '>' separators) into one clean script card
      const quoteParas = []
      while (idx < lines.length) {
        const qt = lines[idx].trim()
        if (qt === '>') {
          idx += 1
          continue
        }
        if (qt.startsWith('> ')) {
          quoteParas.push(qt.slice(2).trim())
          idx += 1
        } else {
          break
        }
      }
      if (quoteParas.length > 0) {
        blocks.push(
          <div
            key={`bq-${idx}`}
            className="text-[12.5px] leading-relaxed rounded-xl px-3.5 py-2.5 my-1.5 border space-y-1.5 break-words"
            style={{
              backgroundColor: T.deepWarmBg,
              borderColor: T.cardBorder,
              borderLeftWidth: 3,
              borderLeftColor: T.primary,
              color: T.textHeading,
            }}
          >
            {quoteParas.map((qp, qi) => (
              <p key={qi} className="break-words">
                <InlineFormatted
                  text={qp}
                  citations={citations}
                  onOpenCitation={onOpenCitation}
                  onSelectCustomer={onSelectCustomer}
                />
              </p>
            ))}
          </div>
        )
      }
      continue
    } else if (trimmed.startsWith('- ') || trimmed.startsWith('• ') || trimmed.startsWith('* ')) {
      blocks.push(
        <div key={`li-${idx}`} className="flex items-start gap-2 text-[12.5px] leading-relaxed">
          <span className="w-1.5 h-1.5 rounded-full mt-2 shrink-0" style={{ backgroundColor: T.primary }} />
          <div className="flex-1 min-w-0 break-words">
            <InlineFormatted
              text={trimmed.slice(2)}
              citations={citations}
              onOpenCitation={onOpenCitation}
              onSelectCustomer={onSelectCustomer}
            />
          </div>
        </div>
      )
    } else {
      blocks.push(
        <p key={`p-${idx}`} className="text-[12.5px] leading-relaxed break-words" style={{ color: T.textBody }}>
          <InlineFormatted
            text={trimmed}
            citations={citations}
            onOpenCitation={onOpenCitation}
            onSelectCustomer={onSelectCustomer}
          />
        </p>
      )
    }
    idx += 1
  }

  return <div className="space-y-1.5 min-w-0 max-w-full">{blocks}</div>
}

/**
 * Inline Human-in-the-Loop Lead Confirmation Card embedded directly in the chat bubble.
 */
function InlineLeadActionCard({ card, username, onLeadCreated, onGoToLeads, showToast }) {
  const [productCode, setProductCode] = useState(card.suggested_product_code || 'VAB_VISA_PLATINUM')
  const [notes, setNotes] = useState(card.default_notes || '')
  const [status, setStatus] = useState('PENDING') // PENDING | SAVING | CONFIRMED | REJECTED
  const [createdLead, setCreatedLead] = useState(null)

  if (card.type === 'LEAD_BLOCKED') {
    return (
      <div
        className="mt-2.5 rounded-xl p-3.5 border space-y-1.5"
        style={{ backgroundColor: T.errorBg, borderColor: '#efc2b7' }}
      >
        <div className="flex items-center gap-2 text-xs font-extrabold" style={{ color: T.errorDark }}>
          <AlertTriangle className="w-4 h-4 shrink-0" />
          Chặn tạo Lead — {card.rule}
        </div>
        <div className="text-xs leading-relaxed" style={{ color: T.errorDark }}>
          {card.custom_message ? (
            card.custom_message
          ) : (
            <>
              Khách hàng <strong>{card.full_name}</strong> (CIF {card.cif}) đang có phiếu sự cố mở{' '}
              <code className="font-mono font-bold px-1 rounded bg-white/70">{card.ticket_id}</code> ({card.reason}).
              Hệ thống chặn tạo Lead chào bán để bảo vệ trải nghiệm khách hàng.
            </>
          )}
        </div>
      </div>
    )
  }

  const products = card.products || []
  const selectedProd = products.find((p) => p.code === productCode) || {
    code: productCode,
    name: card.suggested_product_name || productCode,
  }

  const handleConfirm = async () => {
    setStatus('SAVING')
    try {
      const res = await api.createLead({
        request_id: card.request_id,
        cif: String(card.cif),
        username,
        product_code: selectedProd.code,
        product_name: selectedProd.name,
        notes,
      })
      setCreatedLead(res.lead)
      setStatus('CONFIRMED')
      showToast?.(`Đã tạo Lead ${res.lead.lead_id} cho ${card.full_name}`)
      onLeadCreated?.()
    } catch (err) {
      setStatus('PENDING')
      showToast?.(err.message, 'error')
    }
  }

  if (status === 'CONFIRMED' && createdLead) {
    return (
      <div
        className="mt-2.5 rounded-xl px-3.5 py-2.5 border flex items-center justify-between gap-2 flex-wrap"
        style={{ backgroundColor: T.successBg, borderColor: '#b8e4cf' }}
      >
        <div className="flex items-center gap-2 text-xs font-bold" style={{ color: T.successDark }}>
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>
            Đã tạo Lead <span className="font-mono">#{createdLead.lead_id}</span> — {createdLead.product_name} cho khách{' '}
            <strong>{card.full_name}</strong>
          </span>
        </div>
        <button
          type="button"
          onClick={onGoToLeads}
          className="inline-flex items-center gap-1 text-xs font-extrabold underline cursor-pointer"
          style={{ color: T.successDark }}
        >
          Xem Lead <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>
    )
  }

  if (status === 'REJECTED') {
    return (
      <div
        className="mt-2.5 rounded-xl px-3.5 py-2 border text-xs font-medium"
        style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textMuted }}
      >
        Đã hủy đề xuất tạo Lead cho khách hàng <strong>{card.full_name}</strong> theo quyết định của RM.
      </div>
    )
  }

  return (
    <div
      className="mt-2.5 rounded-xl p-3.5 border space-y-2.5 bg-white"
      style={{ borderColor: '#b8cce8', boxShadow: '0 2px 10px rgba(30,68,133,0.10)' }}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs font-extrabold" style={{ color: T.textHeading }}>
          <Sparkles className="w-3.5 h-3.5" style={{ color: T.primary }} />
          Xác nhận tạo Lead
        </div>
        <span
          className="text-xs font-bold px-2 py-0.5 rounded-full"
          style={{ backgroundColor: T.primaryLight, color: T.primary }}
        >
          Chờ RM duyệt
        </span>
      </div>

      <div className="text-xs flex items-center gap-2 flex-wrap" style={{ color: T.textBody }}>
        <span>Khách hàng:</span>
        <strong style={{ color: T.textHeading }}>{card.full_name}</strong>
        <span className="font-mono text-xs px-1.5 py-0.5 rounded" style={{ backgroundColor: T.warmBg }}>
          CIF {card.cif}
        </span>
        <span className="text-xs" style={{ color: T.textMuted }}>
          · {card.segment} · {card.branch_id}
        </span>
      </div>

      {card.contact_warning && (
        <div
          className="rounded-lg px-2.5 py-2 border text-xs leading-snug flex items-start gap-2"
          style={{ backgroundColor: T.warningBg, borderColor: '#f5d08a', color: T.textHeading }}
        >
          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" style={{ color: T.warning }} />
          <span>{card.contact_warning}</span>
        </div>
      )}

      <div className="space-y-2">
        <div>
          <label className="block text-xs font-bold mb-1" style={{ color: T.textSecondary }}>
            * Sản phẩm quan tâm
          </label>
          <VabSelect
            value={productCode}
            onChange={setProductCode}
            className="w-full"
            menuMinWidth={260}
            options={products.map((p) => ({ value: p.code, label: p.name }))}
          />
          <div className="text-xs mt-1" style={{ color: T.textMuted }}>
            AI gợi ý từ ngữ cảnh: <strong>{card.suggested_product_name}</strong>
          </div>
        </div>

        <div>
          <label className="block text-xs font-bold mb-1" style={{ color: T.textSecondary }}>
            Ghi chú tư vấn
          </label>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="w-full text-xs bg-white border rounded-lg px-3 py-2 focus:outline-none focus:border-[#1e4485]"
            style={{ borderColor: T.cardBorder, color: T.textBody }}
          />
        </div>
      </div>

      <div className="flex items-center justify-end gap-2 pt-1">
        <button
          type="button"
          onClick={() => setStatus('REJECTED')}
          disabled={status === 'SAVING'}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold border bg-white hover:bg-[#f5f8fd] cursor-pointer"
          style={{ borderColor: T.cardBorder, color: T.textSecondary }}
        >
          Không đồng ý
        </button>
        <button
          type="button"
          onClick={handleConfirm}
          disabled={status === 'SAVING'}
          className="px-4 py-1.5 rounded-lg text-xs font-bold text-white cursor-pointer disabled:opacity-50"
          style={{ backgroundColor: T.primary }}
        >
          {status === 'SAVING' ? 'Đang lưu...' : 'Đồng ý tạo Lead'}
        </button>
      </div>
    </div>
  )
}

export default function AiAgentWorkspace({
  username,
  currentUser,
  launchPayload,
  onClearLaunch,
  onOpenCitation,
  onOpenCustomer360,
  onLeadCreated,
  onGoToLeads,
  showToast,
}) {
  const [topic,chooseTopic]=useState(null)
  const [catalog, setCatalog] = useState(null)
  const [selectedAgentId, setSelectedAgentId] = useState('general_rm')
  const [enabledTools, setEnabledTools] = useState(null) // null = use persona defaults
  const [showTools, setShowTools] = useState(false)
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [messages, setMessages] = useState([])
  const [activeCif, setActiveCif] = useState(null)
  const [drawerCif, setDrawerCif] = useState(null)
  const [sessionId, setSessionId] = useState(() => `sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`)
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [selectedTraceIdx, setSelectedTraceIdx] = useState(null)
  const [showTrace, setShowTrace] = useState(false)
  const [expandedSteps, setExpandedSteps] = useState({})
  const [expandedSources, setExpandedSources] = useState({})
  const [feedbackMap, setFeedbackMap] = useState({})
  const [mobilePane, setMobilePane] = useState('chat') // 'chat' | 'trace' on < lg

  const chatBottomRef = useRef(null)
  const lastLaunchIdRef = useRef(null)

  useEffect(() => {
    let alive = true
    api
      .getAgentCatalog(username)
      .then((res) => {
        if (alive) setCatalog(res)
      })
      .catch((err) => showToast?.(err.message, 'error'))
    return () => {
      alive = false
    }
  }, [username])

  // Sync enabledTools to active persona's default tools when persona or catalog changes
  useEffect(() => {
    const ag = (catalog?.agents || []).find((a) => a.id === selectedAgentId) || catalog?.agents?.[0]
    if (ag?.tools) {
      setEnabledTools([...ag.tools])
    }
  }, [catalog, selectedAgentId])

  const toggleTool = (toolId) => {
    setEnabledTools((prev) => {
      const base = prev ?? currentAgent?.tools ?? []
      return base.includes(toolId) ? base.filter((t) => t !== toolId) : [...base, toolId]
    })
  }

  // Reset conversation when switching user role so RLS demonstration is crystal clear!
  useEffect(() => {
    setMessages([])
    setActiveCif(null)
    setDrawerCif(null)
    setSessionId(`sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`)
    setSelectedTraceIdx(null)
    setExpandedSteps({})
    setFeedbackMap({})
  }, [username])

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const sendMessage = async (qText, overrideCif = null, overrideSessionId = null) => {
    const q = String(qText ?? input).trim()
    if (!q || loading) return
    setInput('')

    const historyPayload = messages
      .filter((m) => m.role === 'user' || m.role === 'assistant')
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.role === 'user' ? m.content : m.answer }))

    const userMsg = { id: `u-${Date.now()}`, role: 'user', content: q }
    setMessages((prev) => [...prev, userMsg])
    setLoading(true)

    const effectiveSessionId = overrideSessionId || sessionId

    try {
      const res = await api.agentChat({
        question: q,
        username,
        agent_id: selectedAgentId,
        active_cif: overrideCif ?? activeCif,
        history: historyPayload,
        enabled_tools: enabledTools ?? undefined,
        session_id: effectiveSessionId,
      })
      const assistantMsg = {
        id: `a-${Date.now()}`,
        role: 'assistant',
        answeredAt: Date.now(),
        ...res,
      }
      setMessages((prev) => {
        const next = [...prev, assistantMsg]
        setSelectedTraceIdx(next.length - 1)
        return next
      })
      if (res.session_id && res.session_id !== sessionId) {
        setSessionId(res.session_id)
      }
      if (res.active_cif) {
        setActiveCif(String(res.active_cif))
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { id: `e-${Date.now()}`, role: 'error', content: err.message || 'Lỗi kết nối AI Agent' },
      ])
    } finally {
      setLoading(false)
    }
  }

  // Handle 1-click "Hỏi AI" handoff from Customer List / Customer 360, or "Chat ngay" from Agent Builder
  useEffect(() => {
    if (!launchPayload || launchPayload.id === lastLaunchIdRef.current) return
    lastLaunchIdRef.current = launchPayload.id
    const targetAgentId = launchPayload.agentId || 'general_rm'
    setSelectedAgentId(targetAgentId)
    setMessages([])
    setSelectedTraceIdx(null)
    const freshSid = `sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`
    setSessionId(freshSid)
    if (launchPayload.onlySelect) {
      setActiveCif(null)
      api
        .getAgentCatalog(username)
        .then((res) => setCatalog(res))
        .catch(() => {})
      onClearLaunch?.()
      return
    }
    setActiveCif(launchPayload.cif ? String(launchPayload.cif) : null)
    const prompt =
      launchPayload.prompt ||
      `Hồ sơ 360 khách hàng CIF ${launchPayload.cif}${launchPayload.full_name ? ` (${launchPayload.full_name})` : ''}: tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?`
    sendMessage(prompt, launchPayload.cif ? String(launchPayload.cif) : null, freshSid)
    onClearLaunch?.()
  }, [launchPayload])

  const handleFeedback = async (msg, rating) => {
    if (!msg.event_id) return
    setFeedbackMap((prev) => ({ ...prev, [msg.id]: rating }))
    try {
      await api.sendAgentFeedback({ event_id: msg.event_id, rating, username })
      const kbmChunkIds = (msg.citations || []).map((c) => c.chunk_id).filter((id) => typeof id === 'number')
      if (kbmChunkIds.length > 0) {
        api.submitKbFeedback({
          query_text: msg.question || '',
          chunk_ids: kbmChunkIds,
          rating: rating > 0 ? 'UP' : 'DOWN',
          agent_id: selectedAgentId || '',
        }).catch(() => {})
      }
      showToast?.(rating > 0 ? 'Đã ghi nhận phản hồi hữu ích (👍)' : 'Đã ghi nhận góp ý cải thiện (👎)')
    } catch (err) {
      showToast?.(err.message, 'error')
    }
  }

  const handleNewChat = () => {
    setMessages([])
    setActiveCif(null)
    setSessionId(`sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`)
    setSelectedTraceIdx(null)
    setExpandedSteps({})
  }

  const agents = catalog?.agents || []
  const currentAgent = agents.find((a) => a.id === selectedAgentId) || agents[0]
  const promptGroups = catalog?.prompt_groups || []

  const activeTraceMsg =
    selectedTraceIdx !== null && messages[selectedTraceIdx]?.trace
      ? messages[selectedTraceIdx]
      : [...messages].reverse().find((m) => m.trace)
  const activeTrace = activeTraceMsg?.trace || null

  const groupIcon = (iconName) => {
    if (iconName === 'table') return <Table2 className="w-3.5 h-3.5" style={{ color: T.primaryDark }} />
    if (iconName === 'user') return <UserCheck className="w-3.5 h-3.5" style={{ color: T.blue }} />
    if (iconName === 'book') return <BookOpen className="w-3.5 h-3.5" style={{ color: T.textSecondary }} />
    return <Shield className="w-3.5 h-3.5" style={{ color: T.error }} />
  }

  const [rail, setRail] = useState(() => (typeof window !== 'undefined' ? window.innerWidth >= 1024 : true))
  const [picker, pick] = useState(false)
  const [library, browse] = useState(false)
  const [toolsModal, setToolsModal] = useState(false)
  const [toolSearch, setToolSearch] = useState('')
  const [toolOnlyActive, setToolOnlyActive] = useState(false)
  const [search, query] = useState('')
  const [copiedId, setCopiedId] = useState(null)

  const storageKey = `vab-ai-threads-${username || 'anon'}`
  const [threads, setThreads] = useState(() => {
    try {
      const raw = typeof window !== 'undefined' ? window.localStorage.getItem(storageKey) : null
      const parsed = raw ? JSON.parse(raw) : []
      return Array.isArray(parsed) ? parsed : []
    } catch {
      return []
    }
  })

  useEffect(() => {
    try {
      const raw = typeof window !== 'undefined' ? window.localStorage.getItem(storageKey) : null
      const parsed = raw ? JSON.parse(raw) : []
      setThreads(Array.isArray(parsed) ? parsed : [])
    } catch {
      setThreads([])
    }
  }, [storageKey])

  const persistThreads = (next) => {
    try {
      if (typeof window !== 'undefined') {
        window.localStorage.setItem(storageKey, JSON.stringify(next.slice(0, 30)))
      }
    } catch {
      // ignore storage quota errors
    }
  }

  const prompts = promptGroups.flatMap((g) =>
    (g.prompts || []).map((p, i) => ({
      ...p,
      key: `${g.id}-${i}`,
      category: g.id,
      group: g.title,
      icon: g.icon,
    }))
  )
  const fallbackQuick = [
    { key: 'q-1', text: 'Tóm tắt hồ sơ CIF 200001', icon: 'user' },
    { key: 'q-2', text: 'Đăng ký Smart OTP thế nào?', icon: 'book' },
    { key: 'q-3', text: 'Top 5 khách hàng theo tài sản', icon: 'table' },
  ]
  const groupPicks = promptGroups
    .filter((g) => g.prompts?.length)
    .slice(0, 3)
    .map((g) => prompts.find((p) => p.category === g.id))
    .filter(Boolean)
  const quick = groupPicks.length
    ? groupPicks.concat(prompts.filter((p) => !groupPicks.includes(p))).slice(0, 3)
    : fallbackQuick

  useEffect(() => {
    if (!messages.length || loading) return
    setThreads((old) => {
      const existing = old.find((x) => x.sessionId === sessionId)
      const thread = {
        sessionId,
        messages,
        activeCif,
        selectedAgentId,
        pin: Boolean(existing?.pin),
        title: messages.find((m) => m.role === 'user')?.content || 'Hội thoại mới',
      }
      const next = [thread, ...old.filter((x) => x.sessionId !== sessionId)].slice(0, 30)
      next.sort((a, b) => Number(Boolean(b.pin)) - Number(Boolean(a.pin)))
      persistThreads(next)
      return next
    })
  }, [messages, loading, sessionId, activeCif, selectedAgentId])

  function togglePin(sid, ev) {
    ev.stopPropagation()
    setThreads((old) => {
      const next = old.map((t) => (t.sessionId === sid ? { ...t, pin: !t.pin } : t))
      next.sort((a, b) => Number(Boolean(b.pin)) - Number(Boolean(a.pin)))
      persistThreads(next)
      return next
    })
  }

  function handleCopy(msgId, text) {
    const clean = sanitizeBusinessText(text)
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(clean).catch(() => {})
    }
    setCopiedId(msgId)
    showToast?.('Đã sao chép câu trả lời')
    setTimeout(() => setCopiedId((cur) => (cur === msgId ? null : cur)), 1800)
  }

  function switchChat(thread) {
    if (loading) return
    setInput('')
    setSelectedTraceIdx(null)
    setExpandedSteps({})
    setMobilePane('chat')
    setShowAdvanced(false)
    pick(false)
    if (typeof window !== 'undefined' && window.innerWidth < 1024) setRail(false)
    if (!thread) {
      handleNewChat()
      return
    }
    setMessages(thread.messages || [])
    setActiveCif(thread.activeCif || null)
    setSessionId(thread.sessionId)
    if (thread.selectedAgentId) setSelectedAgentId(thread.selectedAgentId)
  }

  const missingTools = currentAgent?.paused_tools || []
  const agentPaused = missingTools.length > 0 && missingTools.length >= currentAgent.tools.length
  const disabled = loading || agentPaused
  const toolsTotal = currentAgent?.tools?.length || 0
  const toolsOn = enabledTools ? enabledTools.length : toolsTotal
  const toolsReduced = Boolean(enabledTools && currentAgent && enabledTools.length < currentAgent.tools.length)
  const today=new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Ho_Chi_Minh'})
  const usage=threads.flatMap(t=>t.messages).reduce((sum,m)=>{
    if(!m.answeredAt)return sum
    const day=new Date(m.answeredAt).toLocaleDateString('sv-SE',{timeZone:'Asia/Ho_Chi_Minh'})
    const count=Number(m.trace?.stats?.tokens_in||0)+Number(m.trace?.stats?.tokens_out||0)
    if(day===today)sum.today+=count
    if(day.slice(0,7)===today.slice(0,7))sum.month+=count
    return sum
  },{today:0,month:0})
  const tokenFooter=<span title="Tổng từ các hội thoại còn lưu trên trình duyệt này">Hôm nay · {usage.today.toLocaleString('vi-VN')} token　Tháng này · {usage.month.toLocaleString('vi-VN')} token</span>

  const pinnedThreads = threads.filter((t) => t.pin)
  const recentThreads = threads.filter((t) => !t.pin)

  const renderHistRow = (t) => {
    const isAct = t.sessionId === sessionId && messages.length > 0
    const agName = agents.find((a) => a.id === t.selectedAgentId)?.short_name || ''
    return (
      <div className={`vab-gpt-hist-item ${isAct ? 'is-active' : ''}`} key={t.sessionId}>
        <button type="button" disabled={loading} onClick={() => switchChat(t)} className="vab-gpt-hist-main">
          <div className="vab-gpt-hist-title">{t.title || 'Hội thoại mới'}</div>
          <div className="vab-gpt-hist-meta">
            {agName}
            {t.activeCif ? ` · CIF ${t.activeCif}` : ` · ${(t.messages || []).length} tin`}
          </div>
        </button>
        <button
          type="button"
          className={`vab-gpt-pin-btn ${t.pin ? 'is-pinned' : ''}`}
          title={t.pin ? 'Bỏ ghim hội thoại' : 'Ghim hội thoại'}
          aria-label={t.pin ? 'Bỏ ghim hội thoại' : 'Ghim hội thoại'}
          onClick={(ev) => togglePin(t.sessionId, ev)}
        >
          <Pin size={13} />
        </button>
      </div>
    )
  }

  const renderComposer = (isEmpty) => (
    <form
      className="vab-gpt-composer-shell"
      onSubmit={(e) => {
        e.preventDefault()
        if (!disabled) sendMessage()
      }}
    >
      <div className="vab-gpt-composer">
        <textarea
          rows={isEmpty ? 2 : 1}
          aria-label="Tin nhắn"
          className="vab-gpt-textarea"
          value={input}
          disabled={disabled}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              e.currentTarget.form.requestSubmit()
            }
          }}
          placeholder={
            activeCif
              ? `Hỏi tiếp về CIF ${activeCif}, tra tài liệu hoặc yêu cầu tạo Lead…`
              : 'Hỏi bất kỳ điều gì về khách hàng (CIF / tên), danh mục, quy định hoặc tạo Lead…'
          }
        />
        <div className="vab-gpt-composer-bar">
          <div className="flex items-center gap-1.5 flex-wrap min-w-0">
            <button
              className={`vab-gpt-composer-pill ${toolsReduced || toolsModal ? 'is-active' : ''}`}
              type="button"
              onClick={() => {
                setToolSearch('')
                setToolOnlyActive(false)
                setToolsModal(true)
              }}
              title="Bật / tắt công cụ của trợ lý"
            >
              <SlidersHorizontal size={14} />
              <span>
                Công cụ {toolsOn}/{toolsTotal}
              </span>
            </button>
            {activeCif && (
              <span
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold border"
                style={{
                  backgroundColor: T.primaryLight,
                  borderColor: 'rgba(30,68,133,0.25)',
                  color: T.primaryDark,
                }}
              >
                <button
                  type="button"
                  onClick={() => setDrawerCif(String(activeCif))}
                  className="hover:underline cursor-pointer"
                  title="Mở nhanh hồ sơ 360"
                >
                  CIF {activeCif}
                </button>
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => setActiveCif(null)}
                  className="hover:opacity-70 cursor-pointer ml-0.5"
                  title="Bỏ gắn ngữ cảnh CIF"
                  aria-label="Bỏ gắn ngữ cảnh CIF"
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            )}
          </div>
          <button
            type="submit"
            disabled={disabled || !input.trim()}
            className="vab-gpt-send-btn"
            title="Gửi tin nhắn (Enter)"
            aria-label="Gửi tin nhắn"
          >
            <ArrowUp size={18} />
          </button>
        </div>
      </div>
    </form>
  )

  const normStr = (v) =>
    String(v || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .replaceAll('đ', 'd')

  const filteredToolsForModal = (currentAgent?.tools || []).filter((tid) => {
    const isOn = (enabledTools ?? currentAgent?.tools ?? []).includes(tid)
    if (toolOnlyActive && !isOn) return false
    const badge = currentAgent?.tool_badges?.find((tb) => tb.id === tid)?.label || tid
    return normStr(`${tid} ${badge}`).includes(normStr(toolSearch.trim()))
  })

  return (
    <div className="vab-gpt-shell fade-up">
      {rail && (
        <button
          type="button"
          className="vab-gpt-sidebar-backdrop"
          onClick={() => setRail(false)}
          aria-label="Đóng danh sách"
        />
      )}
      <aside className={'vab-gpt-sidebar ' + (rail ? '' : 'is-closed')} inert={!rail ? true : undefined} aria-label="Lịch sử hội thoại">
        <div className="vab-gpt-side-top">
          <span className="text-xs font-bold pl-2" style={{ color: T.textMuted }}>
            Hội thoại
          </span>
          <button
            type="button"
            className="vab-gpt-icon-btn"
            aria-label="Thu gọn hội thoại"
            title="Thu gọn thanh hội thoại"
            onClick={() => setRail(false)}
          >
            <PanelLeft size={17} />
          </button>
        </div>
        <button type="button" className="vab-gpt-newchat-btn" disabled={loading} onClick={() => switchChat(null)}>
          <SquarePen size={16} />
          <span>Hội thoại mới</span>
        </button>
        <div className="vab-gpt-hist-scroll">
          {!threads.length ? (
            <div className="px-3 py-8 text-center text-xs leading-relaxed" style={{ color: T.textMuted }}>
              Chưa có hội thoại
            </div>
          ) : (
            <>
              {pinnedThreads.length > 0 && (
                <>
                  <div className="vab-gpt-hist-label">Đã ghim</div>
                  {pinnedThreads.map(renderHistRow)}
                </>
              )}
              {recentThreads.length > 0 && (
                <>
                  <div className="vab-gpt-hist-label">Gần đây</div>
                  {recentThreads.map(renderHistRow)}
                </>
              )}
            </>
          )}
        </div>
      </aside>

      <div className="vab-gpt-main">
        <header className={`vab-gpt-topbar ${messages.length > 0 ? 'has-messages' : ''}`}>
          <div className="flex items-center gap-1 min-w-0">
            {!rail && (
              <>
                <button
                  type="button"
                  className="vab-gpt-icon-btn"
                  aria-label="Mở danh sách hội thoại"
                  title="Mở lịch sử hội thoại"
                  onClick={() => setRail(true)}
                >
                  <PanelLeft size={17} />
                </button>
                <button
                  type="button"
                  disabled={loading}
                  className="vab-gpt-icon-btn"
                  aria-label="Hội thoại mới"
                  title="Hội thoại mới"
                  onClick={() => switchChat(null)}
                >
                  <SquarePen size={16} />
                </button>
              </>
            )}

            <div
              className="vab-gpt-model-wrap"
              onBlur={(e) => {
                if (!e.currentTarget.contains(e.relatedTarget)) pick(false)
              }}
              onKeyDown={(e) => {
                if (e.key === 'Escape') pick(false)
              }}
            >
              <button
                type="button"
                className="vab-gpt-model-btn"
                disabled={loading}
                aria-expanded={picker}
                onClick={() => pick(!picker)}
              >
                <span className="truncate">{currentAgent?.short_name || currentAgent?.name || 'Chọn Agent'}</span>
                {currentAgent?.badge && (
                  <span className="vab-gpt-model-badge hidden sm:inline-flex">{currentAgent.badge}</span>
                )}
                <ChevronDown size={15} className="shrink-0 opacity-65" />
              </button>
              {picker && (
                <div className="vab-gpt-model-menu" role="menu">
                  {agents.map((a) => {
                    const isSel = a.id === selectedAgentId
                    return (
                      <button
                        key={a.id}
                        type="button"
                        role="menuitemradio"
                        aria-checked={isSel}
                        className={'vab-gpt-model-item ' + (isSel ? 'is-selected' : '')}
                        onClick={() => {
                          if (a.id !== selectedAgentId) {
                            switchChat(null)
                            setSelectedAgentId(a.id)
                          }
                          pick(false)
                        }}
                      >
                        <div className="flex items-start gap-2.5 min-w-0">
                          <div
                            className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0 mt-0.5"
                            style={{
                              backgroundColor: isSel ? T.primary : T.warmBg,
                              color: isSel ? '#ffffff' : T.primary,
                            }}
                          >
                            <Bot className="w-3.5 h-3.5" />
                          </div>
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5 flex-wrap">
                              <span className="text-[13px] font-bold" style={{ color: T.textHeading }}>
                                {a.short_name || a.name}
                                {a.status === 'DRAFT' ? ' · Thử nháp' : ''}
                              </span>
                              {a.badge && (
                                <span
                                  className="text-[10px] font-bold px-1.5 py-0.5 rounded-full"
                                  style={{ backgroundColor: isSel ? T.cardBg : T.warmBg, color: T.textMuted }}
                                >
                                  {a.badge}
                                </span>
                              )}
                            </div>
                            {a.description && (
                              <div className="text-[11.5px] mt-0.5 leading-snug" style={{ color: T.textMuted }}>
                                {plainAgentText(a.description)}
                              </div>
                            )}
                          </div>
                        </div>
                        {isSel && (
                          <span className="shrink-0 mt-1" style={{ color: T.primary }}>
                            <Check size={15} />
                          </span>
                        )}
                      </button>
                    )
                  })}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            {activeTrace && (
              <button
                type="button"
                onClick={() => setShowTrace((cur) => !cur)}
                className={`vab-gpt-ghost-btn ${showTrace ? 'is-active' : ''}`}
                title="Xem / ẩn Vết truy xuất SQL & RAG"
              >
                <Database className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">{showTrace ? 'Ẩn Trace' : 'Trace'}</span>
              </button>
            )}
            <button
              type="button"
              className={`vab-gpt-ghost-btn ${showAdvanced ? 'is-active' : ''}`}
              aria-label="Nâng cao"
              aria-expanded={showAdvanced}
              title="Phạm vi dữ liệu, công cụ và nhật ký xử lý"
              onClick={() => setShowAdvanced(!showAdvanced)}
            >
              <SlidersHorizontal size={15} />
              <span className="hidden sm:inline">Nâng cao</span>
            </button>
          </div>
        </header>

        {showAdvanced && (
          <div className="vab-gpt-adv-strip space-y-2.5">
            <div className="flex items-center justify-between gap-2 flex-wrap text-xs" style={{ color: T.textSecondary }}>
              <div className="flex items-center gap-2 min-w-0 flex-wrap">
                <Lock className="w-3.5 h-3.5 shrink-0" style={{ color: T.primaryDark }} />
                <span className="truncate">
                  <strong>Phạm vi:</strong>{' '}
                  <span className="font-semibold" style={{ color: T.textHeading }}>
                    {catalog?.scope_summary || `${currentUser?.branch_id || 'Toàn hàng'}`}
                  </span>
                </span>
                <span className="text-xs font-semibold shrink-0" style={{ color: T.textMuted }}>
                  ·{' '}
                  {currentUser?.role_name === 'HO_ADMIN' &&
                  !['GEMINI_LIVE', 'OCI_GENAI_LIVE'].includes(catalog?.ai_status?.ai_mode)
                    ? 'Kho tri thức nội bộ'
                    : 'Điều phối qua AI Gateway'}
                </span>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="button"
                  onClick={() => setShowTools((s) => !s)}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-bold border bg-white cursor-pointer"
                  style={{
                    borderColor: toolsReduced ? T.accent : T.cardBorder,
                    color: toolsReduced ? T.errorDark : T.textSecondary,
                  }}
                >
                  Công cụ ({toolsOn}/{toolsTotal})
                  {showTools ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
                </button>
                <button
                  type="button"
                  onClick={() => setShowTrace((v) => !v)}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-bold border transition cursor-pointer"
                  style={{
                    borderColor: showTrace ? T.primary : T.cardBorder,
                    backgroundColor: showTrace ? T.primaryLight : T.cardBg,
                    color: showTrace ? T.primaryDark : T.textSecondary,
                  }}
                  title="Bật / tắt nhật ký xử lý của câu trả lời"
                  aria-label="Bật / tắt nhật ký xử lý của câu trả lời"
                >
                  <Database className="w-3.5 h-3.5" />
                  {showTrace ? 'Ẩn nhật ký xử lý' : 'Nhật ký xử lý'}
                </button>
              </div>
            </div>

            {showTools && currentAgent && (
              <div className="pt-2 space-y-2" style={{ borderTop: `1px solid ${T.divider}` }}>
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="text-xs font-semibold" style={{ color: T.textSecondary }}>
                    Công cụ đang dùng ({toolsOn}/{toolsTotal})
                  </span>
                  <div className="flex items-center gap-1.5 text-xs">
                    <button
                      type="button"
                      onClick={() => setEnabledTools([...currentAgent.tools])}
                      className="px-2 py-0.5 rounded-md font-semibold border bg-white hover:bg-[#e8effa] cursor-pointer"
                      style={{ borderColor: T.cardBorder, color: T.primary }}
                    >
                      Bật tất cả
                    </button>
                    <button
                      type="button"
                      onClick={() => setEnabledTools([])}
                      className="px-2 py-0.5 rounded-md font-semibold border bg-white hover:bg-[#fdecec] cursor-pointer"
                      style={{ borderColor: T.cardBorder, color: T.errorDark }}
                    >
                      Tắt tất cả
                    </button>
                  </div>
                </div>
                <div className="flex items-center gap-1.5 flex-wrap">
                  {currentAgent.tool_badges?.map((tb) => {
                    const isOn = (enabledTools ?? currentAgent.tools).includes(tb.id)
                    return (
                      <button
                        key={tb.id}
                        type="button"
                        role="switch"
                        aria-checked={isOn}
                        onClick={() => toggleTool(tb.id)}
                        className="inline-flex items-center gap-2 text-xs font-semibold px-2.5 py-1.5 rounded-xl border transition cursor-pointer"
                        style={{
                          backgroundColor: isOn ? T.primaryLight : T.warmBg,
                          borderColor: isOn ? T.primary : T.cardBorder,
                          color: isOn ? T.textHeading : T.textLight,
                        }}
                      >
                        <span
                          className="relative inline-flex items-center w-7 h-4 rounded-full transition-colors shrink-0"
                          style={{ backgroundColor: isOn ? T.primary : T.textLight }}
                        >
                          <span
                            className="inline-block w-3 h-3 rounded-full bg-white shadow-xs transform transition-transform"
                            style={{ transform: isOn ? 'translateX(14px)' : 'translateX(2px)' }}
                          />
                        </span>
                        <span className={isOn ? '' : 'line-through'}>{tb.label}</span>
                      </button>
                    )
                  })}
                </div>
              </div>
            )}
          </div>
        )}

        {/* ================= BODY: CENTERED CHATGPT EMPTY STATE OR ACTIVE THREAD ================= */}
        {!messages.length ? (
          <div className="vab-gpt-empty-wrap">
            <div className="vab-gpt-empty-center">
              <div className="vab-gpt-greeting">
                <h2>Hôm nay tôi có thể giúp gì cho bạn?</h2>
                {missingTools.length > 0 && (
                  <p role="alert" style={{ color: agentPaused ? T.errorDark : T.warningDark }}>
                    {agentPaused ? 'Agent tạm dừng' : 'Công cụ chưa dùng được'} ·{' '}
                    {missingTools
                      .map((id) => currentAgent.tool_badges?.find((tb) => tb.id === id)?.label || id)
                      .join(', ')}
                  </p>
                )}
              </div>
              {renderComposer(true)}
              <div className="vab-gpt-sug-wrap">
                <div className="assist-heading">
                  <span className="flex items-center gap-2">
                    <Sparkles size={15} />
                    Gợi ý nhanh
                  </span>
                  <button type="button" onClick={() => browse(true)}>
                    Xem tất cả <ChevronRight size={14} />
                  </button>
                </div>
                <div className="assist-picks">
                  {quick.map((p) => (
                    <button
                      key={p.key || p.text}
                      type="button"
                      disabled={disabled}
                      title={p.text}
                      className="vab-gpt-prompt-card"
                      onClick={() => sendMessage(p.text)}
                    >
                      {groupIcon(p.icon)}
                      <span>{p.text}</span>
                    </button>
                  ))}
                </div>
              </div>
            </div>
            <div className="vab-gpt-quota-foot">
              <div className="text-[11px]" style={{ color: T.textMuted }}>
                {tokenFooter}
              </div>
            </div>
          </div>
        ) : (
          <>
            <div className="vab-gpt-thread-scroll">
              <div className="vab-gpt-thread-inner">
                {messages.map((m, idx) => {
                  if (m.role === 'user') {
                    return (
                      <div key={m.id} className="vab-gpt-user-row">
                        <div className="vab-gpt-user-bubble">{m.content}</div>
                      </div>
                    )
                  }
                  if (m.role === 'error') {
                    return (
                      <div
                        key={m.id}
                        className="rounded-2xl px-4 py-3 text-xs border"
                        style={{ backgroundColor: T.errorBg, borderColor: '#efc2b7', color: T.errorDark }}
                      >
                        {m.content}
                      </div>
                    )
                  }
                  return (
                    <div
                      key={m.id}
                      onClick={() => m.trace && setSelectedTraceIdx(idx)}
                      className={`vab-gpt-ai-row ${showTrace && selectedTraceIdx === idx ? 'is-trace-selected' : ''}`}
                      style={{ cursor: m.trace && showTrace ? 'pointer' : 'default' }}
                    >
                      <div className="vab-gpt-ai-avatar">
                        <Sparkles className="w-3.5 h-3.5" />
                      </div>
                      <div className="vab-gpt-ai-body">
                        {m.steps?.length > 0 && (
                          <div>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation()
                                setExpandedSteps((prev) => ({ ...prev, [m.id]: !prev[m.id] }))
                              }}
                              className="vab-gpt-thought-btn"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" style={{ color: T.success }} />
                              <span>
                                Đã dùng {m.trace?.stats?.tool_count || m.steps.length} công cụ ·{' '}
                                {((m.trace?.stats?.total_ms || 400) / 1000).toFixed(1)}s
                              </span>
                              {expandedSteps[m.id] ? (
                                <ChevronDown className="w-3.5 h-3.5" />
                              ) : (
                                <ChevronRight className="w-3.5 h-3.5" />
                              )}
                            </button>

                            {expandedSteps[m.id] && (
                              <div
                                className="mt-1.5 rounded-xl border p-2.5 space-y-1.5"
                                style={{ borderColor: T.divider, backgroundColor: T.warmBg }}
                              >
                                {m.steps.map((st, si) => (
                                  <div key={si} className="flex items-center justify-between text-xs">
                                    <div className="flex items-center gap-2">
                                      {st.status === 'blocked' ? (
                                        <AlertTriangle className="w-3.5 h-3.5" style={{ color: T.error }} />
                                      ) : (
                                        <CheckCircle2 className="w-3.5 h-3.5" style={{ color: T.success }} />
                                      )}
                                      <span style={{ color: st.status === 'blocked' ? T.errorDark : T.textBody }}>
                                        {st.label}
                                      </span>
                                    </div>
                                    <span className="font-mono text-xs" style={{ color: T.textMuted }}>
                                      {(st.duration_ms / 1000).toFixed(2)}s
                                    </span>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        )}

                        {m.ui_cards?.length > 0 && (
                          <RichUiCards
                            cards={m.ui_cards}
                            onSelectCustomer={(cif) => setDrawerCif(String(cif))}
                          />
                        )}

                        <AgentMarkdown
                          text={m.answer}
                          citations={m.citations || []}
                          onOpenCitation={onOpenCitation}
                          onSelectCustomer={(cif) => setDrawerCif(String(cif))}
                          selectedCif={drawerCif}
                        />

                        {m.action_card &&
                          (m.action_card.type !== 'LEAD_PROPOSAL' ||
                            (m.agent_id === selectedAgentId &&
                              enabledTools?.includes('lead_create_propose') &&
                              m.action_card.request_id &&
                              String(activeCif) === String(m.action_card.cif))) && (
                            <div onClick={(e) => e.stopPropagation()}>
                              <InlineLeadActionCard
                                card={m.action_card}
                                username={username}
                                onLeadCreated={onLeadCreated}
                                onGoToLeads={onGoToLeads}
                                showToast={showToast}
                              />
                            </div>
                          )}

                        {(m.citations?.length > 0 || m.followups?.length > 0) && (
                          <div className="pt-1 space-y-2" onClick={(e) => e.stopPropagation()}>
                            <div className="flex flex-wrap items-center gap-1.5">
                              {m.citations?.length > 0 && (
                                <button
                                  type="button"
                                  onClick={() =>
                                    setExpandedSources((prev) => ({ ...prev, [m.id]: !prev[m.id] }))
                                  }
                                  className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1 rounded-full border transition cursor-pointer"
                                  style={{ borderColor: T.cardBorder, backgroundColor: T.warmBg, color: T.primaryDark }}
                                >
                                  <BookOpen className="w-3 h-3" />
                                  <span>{m.citations.length} trích dẫn từ tài liệu gốc</span>
                                  {expandedSources[m.id] ? (
                                    <ChevronDown className="w-3 h-3" />
                                  ) : (
                                    <ChevronRight className="w-3 h-3" />
                                  )}
                                </button>
                              )}

                              {(m.followups || []).map((fq, fi) => (
                                <button
                                  key={fi}
                                  type="button"
                                  disabled={loading}
                                  onClick={() => sendMessage(fq)}
                                  className="inline-flex items-center gap-1 text-xs font-medium px-3 py-1 rounded-full border transition hover:bg-[#eef4fc] cursor-pointer disabled:opacity-50"
                                  style={{
                                    backgroundColor: T.cardBg,
                                    borderColor: T.cardBorder,
                                    color: T.textBody,
                                  }}
                                >
                                  <span>{fq}</span>
                                </button>
                              ))}
                            </div>

                            {expandedSources[m.id] && <SourceList citations={m.citations} onOpen={onOpenCitation} />}
                          </div>
                        )}

                        <div className="vab-gpt-action-bar" onClick={(e) => e.stopPropagation()}>
                          <div className="vab-gpt-action-icons">
                            <button
                              type="button"
                              className="vab-gpt-mini-btn"
                              onClick={() => handleCopy(m.id, answerWithSources(m.answer, m.citations))}
                              title="Sao chép"
                              aria-label="Sao chép"
                            >
                              {copiedId === m.id ? <Check size={14} /> : <Copy size={14} />}
                            </button>
                            <button
                              type="button"
                              onClick={() => handleFeedback(m, 1)}
                              className={`vab-gpt-mini-btn ${feedbackMap[m.id] === 1 ? 'is-up' : ''}`}
                              title="Hữu ích"
                              aria-label="Hữu ích"
                            >
                              <ThumbsUp className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => handleFeedback(m, -1)}
                              className={`vab-gpt-mini-btn ${feedbackMap[m.id] === -1 ? 'is-down' : ''}`}
                              title="Cần cải thiện"
                              aria-label="Cần cải thiện"
                            >
                              <ThumbsDown className="w-3.5 h-3.5" />
                            </button>
                          </div>
                          <div className="text-[11px] break-words" style={{ color: T.textMuted }}>
                            {m.data_freshness ? (
                              <span>
                                Nguồn: {m.data_freshness.source} · Cập nhật {m.data_freshness.updated_at}
                              </span>
                            ) : (
                              <span>Nguồn: Customer 360 Gold Layer</span>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  )
                })}

                {loading && (
                  <div className="vab-gpt-ai-row">
                    <div className="vab-gpt-ai-avatar">
                      <Sparkles className="w-3.5 h-3.5 animate-spin" />
                    </div>
                    <div className="vab-gpt-ai-body">
                      <div className="flex items-center gap-2 text-[13px] font-semibold" style={{ color: T.textHeading }}>
                        <span className="vab-gpt-pulse-dot" />
                        <span>Đang tra cứu hồ sơ & quy định nội bộ...</span>
                      </div>
                      <div className="text-xs space-y-1" style={{ color: T.textMuted }}>
                        <div>
                          Phạm vi dữ liệu: {currentUser?.branch_id || 'ALL'} · Đang tra cứu dữ liệu & Kho tri thức
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                <div ref={chatBottomRef} />
              </div>
            </div>

            <div className="vab-gpt-dock">
              {renderComposer(false)}
              <div className="vab-gpt-quota-foot">
                <div className="text-[11px]" style={{ color: T.textMuted }}>
                  {tokenFooter}
                </div>
              </div>
            </div>
          </>
        )}
      </div>

      {/* ================= RIGHT EXECUTION TRACE PANEL (OPTIONAL) ================= */}
      {showTrace && (
        <aside className="vab-gpt-trace" aria-label="Vết truy xuất">
          <div
            className="px-4 py-3 shrink-0"
            style={{ backgroundColor: T.warmBg, borderBottom: `1px solid ${T.divider}` }}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-xs font-extrabold uppercase tracking-wider" style={{ color: T.textMuted }}>
                  Vết truy xuất
                </span>
                {activeTrace && (
                  <span
                    className="text-[11px] font-bold px-2 py-0.5 rounded-full"
                    style={{
                      backgroundColor: activeTrace.branch_scope === 'ALL' ? T.successBg : T.primaryLight,
                      color: activeTrace.branch_scope === 'ALL' ? T.successDark : T.primaryDark,
                    }}
                  >
                    {activeTrace.branch_scope === 'ALL' ? 'Toàn hàng' : `RLS: ${activeTrace.branch_scope}`}
                  </span>
                )}
              </div>
              <button
                type="button"
                className="vab-gpt-icon-btn"
                style={{ width: 28, height: 28 }}
                onClick={() => setShowTrace(false)}
                title="Đóng Vết truy xuất"
                aria-label="Đóng Vết truy xuất"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
            <div className="text-xs font-bold mt-1" style={{ color: T.textHeading }}>
              {activeTrace
                ? `${activeTrace.username} · ${ROLE_LABELS[activeTrace.role_name] || activeTrace.role_name}`
                : `${currentUser?.username || username} · ${ROLE_LABELS[currentUser?.role_name] || 'Quản trị Hội sở'}`}
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-3.5 space-y-2.5">
            {!activeTrace ? (
              <div className="h-full flex flex-col items-center justify-center text-center px-6">
                <div
                  className="w-10 h-10 rounded-2xl flex items-center justify-center mb-2.5"
                  style={{ backgroundColor: T.warmBg, color: T.textMuted }}
                >
                  <Search className="w-5 h-5" />
                </div>
                <div className="text-xs font-semibold" style={{ color: T.textMuted }}>
                  Vết truy xuất SQL & RAG sẽ hiện tại đây.
                </div>
              </div>
            ) : (
              <>
                {activeTrace.events?.map((ev, ei) => (
                  <div
                    key={ei}
                    className="rounded-xl border p-3 space-y-2 bg-white"
                    style={{
                      borderColor: ev.blocked ? '#efc2b7' : T.cardBorder,
                      backgroundColor: ev.blocked ? T.errorBg : T.cardBg,
                    }}
                  >
                    {ev.type === 'llm_decision' && (
                      <>
                        <div className="flex items-center justify-between text-xs font-bold" style={{ color: T.textHeading }}>
                          <span>🧠 LLM — vòng {ev.round}</span>
                          <span className="font-mono text-xs" style={{ color: T.textMuted }}>
                            {ev.duration_ms} ms
                          </span>
                        </div>
                        <div className="text-xs" style={{ color: T.textMuted }}>
                          Quyết định gọi công cụ:
                        </div>
                        <div
                          className="text-xs font-mono px-2.5 py-1.5 rounded-lg border break-all"
                          style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textHeading }}
                        >
                          {ev.decision}
                        </div>
                      </>
                    )}

                    {ev.type === 'tool_sql' && (
                      <>
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-1.5 min-w-0">
                            <Database className="w-3.5 h-3.5 shrink-0" style={{ color: ev.blocked ? T.error : T.primaryDark }} />
                            <span className="text-xs font-extrabold font-mono truncate" style={{ color: T.textHeading }}>
                              {ev.tool}
                            </span>
                          </div>
                          <span
                            className="text-xs font-extrabold px-2 py-0.5 rounded-full shrink-0"
                            style={{
                              backgroundColor: ev.blocked ? T.errorBg : T.successBg,
                              color: ev.blocked ? T.errorDark : T.successDark,
                            }}
                          >
                            {ev.row_count} dòng {ev.blocked ? '· Chặn RLS' : ''}
                          </span>
                        </div>
                        <pre
                          className="text-xs leading-relaxed font-mono p-2.5 rounded-lg overflow-x-auto"
                          style={{ backgroundColor: '#0e2248', color: '#f3e9d2' }}
                        >
                          {ev.sql}
                        </pre>
                        <div className="text-xs font-mono text-right" style={{ color: T.textMuted }}>
                          Thực thi: {ev.duration_ms} ms
                        </div>
                      </>
                    )}

                    {ev.type === 'tool_rag' && (
                      <>
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-1.5">
                            <BookOpen className="w-3.5 h-3.5" style={{ color: T.textSecondary }} />
                            <span className="text-xs font-extrabold font-mono" style={{ color: T.textHeading }}>
                              {ev.tool}
                            </span>
                          </div>
                          <span
                            className="text-xs font-bold px-2 py-0.5 rounded-full"
                            style={{ backgroundColor: T.grayBg, color: T.textSecondary }}
                          >
                            {ev.row_count} điều khoản · {ev.duration_ms} ms
                          </span>
                        </div>
                        <div className="space-y-1.5 pt-1">
                          {ev.rag_stages?.map((st, si) => (
                            <div
                              key={si}
                              className="rounded-lg px-2.5 py-1.5 border text-xs"
                              style={{ backgroundColor: T.warmBg, borderColor: T.divider }}
                            >
                              <div className="flex items-center justify-between font-bold" style={{ color: T.textHeading }}>
                                <span>{st.name}</span>
                                <span className="font-mono text-xs" style={{ color: T.textMuted }}>
                                  {st.ms} ms
                                </span>
                              </div>
                              <div className="text-xs mt-0.5" style={{ color: T.textSecondary }}>
                                {st.detail}
                              </div>
                            </div>
                          ))}
                        </div>
                      </>
                    )}

                    {ev.type === 'tool_disabled' && (
                      <>
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-extrabold font-mono" style={{ color: T.errorDark }}>
                            🔒 {ev.tool}
                          </span>
                          <span
                            className="text-xs font-extrabold px-2 py-0.5 rounded-full"
                            style={{ backgroundColor: T.errorBg, color: T.errorDark }}
                          >
                            Đã tắt
                          </span>
                        </div>
                        <div className="text-xs" style={{ color: T.errorDark }}>
                          {ev.label} — {ev.detail}
                        </div>
                      </>
                    )}

                    {ev.type === 'tool_action' && (
                      <>
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-extrabold font-mono" style={{ color: ev.blocked ? T.errorDark : T.textHeading }}>
                            ⚡ {ev.tool}
                          </span>
                          <span className="font-mono text-xs" style={{ color: T.textMuted }}>
                            {ev.duration_ms} ms
                          </span>
                        </div>
                        <div className="text-xs" style={{ color: ev.blocked ? T.errorDark : T.textSecondary }}>
                          {ev.detail}
                        </div>
                      </>
                    )}

                    {ev.type === 'llm_final' && (
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-bold" style={{ color: T.textHeading }}>
                          ✨ LLM — vòng {ev.round}:{' '}
                          <span className="font-normal" style={{ color: T.textSecondary }}>
                            {ev.note}
                          </span>
                        </span>
                        <span className="font-mono text-xs shrink-0" style={{ color: T.textMuted }}>
                          {ev.duration_ms} ms
                        </span>
                      </div>
                    )}
                  </div>
                ))}

                {activeTraceMsg?.conversation_state?.active_customer?.cif && (
                  <div className="rounded-xl border p-2.5 space-y-1 text-xs" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                    <div className="font-extrabold uppercase tracking-wider" style={{ color: T.textMuted }}>
                      Bộ nhớ hội thoại (State)
                    </div>
                    <div className="flex items-center justify-between gap-2" style={{ color: T.textBody }}>
                      <span className="truncate">
                        KH hiện tại:{' '}
                        <button
                          type="button"
                          onClick={() => setDrawerCif(String(activeTraceMsg.conversation_state.active_customer.cif))}
                          className="font-mono font-bold underline cursor-pointer"
                          style={{ color: T.primary }}
                        >
                          CIF {activeTraceMsg.conversation_state.active_customer.cif}
                        </button>
                        {activeTraceMsg.conversation_state.active_customer.full_name
                          ? ` · ${activeTraceMsg.conversation_state.active_customer.full_name}`
                          : ''}
                      </span>
                    </div>
                    {activeTraceMsg.conversation_state.current_goal && (
                      <div style={{ color: T.textSecondary }}>
                        Mục tiêu:{' '}
                        <span className="font-mono font-semibold">{activeTraceMsg.conversation_state.current_goal}</span>
                      </div>
                    )}
                  </div>
                )}

                {activeTraceMsg?.citations?.length > 0 && (
                  <div className="rounded-xl border p-3 space-y-1.5" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                    <div className="text-xs font-extrabold uppercase tracking-wider" style={{ color: T.textMuted }}>
                      Trích dẫn kèm theo (bấm để đối chiếu)
                    </div>
                    <SourceList citations={activeTraceMsg.citations} onOpen={onOpenCitation} />
                  </div>
                )}
              </>
            )}
          </div>

          {activeTrace?.stats && (
            <div
              className="px-4 py-2.5 text-xs font-mono space-y-1 shrink-0"
              style={{ backgroundColor: T.warmBg, borderTop: `1px solid ${T.divider}`, color: T.textSecondary }}
            >
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <span>
                  ⏱ {(activeTrace.stats.total_ms / 1000).toFixed(2)}s · {activeTrace.stats.llm_rounds} vòng LLM ·{' '}
                  {activeTrace.stats.sql_count} câu SQL
                </span>
              </div>
              <div className="flex items-center justify-between gap-2 text-xs" style={{ color: T.textMuted }}>
                <span className="truncate">{activeTrace.stats.model}</span>
                <span className="shrink-0">
                  Token: {activeTrace.stats.tokens_in} in / {activeTrace.stats.tokens_out} out
                </span>
              </div>
            </div>
          )}
        </aside>
      )}

      {/* Tools Picker Modal (v4 AssistantPicker) */}
      <Modal
        open={toolsModal}
        onClose={() => setToolsModal(false)}
        title={`Công cụ · ${toolsOn}/${toolsTotal}`}
        maxWidthClass="max-w-lg"
      >
        <div className="assist-library">
          <input
            type="search"
            autoFocus
            aria-label="Tìm công cụ"
            value={toolSearch}
            placeholder="Tìm công cụ…"
            onChange={(e) => setToolSearch(e.target.value)}
          />
          <div className="assist-actions">
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={toolOnlyActive}
                onChange={(e) => setToolOnlyActive(e.target.checked)}
              />
              Đang bật
            </label>
            <button type="button" onClick={() => setEnabledTools([...(currentAgent?.tools || [])])}>
              Bật tất cả
            </button>
            <button type="button" onClick={() => setEnabledTools([])}>
              Tắt tất cả
            </button>
          </div>
          <div className="assist-list">
            {filteredToolsForModal.length ? (
              filteredToolsForModal.map((tid) => {
                const isOn = (enabledTools ?? currentAgent?.tools ?? []).includes(tid)
                const label = currentAgent?.tool_badges?.find((tb) => tb.id === tid)?.label || tid
                return (
                  <button
                    key={tid}
                    type="button"
                    role="switch"
                    aria-checked={isOn}
                    onClick={() => toggleTool(tid)}
                  >
                    <span>
                      {label}
                    </span>
                    <i aria-hidden="true" />
                  </button>
                )
              })
            ) : (
              <p role="status" className="text-center py-6 text-xs" style={{ color: T.textMuted }}>
                Không có kết quả
              </p>
            )}
          </div>
        </div>
      </Modal>

      {/* Prompt Library Modal (v4 AssistantPicker) */}
      <Modal open={library} onClose={() => browse(false)} title="Thư viện gợi ý" maxWidthClass="max-w-lg">
        <div className="assist-library">
          <input
            type="search"
            autoFocus
            aria-label="Tìm gợi ý"
            value={search}
            placeholder="Tìm gợi ý…"
            onChange={(e) => query(e.target.value)}
          />
          <select
            aria-label="Nhóm gợi ý"
            value={topic || ''}
            onChange={(e) => chooseTopic(e.target.value)}
          >
            <option value="">Tất cả nhóm</option>
            {promptGroups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.title}
              </option>
            ))}
          </select>
          <div className="assist-list">
            {(() => {
              const filtered = prompts.filter(
                (p) =>
                  (!topic || p.category === topic) &&
                  normStr(`${p.text} ${p.group} ${p.tag || ''} ${p.hint || ''}`).includes(normStr(search.trim()))
              )
              if (!filtered.length) {
                return (
                  <p role="status" className="text-center py-6 text-xs" style={{ color: T.textMuted }}>
                    Không có kết quả
                  </p>
                )
              }
              return filtered.map((p) => (
                <button
                  key={p.key || p.text}
                  type="button"
                  onClick={() => {
                    browse(false)
                    sendMessage(p.text)
                  }}
                >
                  <span>
                    {p.text}
                    <small>{[p.group, p.hint].filter(Boolean).join(' · ')}</small>
                  </span>
                  <ChevronRight size={15} />
                </button>
              ))
            })()}
          </div>
        </div>
      </Modal>

      {/* Right-Side Quick Customer 360 Profile Drawer */}
      <CustomerQuickDrawer
        cif={drawerCif}
        username={username}
        onClose={() => setDrawerCif(null)}
        onOpenFull360={onOpenCustomer360}
        onAskAboutCustomer={(p) => {
          setActiveCif(String(p.cif))
          sendMessage(
            `Phân tích chi tiết hồ sơ 360, cơ cấu sản phẩm, lịch sử tương tác và khuyến nghị chăm sóc cho khách hàng ${p.full_name} (CIF ${p.cif})`,
            String(p.cif)
          )
        }}
      />
    </div>
  )
}
