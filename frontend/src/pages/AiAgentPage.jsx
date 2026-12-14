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
  Sparkles,
  Table2,
  ThumbsDown,
  ThumbsUp,
  UserCheck,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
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
  const cleanedText = sanitizeBusinessText(text)
  const regex = /(\[Điều\s+\d+\s*·\s*Tr\.\d+\]|\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*|\bCIF\s+2\d{5}\b|\b2\d{5}\b)/g
  const parts = cleanedText.split(regex)

  return parts.map((part, i) => {
    const citeMatch = part.match(/^\[(Điều\s+\d+)\s*·\s*Tr\.(\d+)\]$/)
    if (citeMatch) {
      const code = citeMatch[1]
      const page = Number(citeMatch[2])
      const foundIdx = citations.findIndex((c) => c.code === code || Number(c.page) === page)
      const found = foundIdx >= 0 ? citations[foundIdx] : null
      const numLabel = foundIdx >= 0 ? foundIdx + 1 : code.replace(/\D+/g, '') || '1'
      return (
        <button
          key={i}
          type="button"
          title={`${found?.title || code} · Tr.${page} (Bấm xem PDF)`}
          onClick={(e) => {
            e.stopPropagation()
            onOpenCitation?.(
              found || {
                code,
                page,
                title: `${code} — Quy định VietABank`,
              }
            )
          }}
          className="inline-flex items-center justify-center min-w-[16px] h-[16px] px-1 mx-0.5 rounded-full text-[9.5px] font-bold align-super border transition hover:scale-110 cursor-pointer"
          style={{
            backgroundColor: '#eef4fc',
            borderColor: '#b8cce8',
            color: T.primary,
          }}
        >
          {numLabel}
        </button>
      )
    }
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
            className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md text-[11px] font-mono font-bold border transition hover:shadow-xs cursor-pointer"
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
          className="px-1.5 py-0.5 rounded text-[11.5px] font-semibold"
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
          className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md text-[11px] font-mono font-bold border transition hover:shadow-xs cursor-pointer"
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
                  className="text-[13px] font-extrabold hover:underline cursor-pointer"
                  style={{ color: T.textHeading }}
                >
                  {card.full_name}
                </button>
                <button
                  type="button"
                  onClick={() => onSelectCustomer?.(card.cif)}
                  className="px-1.5 py-0.5 rounded-md text-[10.5px] font-mono font-bold border cursor-pointer hover:opacity-85"
                  style={{ backgroundColor: T.primaryLight, borderColor: '#b8cce8', color: T.primaryDark }}
                >
                  {card.cif}
                </button>
                <span className="text-[11px]" style={{ color: T.textMuted }}>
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
                    className="text-[11px] font-bold px-2 py-0.5 rounded-md"
                    style={{ backgroundColor: T.warmBg, color: T.textHeading }}
                  >
                    {assetsStr}
                  </span>
                )}
                {card.sales_suppressed ? (
                  <span
                    className="inline-flex items-center gap-1 text-[10.5px] font-bold px-2 py-0.5 rounded-full"
                    style={{ backgroundColor: T.errorBg, color: T.errorDark }}
                  >
                    <AlertTriangle className="w-3 h-3" /> Đang chặn bán
                  </span>
                ) : (
                  <span
                    className="inline-flex items-center gap-1 text-[10.5px] font-bold px-2 py-0.5 rounded-full"
                    style={{ backgroundColor: T.successBg, color: T.successDark }}
                  >
                    <CheckCircle2 className="w-3 h-3" /> Sẵn sàng tư vấn
                  </span>
                )}
                {!card.sales_suppressed && card.next_best_offer && (
                  <span
                    className="text-[10.5px] font-semibold px-2 py-0.5 rounded-md border"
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
                  className="text-[10.5px] font-mono font-bold px-2 py-0.5 rounded-md bg-white border shrink-0"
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
                      className="rounded-lg px-2.5 py-1.5 border flex items-center gap-1.5 text-[11px] font-semibold"
                      style={{
                        backgroundColor: isActive ? '#ffffff' : 'rgba(255,255,255,0.55)',
                        borderColor: isActive ? T.warning : '#ecd8c4',
                        color: isActive ? T.textHeading : T.textMuted,
                      }}
                    >
                      <span
                        className="w-4 h-4 rounded-full text-[10px] font-extrabold flex items-center justify-center shrink-0"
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
              className="px-3 py-1.5 text-[10.5px] font-semibold flex items-center justify-between gap-2 flex-wrap"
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
            <table className="w-full text-[11.5px] border-collapse">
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
        <div className="text-[11.5px] leading-relaxed" style={{ color: T.errorDark }}>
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
          className="inline-flex items-center gap-1 text-[11.5px] font-extrabold underline cursor-pointer"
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
          className="text-[10px] font-bold px-2 py-0.5 rounded-full"
          style={{ backgroundColor: T.primaryLight, color: T.primary }}
        >
          Chờ RM duyệt
        </span>
      </div>

      <div className="text-xs flex items-center gap-2 flex-wrap" style={{ color: T.textBody }}>
        <span>Khách hàng:</span>
        <strong style={{ color: T.textHeading }}>{card.full_name}</strong>
        <span className="font-mono text-[11px] px-1.5 py-0.5 rounded" style={{ backgroundColor: T.warmBg }}>
          CIF {card.cif}
        </span>
        <span className="text-[11px]" style={{ color: T.textMuted }}>
          · {card.segment} · {card.branch_id}
        </span>
      </div>

      {card.contact_warning && (
        <div
          className="rounded-lg px-2.5 py-2 border text-[11px] leading-snug flex items-start gap-2"
          style={{ backgroundColor: T.warningBg, borderColor: '#f5d08a', color: T.textHeading }}
        >
          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" style={{ color: T.warning }} />
          <span>{card.contact_warning}</span>
        </div>
      )}

      <div className="space-y-2">
        <div>
          <label className="block text-[11px] font-bold mb-1" style={{ color: T.textSecondary }}>
            * Sản phẩm quan tâm
          </label>
          <VabSelect
            value={productCode}
            onChange={setProductCode}
            className="w-full"
            menuMinWidth={260}
            options={products.map((p) => ({ value: p.code, label: p.name }))}
          />
          <div className="text-[10.5px] mt-1" style={{ color: T.textMuted }}>
            AI gợi ý từ ngữ cảnh: <strong>{card.suggested_product_name}</strong>
          </div>
        </div>

        <div>
          <label className="block text-[11px] font-bold mb-1" style={{ color: T.textSecondary }}>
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
  const [catalog, setCatalog] = useState(null)
  const [selectedAgentId, setSelectedAgentId] = useState('general_rm')
  const [enabledTools, setEnabledTools] = useState(null) // null = use persona defaults
  const [showTools, setShowTools] = useState(false)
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
    if (iconName === 'book') return <BookOpen className="w-3.5 h-3.5" style={{ color: T.purple }} />
    return <Shield className="w-3.5 h-3.5" style={{ color: T.error }} />
  }

  return (
    <div className="h-[calc(100vh-76px)] lg:h-[calc(100vh-92px)] flex flex-col gap-2.5 sm:gap-3 fade-up">
      {/* ================= TOP AGENT PERSONA & GOVERNANCE STRIP ================= */}
      <div
        className="bg-white rounded-2xl border px-3 sm:px-4 py-2.5 sm:py-3 shrink-0 space-y-2"
        style={{ borderColor: T.cardBorder }}
      >
        <div className="flex items-center justify-between gap-2 flex-wrap">
          {/* 3 Agent Personas (horizontally scrollable on mobile) */}
          <div className="flex items-center gap-1.5 sm:gap-2 overflow-x-auto max-w-full pb-0.5">
            {agents.map((ag) => {
              const active = ag.id === selectedAgentId
              return (
                <button
                  key={ag.id}
                  type="button"
                  onClick={() => setSelectedAgentId(ag.id)}
                  className="inline-flex items-center gap-1.5 sm:gap-2 px-2.5 sm:px-3 py-1.5 rounded-xl text-[11.5px] sm:text-xs font-bold border transition cursor-pointer shrink-0"
                  style={{
                    backgroundColor: active ? T.sidebarBg : T.warmBg,
                    color: active ? '#ffffff' : T.textSecondary,
                    borderColor: active ? T.sidebarBg : T.cardBorder,
                  }}
                >
                  <Bot className="w-3.5 h-3.5" style={{ color: active ? '#ffffff' : T.primary }} />
                  <span>{ag.short_name}</span>
                  <span
                    className="text-[10px] px-1.5 py-0.5 rounded-md font-bold"
                    style={{
                      backgroundColor: active ? T.accent : T.cardBg,
                      color: active ? '#ffffff' : T.textMuted,
                    }}
                  >
                    {ag.badge}
                  </span>
                </button>
              )
            })}
          </div>

          {/* Right Controls: Active CIF + Tool Toggle + New Chat */}
          <div className="flex items-center gap-1.5 sm:gap-2 flex-wrap">
            {activeCif && (
              <span
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-bold border whitespace-nowrap"
                style={{ backgroundColor: T.primaryLight, borderColor: '#b8cce8', color: T.primary }}
              >
                CIF {activeCif}
                <button
                  type="button"
                  onClick={() => setActiveCif(null)}
                  className="hover:opacity-70 cursor-pointer"
                  title="Bỏ gắn ngữ cảnh CIF"
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            )}
            <button
              type="button"
              onClick={() => setShowTools((s) => !s)}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-bold border hover:bg-[#f5f8fd] cursor-pointer whitespace-nowrap transition"
              style={{
                borderColor:
                  enabledTools && currentAgent && enabledTools.length < currentAgent.tools.length
                    ? T.accent
                    : T.cardBorder,
                backgroundColor:
                  enabledTools && currentAgent && enabledTools.length < currentAgent.tools.length
                    ? T.errorBg
                    : '#ffffff',
                color:
                  enabledTools && currentAgent && enabledTools.length < currentAgent.tools.length
                    ? T.errorDark
                    : T.textSecondary,
              }}
            >
              Công cụ ({enabledTools ? enabledTools.length : currentAgent?.tools?.length || 0}/
              {currentAgent?.tools?.length || 0})
              {showTools ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
            </button>
            <button
              type="button"
              onClick={() => setShowTrace((v) => !v)}
              className="hidden lg:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11.5px] font-bold border transition cursor-pointer whitespace-nowrap"
              style={{
                borderColor: showTrace ? T.primary : T.cardBorder,
                backgroundColor: showTrace ? T.primaryLight : '#ffffff',
                color: showTrace ? T.primaryDark : T.textSecondary,
              }}
              title="Bật / tắt ngăn Vết truy xuất SQL & Công cụ"
            >
              <Database className="w-3.5 h-3.5" />
              {showTrace ? 'Ẩn Trace' : 'Xem Trace'}
            </button>
            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold text-white cursor-pointer hover:opacity-95 whitespace-nowrap"
              style={{ backgroundColor: T.primary }}
            >
              <Plus className="w-3.5 h-3.5" /> Hội thoại mới
            </button>
          </div>
        </div>

        {/* Security Scope Banner */}
        <div
          className="flex items-center justify-between gap-2 flex-wrap px-3 py-1.5 rounded-xl text-[11px]"
          style={{ backgroundColor: T.warmBg, color: T.textSecondary }}
        >
          <div className="flex items-center gap-2 min-w-0">
            <Lock className="w-3.5 h-3.5 shrink-0" style={{ color: T.primaryDark }} />
            <span className="truncate">
              <strong>Phạm vi quyền:</strong>{' '}
              <span className="font-mono font-bold" style={{ color: T.textHeading }}>
                {catalog?.scope_summary || `${currentUser?.branch_id || 'Toàn hàng'}`}
              </span>
            </span>
          </div>
          <span className="text-[10.5px] font-semibold shrink-0" style={{ color: T.textMuted }}>
            {catalog?.ai_status?.ai_mode === 'GEMINI_LIVE'
              ? `Gemini Live · ${catalog.ai_status.ai_model}`
              : catalog?.ai_status?.ai_mode === 'OCI_GENAI_LIVE'
                ? `OCI GenAI Live · ${catalog.ai_status.ai_model}`
                : 'Oracle AIDP Grounded RAG'}
          </span>
        </div>

        {/* Interactive Tool ON/OFF Toggle Panel */}
        {showTools && currentAgent && (
          <div className="pt-2 space-y-2" style={{ borderTop: `1px solid ${T.divider}` }}>
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <span className="text-[10.5px] font-bold uppercase tracking-wider" style={{ color: T.textMuted }}>
                Bật / tắt công cụ chatbot ({enabledTools?.length ?? currentAgent.tools.length}/{currentAgent.tools.length})
              </span>
              <div className="flex items-center gap-1.5 text-[11px]">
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
                    className="inline-flex items-center gap-2 text-[11.5px] font-semibold px-2.5 py-1.5 rounded-xl border transition cursor-pointer"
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

      {/* Mobile / Tablet Pane Toggle (< lg) */}
      <div
        className="lg:hidden grid grid-cols-2 gap-1.5 bg-white p-1 rounded-xl border shrink-0"
        style={{ borderColor: T.cardBorder }}
      >
        <button
          type="button"
          onClick={() => setMobilePane('chat')}
          className="py-1.5 rounded-lg text-xs font-bold transition cursor-pointer"
          style={{
            backgroundColor: mobilePane === 'chat' ? T.primary : 'transparent',
            color: mobilePane === 'chat' ? '#ffffff' : T.textSecondary,
          }}
        >
          Hội thoại {messages.length > 0 ? `(${messages.length})` : ''}
        </button>
        <button
          type="button"
          onClick={() => setMobilePane('trace')}
          className="py-1.5 rounded-lg text-xs font-bold transition cursor-pointer"
          style={{
            backgroundColor: mobilePane === 'trace' ? T.primary : 'transparent',
            color: mobilePane === 'trace' ? '#ffffff' : T.textSecondary,
          }}
        >
          Vết truy xuất {activeTrace?.events?.length ? `(${activeTrace.events.length})` : ''}
        </button>
      </div>

      {/* ================= MAIN SPLIT: CHAT (LEFT) + EXECUTION TRACE (RIGHT) ================= */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-3.5 min-h-0">
        {/* LEFT/CENTER: CONVERSATION WORKSPACE */}
        <div
          className={`${mobilePane === 'chat' ? 'flex' : 'hidden'} lg:flex ${
            showTrace ? 'lg:col-span-8' : 'lg:col-span-12'
          } bg-white rounded-2xl border flex-col overflow-hidden min-h-0`}
          style={{ borderColor: T.cardBorder }}
        >
          {/* Messages Scroll Area */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.length === 0 ? (
              <div className="max-w-3xl mx-auto py-2 space-y-4">
                <div className="text-center space-y-1">
                  <div
                    className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-bold"
                    style={{ backgroundColor: T.primaryLight, color: T.primary }}
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    Gợi ý câu hỏi nhanh
                  </div>
                </div>

                <div className="space-y-3.5">
                  {promptGroups.map((grp) => (
                    <div key={grp.id} className="space-y-1.5">
                      <div className="flex items-center gap-1.5 text-xs font-extrabold" style={{ color: T.textHeading }}>
                        {groupIcon(grp.icon)}
                        <span>{grp.title}</span>
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                        {grp.prompts.map((p, pi) => (
                          <button
                            key={pi}
                            type="button"
                            onClick={() => sendMessage(p.text)}
                            className="text-left p-3 rounded-xl border bg-white hover:bg-[#f0f5fc] hover:border-[#1e4485] transition flex items-start justify-between gap-2.5 cursor-pointer group"
                            style={{ borderColor: T.cardBorder }}
                          >
                            <div className="min-w-0">
                              <div className="text-[12px] font-semibold leading-snug group-hover:text-[#0e2248]" style={{ color: T.textBody }}>
                                {p.text}
                              </div>
                              {p.hint && (
                                <div className="text-[10.5px] mt-1" style={{ color: T.textMuted }}>
                                  {p.hint}
                                </div>
                              )}
                            </div>
                            <span
                              className="text-[9.5px] font-extrabold px-1.5 py-0.5 rounded uppercase shrink-0"
                              style={{
                                backgroundColor: grp.id === 'security' ? T.errorBg : T.warmBg,
                                color: grp.id === 'security' ? T.errorDark : T.primaryDark,
                              }}
                            >
                              {p.tag}
                            </span>
                          </button>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m, idx) => (
                <div key={m.id} className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}>
                  {m.role === 'user' ? (
                    <div
                      className="max-w-[82%] rounded-2xl rounded-br-sm px-4 py-2.5 text-[12.5px] font-medium text-white shadow-xs"
                      style={{ backgroundColor: T.sidebarBg }}
                    >
                      {m.content}
                    </div>
                  ) : m.role === 'error' ? (
                    <div
                      className="w-full rounded-xl px-4 py-3 text-xs border"
                      style={{ backgroundColor: T.errorBg, borderColor: '#efc2b7', color: T.errorDark }}
                    >
                      {m.content}
                    </div>
                  ) : (
                    <div
                      onClick={() => m.trace && setSelectedTraceIdx(idx)}
                      className="w-full min-w-0 max-w-full overflow-hidden rounded-2xl border p-4 space-y-2.5 transition cursor-pointer"
                      style={{
                        backgroundColor: selectedTraceIdx === idx ? T.cardBg : T.warmBg,
                        borderColor: selectedTraceIdx === idx ? T.primary : T.cardBorder,
                      }}
                    >
                      {/* Collapsible Execution Steps Chip */}
                      {m.steps?.length > 0 && (
                        <div>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation()
                              setExpandedSteps((prev) => ({ ...prev, [m.id]: !prev[m.id] }))
                            }}
                            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-bold border bg-white hover:bg-[#f5f8fd] cursor-pointer"
                            style={{ borderColor: T.cardBorder, color: T.successDark }}
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" style={{ color: T.success }} />
                            <span>
                              Đã dùng {m.trace?.stats?.tool_count || m.steps.length} công cụ ·{' '}
                              {((m.trace?.stats?.total_ms || 400) / 1000).toFixed(1)}s
                            </span>
                            {expandedSteps[m.id] ? (
                              <ChevronDown className="w-3 h-3" />
                            ) : (
                              <ChevronRight className="w-3 h-3" />
                            )}
                          </button>

                          {expandedSteps[m.id] && (
                            <div
                              className="mt-2 rounded-xl border bg-white p-2.5 space-y-1.5"
                              style={{ borderColor: T.divider }}
                            >
                              {m.steps.map((st, si) => (
                                <div key={si} className="flex items-center justify-between text-[11.5px]">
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
                                  <span className="font-mono text-[10.5px]" style={{ color: T.textMuted }}>
                                    {(st.duration_ms / 1000).toFixed(2)}s
                                  </span>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}

                      {/* Structured Rich UI Cards (Customer Summary + Incident Stepper) */}
                      {m.ui_cards?.length > 0 && (
                        <RichUiCards
                          cards={m.ui_cards}
                          onSelectCustomer={(cif) => setDrawerCif(String(cif))}
                        />
                      )}

                      {/* Answer Markdown + Perplexity Citations + Clickable Customers */}
                      <AgentMarkdown
                        text={m.answer}
                        citations={m.citations || []}
                        onOpenCitation={onOpenCitation}
                        onSelectCustomer={(cif) => setDrawerCif(String(cif))}
                        selectedCif={drawerCif}
                      />

                      {/* Inline Human-in-the-Loop Lead Card or Điều 11 Block Card */}
                      {m.action_card && (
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

                      {/* Collapsible Sources (Perplexity-style) + 1-click Follow-up Chips */}
                      {(m.citations?.length > 0 || m.followups?.length > 0) && (
                        <div
                          className="pt-2 space-y-2"
                          style={{ borderTop: `1px solid ${T.divider}` }}
                          onClick={(e) => e.stopPropagation()}
                        >
                          <div className="flex flex-wrap items-center gap-1.5">
                            {m.citations?.length > 0 && (
                              <button
                                type="button"
                                onClick={() =>
                                  setExpandedSources((prev) => ({ ...prev, [m.id]: !prev[m.id] }))
                                }
                                className="inline-flex items-center gap-1 text-[11px] font-bold px-2.5 py-1 rounded-lg border bg-white hover:bg-[#f0f5fc] transition cursor-pointer"
                                style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                              >
                                <BookOpen className="w-3 h-3" />
                                <span>{m.citations.length} nguồn quy định</span>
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
                                className="inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-1 rounded-lg border transition hover:bg-[#e8effa] cursor-pointer disabled:opacity-50"
                                style={{
                                  backgroundColor: T.cardBg,
                                  borderColor: '#c7daf7',
                                  color: T.primary,
                                }}
                              >
                                <Sparkles className="w-3 h-3 shrink-0" />
                                <span>{fq}</span>
                              </button>
                            ))}
                          </div>

                          {expandedSources[m.id] && m.citations?.length > 0 && (
                            <div className="flex flex-wrap gap-1.5 pt-0.5">
                              {m.citations.map((c, ci) => (
                                <button
                                  key={ci}
                                  type="button"
                                  onClick={() => onOpenCitation?.(c)}
                                  className="inline-flex items-center gap-1.5 max-w-full min-w-0 text-[11px] font-semibold px-2.5 py-1 rounded-lg border bg-white hover:bg-[#e8effa] transition cursor-pointer"
                                  style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                                >
                                  <span
                                    className="w-4 h-4 rounded-full text-[9.5px] font-bold flex items-center justify-center shrink-0"
                                    style={{ backgroundColor: T.primaryLight, color: T.primary }}
                                  >
                                    {ci + 1}
                                  </span>
                                  <span className="truncate min-w-0">{c.title}</span>
                                  <span className="opacity-70 shrink-0 whitespace-nowrap">· Tr.{c.page}</span>
                                </button>
                              ))}
                            </div>
                          )}
                        </div>
                      )}

                      {/* Data Freshness & Feedback Row (Mục 9.3) */}
                      <div
                        className="pt-1.5 flex items-center justify-between gap-2 flex-wrap text-[11px]"
                        style={{ color: T.textMuted }}
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="text-[10.5px] truncate" style={{ color: T.textLight }}>
                          {m.data_freshness ? (
                            <span>
                              Nguồn: {m.data_freshness.source} · Cập nhật {m.data_freshness.updated_at}
                            </span>
                          ) : (
                            <span>Nguồn: Customer 360 Gold Layer</span>
                          )}
                        </div>
                        <div className="inline-flex items-center gap-1.5 shrink-0">
                          <span>Hữu ích?</span>
                          <button
                            type="button"
                            onClick={() => handleFeedback(m, 1)}
                            className="p-1 rounded-md border transition cursor-pointer"
                            style={{
                              backgroundColor: feedbackMap[m.id] === 1 ? T.successBg : T.cardBg,
                              borderColor: feedbackMap[m.id] === 1 ? T.success : T.cardBorder,
                              color: feedbackMap[m.id] === 1 ? T.successDark : T.textMuted,
                            }}
                            title="Hữu ích"
                          >
                            <ThumbsUp className="w-3 h-3" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleFeedback(m, -1)}
                            className="p-1 rounded-md border transition cursor-pointer"
                            style={{
                              backgroundColor: feedbackMap[m.id] === -1 ? T.errorBg : T.cardBg,
                              borderColor: feedbackMap[m.id] === -1 ? T.error : T.cardBorder,
                              color: feedbackMap[m.id] === -1 ? T.errorDark : T.textMuted,
                            }}
                            title="Cần cải thiện"
                          >
                            <ThumbsDown className="w-3 h-3" />
                          </button>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              ))
            )}

            {/* Live Processing Indicator */}
            {loading && (
              <div
                className="rounded-2xl border p-3.5 space-y-2 max-w-md"
                style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
              >
                <div className="flex items-center gap-2 text-xs font-extrabold" style={{ color: T.primaryDark }}>
                  <Sparkles className="w-3.5 h-3.5 animate-spin" />
                  Đang thực thi công cụ & kiểm soát RLS...
                </div>
                <div className="space-y-1 text-[11.5px]" style={{ color: T.textSecondary }}>
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-3 h-3" style={{ color: T.success }} />
                    Kiểm tra phạm vi dữ liệu ({currentUser?.branch_id || 'ALL'})
                  </div>
                  <div className="flex items-center gap-2 animate-pulse">
                    <Database className="w-3 h-3" style={{ color: T.primary }} />
                    Truy vấn Oracle AIDP / Kho quy định PDF...
                  </div>
                </div>
              </div>
            )}

            <div ref={chatBottomRef} />
          </div>

          {/* Input Form */}
          <form
            onSubmit={(e) => {
              e.preventDefault()
              sendMessage()
            }}
            className="p-3 flex items-center gap-2 shrink-0"
            style={{ borderTop: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={loading}
              placeholder={
                activeCif
                  ? `Hỏi tiếp về CIF ${activeCif}, tra quy định PDF hoặc gõ "Tạo lead cho khách hàng trên"...`
                  : 'Hỏi về khách hàng (CIF/tên), thống kê danh mục, quy định PDF hoặc yêu cầu tạo Lead...'
              }
              className="flex-1 text-xs bg-white border rounded-xl px-3.5 py-2.5 focus:outline-none focus:border-[#1e4485]"
              style={{ borderColor: T.cardBorder, color: T.textHeading }}
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="px-4 py-2.5 rounded-xl text-white text-xs font-bold inline-flex items-center gap-1.5 transition hover:opacity-95 disabled:opacity-40 cursor-pointer"
              style={{ backgroundColor: T.primary }}
            >
              <Send className="w-3.5 h-3.5" /> Gửi
            </button>
          </form>
        </div>

        {/* RIGHT: EXECUTION TRACE INSPECTOR ("VẾT TRUY XUẤT" — hidden by default on desktop for spacious chat) */}
        <div
          className={`${mobilePane === 'trace' ? 'flex' : 'hidden'} ${
            showTrace ? 'lg:flex lg:col-span-4' : 'lg:hidden'
          } bg-white rounded-2xl border flex-col overflow-hidden min-h-0`}
          style={{ borderColor: T.cardBorder }}
        >
          {/* Trace Header */}
          <div
            className="px-4 py-3 shrink-0"
            style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
          >
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-extrabold uppercase tracking-wider" style={{ color: T.textMuted }}>
                Vết truy xuất
              </span>
              {activeTrace && (
                <span
                  className="text-[10px] font-bold px-2 py-0.5 rounded-full"
                  style={{
                    backgroundColor: activeTrace.branch_scope === 'ALL' ? T.successBg : T.primaryLight,
                    color: activeTrace.branch_scope === 'ALL' ? T.successDark : T.primaryDark,
                  }}
                >
                  {activeTrace.branch_scope === 'ALL' ? 'Toàn hàng' : `RLS: ${activeTrace.branch_scope}`}
                </span>
              )}
            </div>
            <div className="text-xs font-bold mt-1" style={{ color: T.textHeading }}>
              {activeTrace
                ? `${activeTrace.username} · ${ROLE_LABELS[activeTrace.role_name] || activeTrace.role_name}`
                : `${currentUser?.username || username} · ${ROLE_LABELS[currentUser?.role_name] || 'Quản trị Hội sở'}`}
            </div>
          </div>

          {/* Trace Body */}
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
                        <div className="flex items-center justify-between text-[11.5px] font-bold" style={{ color: T.textHeading }}>
                          <span>🧠 LLM — vòng {ev.round}</span>
                          <span className="font-mono text-[10.5px]" style={{ color: T.textMuted }}>
                            {ev.duration_ms} ms
                          </span>
                        </div>
                        <div className="text-[10.5px]" style={{ color: T.textMuted }}>
                          Quyết định gọi công cụ:
                        </div>
                        <div
                          className="text-[10.5px] font-mono px-2.5 py-1.5 rounded-lg border break-all"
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
                            <span className="text-[11.5px] font-extrabold font-mono truncate" style={{ color: T.textHeading }}>
                              {ev.tool}
                            </span>
                          </div>
                          <span
                            className="text-[10px] font-extrabold px-2 py-0.5 rounded-full shrink-0"
                            style={{
                              backgroundColor: ev.blocked ? T.errorBg : T.successBg,
                              color: ev.blocked ? T.errorDark : T.successDark,
                            }}
                          >
                            {ev.row_count} dòng {ev.blocked ? '· Chặn RLS' : ''}
                          </span>
                        </div>
                        <pre
                          className="text-[10.5px] leading-relaxed font-mono p-2.5 rounded-lg overflow-x-auto"
                          style={{ backgroundColor: '#0e2248', color: '#f3e9d2' }}
                        >
                          {ev.sql}
                        </pre>
                        <div className="text-[10px] font-mono text-right" style={{ color: T.textMuted }}>
                          Thực thi: {ev.duration_ms} ms
                        </div>
                      </>
                    )}

                    {ev.type === 'tool_rag' && (
                      <>
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-1.5">
                            <BookOpen className="w-3.5 h-3.5" style={{ color: T.purple }} />
                            <span className="text-[11.5px] font-extrabold font-mono" style={{ color: T.textHeading }}>
                              {ev.tool}
                            </span>
                          </div>
                          <span
                            className="text-[10px] font-bold px-2 py-0.5 rounded-full"
                            style={{ backgroundColor: T.purpleBg, color: T.purple }}
                          >
                            {ev.row_count} điều khoản · {ev.duration_ms} ms
                          </span>
                        </div>
                        <div className="space-y-1.5 pt-1">
                          {ev.rag_stages?.map((st, si) => (
                            <div
                              key={si}
                              className="rounded-lg px-2.5 py-1.5 border text-[11px]"
                              style={{ backgroundColor: T.warmBg, borderColor: T.divider }}
                            >
                              <div className="flex items-center justify-between font-bold" style={{ color: T.textHeading }}>
                                <span>{st.name}</span>
                                <span className="font-mono text-[10px]" style={{ color: T.textMuted }}>
                                  {st.ms} ms
                                </span>
                              </div>
                              <div className="text-[10.5px] mt-0.5" style={{ color: T.textSecondary }}>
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
                          <span className="text-[11.5px] font-extrabold font-mono" style={{ color: T.errorDark }}>
                            🔒 {ev.tool}
                          </span>
                          <span
                            className="text-[10px] font-extrabold px-2 py-0.5 rounded-full"
                            style={{ backgroundColor: T.errorBg, color: T.errorDark }}
                          >
                            Đã tắt
                          </span>
                        </div>
                        <div className="text-[11px]" style={{ color: T.errorDark }}>
                          {ev.label} — {ev.detail}
                        </div>
                      </>
                    )}

                    {ev.type === 'tool_action' && (
                      <>
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[11.5px] font-extrabold font-mono" style={{ color: ev.blocked ? T.errorDark : T.textHeading }}>
                            ⚡ {ev.tool}
                          </span>
                          <span className="font-mono text-[10.5px]" style={{ color: T.textMuted }}>
                            {ev.duration_ms} ms
                          </span>
                        </div>
                        <div className="text-[11px]" style={{ color: ev.blocked ? T.errorDark : T.textSecondary }}>
                          {ev.detail}
                        </div>
                      </>
                    )}

                    {ev.type === 'llm_final' && (
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="font-bold" style={{ color: T.textHeading }}>
                          ✨ LLM — vòng {ev.round}: <span className="font-normal" style={{ color: T.textSecondary }}>{ev.note}</span>
                        </span>
                        <span className="font-mono text-[10.5px] shrink-0" style={{ color: T.textMuted }}>
                          {ev.duration_ms} ms
                        </span>
                      </div>
                    )}
                  </div>
                ))}

                {/* Structured Conversation State Snapshot */}
                {activeTraceMsg?.conversation_state?.active_customer?.cif && (
                  <div className="rounded-xl border p-2.5 space-y-1 text-[10.5px]" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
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
                        Mục tiêu: <span className="font-mono font-semibold">{activeTraceMsg.conversation_state.current_goal}</span>
                      </div>
                    )}
                  </div>
                )}

                {/* Quick Citation Links inside Trace Pane */}
                {activeTraceMsg?.citations?.length > 0 && (
                  <div className="rounded-xl border p-3 space-y-1.5" style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}>
                    <div className="text-[10.5px] font-extrabold uppercase tracking-wider" style={{ color: T.textMuted }}>
                      Trích dẫn kèm theo (bấm để đối chiếu)
                    </div>
                    {activeTraceMsg.citations.map((c, ci) => (
                      <button
                        key={ci}
                        type="button"
                        onClick={() => onOpenCitation?.(c)}
                        className="w-full text-left text-[11px] font-semibold px-2.5 py-1.5 rounded-lg border bg-white hover:bg-[#e8effa] transition flex items-center justify-between gap-2 cursor-pointer"
                        style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                      >
                        <span className="truncate">{c.title}</span>
                        <span className="shrink-0 font-mono text-[10px]">Tr.{c.page}</span>
                      </button>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>

          {/* Telemetry Footer */}
          {activeTrace?.stats && (
            <div
              className="px-4 py-2.5 text-[10.5px] font-mono space-y-1 shrink-0"
              style={{ backgroundColor: T.deepWarmBg, borderTop: `1px solid ${T.cardBorder}`, color: T.textSecondary }}
            >
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <span>
                  ⏱ {(activeTrace.stats.total_ms / 1000).toFixed(2)}s · {activeTrace.stats.llm_rounds} vòng LLM ·{' '}
                  {activeTrace.stats.sql_count} câu SQL
                </span>
              </div>
              <div className="flex items-center justify-between gap-2 text-[10px]" style={{ color: T.textMuted }}>
                <span className="truncate">{activeTrace.stats.model}</span>
                <span className="shrink-0">
                  Token: {activeTrace.stats.tokens_in} in / {activeTrace.stats.tokens_out} out
                </span>
              </div>
            </div>
          )}
        </div>
      </div>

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
