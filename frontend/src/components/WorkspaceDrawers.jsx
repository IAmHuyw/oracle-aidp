import React, { useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowUpRight,
  Bot,
  BookOpen,
  FileEdit,
  Loader2,
  Maximize2,
  Search,
  Send,
  Sparkles,
  User,
  X,
} from 'lucide-react'
import { SourceList, renderCited } from './Citations'
import { api } from '../lib/api'
import { avatarColor, getInitials, T } from '../lib/theme'
import { Drawer, Modal } from './OverlayPrimitives'
import SmartNoteWorkspace from '../pages/SmartNotePage'

/**
 * In-place slide-over Smart Note drawer so RM never loses their current screen/scroll position.
 */
export function SmartNoteDrawer({
  customer,
  username,
  customers = [],
  onClose,
  onSaved,
  onAskAi,
  showToast,
}) {
  return (
    <Drawer
      open={Boolean(customer)}
      onClose={onClose}
      ariaLabel={customer ? `Smart Note · ${customer.full_name}` : 'Smart Note'}
      widthClass="w-[92vw] sm:w-[780px] lg:w-[880px] xl:w-[940px]"
    >
      {customer && (
        <>
          <div
            className="px-4 py-3 flex items-center justify-between gap-2 shrink-0"
            style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
          >
            <div className="flex items-center gap-2.5 min-w-0">
              <span
                className="w-8 h-8 rounded-xl flex items-center justify-center text-white shrink-0"
                style={{ backgroundColor: T.primary }}
              >
                <FileEdit className="w-4 h-4" />
              </span>
              <div className="min-w-0">
                <div className="text-[13.5px] font-extrabold truncate" style={{ color: T.textHeading }}>
                  Smart Note · {customer.full_name}
                </div>
                <div className="text-xs tabular-nums truncate" style={{ color: T.textMuted }}>
                  CIF {customer.cif}
                  {customer.segment ? ` · ${customer.segment}` : ''}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              {onAskAi && (
                <button
                  type="button"
                  onClick={() => {
                    onClose?.()
                    onAskAi(customer)
                  }}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-bold text-white cursor-pointer hover:opacity-95"
                  style={{ backgroundColor: T.primary }}
                >
                  <Sparkles className="w-3 h-3" /> Hỏi AI
                </button>
              )}
              <button
                type="button"
                onClick={onClose}
                aria-label="Đóng Smart Note"
                title="Đóng (Esc)"
                className="w-8 h-8 rounded-lg border bg-white flex items-center justify-center cursor-pointer"
                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-4 sm:p-5" style={{ backgroundColor: T.pageBg }}>
            <SmartNoteWorkspace
              key={String(customer.cif)}
              username={username}
              customers={customers}
              lockedCustomer={customer}
              showToast={showToast}
              onSaved={(note) => {
                onSaved?.(note)
                onClose?.()
              }}
            />
          </div>
        </>
      )}
    </Drawer>
  )
}

function renderBold(text) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, idx) =>
    part.startsWith('**') && part.endsWith('**') ? (
      <strong key={idx} style={{ color: T.textHeading }}>
        {part.slice(2, -2)}
      </strong>
    ) : (
      <React.Fragment key={idx}>{part}</React.Fragment>
    )
  )
}

function renderSimpleMarkdown(text, citations, onOpenCitation) {
  return String(text)
    .split('\n')
    .map((line, i) =>
      line.trim() ? (
        <p key={i} className="leading-relaxed">
          {renderCited(line, citations, onOpenCitation, renderBold)}
        </p>
      ) : (
        <div key={i} className="h-2" />
      )
    )
}

const STARTER_QUESTIONS = [
  'Tóm tắt nhanh hồ sơ tài sản & điểm cần lưu ý của khách hàng này',
  'Khách hàng này có đang bị chặn bán theo Điều 11 hay sự cố mở không?',
  'Gợi ý sản phẩm NBO phù hợp nhất và kịch bản tư vấn ngắn gọn',
]

/**
 * In-place AI Copilot Side Drawer so RM can ask AI about a customer without leaving their current page.
 */
export function AiCopilotDrawer({
  target, // { cif, full_name }
  username,
  onClose,
  onExpandFull,
  onOpenCitation,
  onOpenFull360,
  showToast,
}) {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const scrollRef = useRef(null)

  useEffect(() => {
    setMessages([])
    setInput('')
    setLoading(false)
  }, [target?.cif])

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [messages, loading])

  const sendQuestion = async (rawQ) => {
    const q = (rawQ ?? input).trim()
    if (!q || loading || !target) return
    setInput('')
    const historyPayload = messages
      .filter((m) => m.role === 'user' || m.role === 'assistant')
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.role === 'user' ? m.content : m.answer }))

    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: 'user', content: q }])
    setLoading(true)
    try {
      const res = await api.agentChat({
        question: q,
        username,
        active_cif: String(target.cif),
        history: historyPayload,
      })
      setMessages((prev) => [...prev, { id: `a-${Date.now()}`, role: 'assistant', ...res }])
    } catch (err) {
      const msg = err.message || 'Không thể kết nối AI Assistant'
      showToast?.(msg, 'error')
      setMessages((prev) => [
        ...prev,
        { id: `e-${Date.now()}`, role: 'assistant', answer: `Đã xảy ra lỗi: ${msg}`, isError: true },
      ])
    } finally {
      setLoading(false)
    }
  }

  return (
    <Drawer
      open={Boolean(target)}
      onClose={onClose}
      ariaLabel={target ? `AI Copilot · ${target.full_name || target.cif}` : 'AI Copilot'}
      widthClass="w-full sm:w-[460px] lg:w-[500px]"
    >
      {target && (
        <>
          {/* Header */}
          <div
            className="px-4 py-3 flex items-center justify-between gap-2 shrink-0"
            style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
          >
            <div className="flex items-center gap-2.5 min-w-0">
              <span
                className="w-8 h-8 rounded-xl flex items-center justify-center text-white shrink-0"
                style={{ backgroundColor: T.primary }}
              >
                <Bot className="w-4 h-4" />
              </span>
              <div className="min-w-0">
                <div className="text-[13.5px] font-extrabold truncate" style={{ color: T.textHeading }}>
                  AI Copilot · {target.full_name || `CIF ${target.cif}`}
                </div>
                <div className="text-xs tabular-nums truncate" style={{ color: T.textMuted }}>
                  Đang gắn ngữ cảnh CIF {target.cif}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              {onOpenFull360 && (
                <button
                  type="button"
                  onClick={() => {
                    onClose?.()
                    onOpenFull360(String(target.cif))
                  }}
                  title="Mở Hồ sơ 360"
                  aria-label="Mở Hồ sơ 360"
                  className="px-2.5 py-1.5 rounded-lg border bg-white text-xs font-bold inline-flex items-center gap-1 cursor-pointer hover:opacity-90"
                  style={{ borderColor: T.cardBorder, color: T.textSecondary }}
                >
                  <User className="w-3.5 h-3.5" /> 360°
                </button>
              )}
              {onExpandFull && (
                <button
                  type="button"
                  onClick={() => {
                    onClose?.()
                    onExpandFull(target)
                  }}
                  title="Mở rộng toàn màn hình AI Assistant"
                  aria-label="Mở rộng toàn màn hình AI Assistant"
                  className="w-8 h-8 rounded-lg border bg-white flex items-center justify-center cursor-pointer hover:opacity-90"
                  style={{ borderColor: T.cardBorder, color: T.primary }}
                >
                  <Maximize2 className="w-3.5 h-3.5" />
                </button>
              )}
              <button
                type="button"
                onClick={onClose}
                aria-label="Đóng AI Copilot"
                title="Đóng (Esc)"
                className="w-8 h-8 rounded-lg border bg-white flex items-center justify-center cursor-pointer"
                style={{ borderColor: T.cardBorder, color: T.textSecondary }}
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Messages Body */}
          <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-3.5">
            {messages.length === 0 ? (
              <div className="space-y-3 pt-2">
                <div
                  className="rounded-xl p-3.5 text-[13px] space-y-1"
                  style={{ backgroundColor: T.warmBg }}
                >
                  <div className="font-semibold flex items-center gap-1.5" style={{ color: T.textHeading }}>
                    <Sparkles className="w-3.5 h-3.5" style={{ color: T.primary }} />
                    Ngữ cảnh: {target.full_name || `CIF ${target.cif}`}
                  </div>
                  <p className="leading-relaxed text-[12.5px]" style={{ color: T.textSecondary }}>
                    Tra cứu nhanh tài sản, sự cố mở, điều kiện sản phẩm hoặc kịch bản tư vấn cho khách hàng này.
                  </p>
                </div>

                <div className="space-y-2">
                  <div className="text-[12.5px] font-semibold" style={{ color: T.textMuted }}>
                    Gợi ý câu hỏi
                  </div>
                  {STARTER_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => sendQuestion(q)}
                      className="w-full text-left px-3.5 py-2.5 rounded-xl border text-[13px] font-medium transition hover:border-[#1e4485]/40 cursor-pointer flex items-center justify-between gap-2"
                      style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textBody }}
                    >
                      <span>{q}</span>
                      <ArrowUpRight className="w-3.5 h-3.5 shrink-0" style={{ color: T.primary }} />
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div
                    className={`max-w-[90%] rounded-2xl px-3.5 py-2.5 text-[13px] space-y-2 ${
                      m.role === 'user' ? 'text-white' : 'border'
                    }`}
                    style={
                      m.role === 'user'
                        ? { backgroundColor: T.primary }
                        : {
                            backgroundColor: m.isError ? T.errorBg : T.warmBg,
                            borderColor: m.isError ? T.error : T.cardBorder,
                            color: m.isError ? T.errorDark : T.textBody,
                          }
                    }
                  >
                    {m.role === 'user' ? (
                      <div className="leading-relaxed">{m.content}</div>
                    ) : (
                      <>
                        <div className="space-y-1">{renderSimpleMarkdown(m.answer || '', m.citations, onOpenCitation)}</div>
                        {m.citations?.length > 0 && (
                          <div className="pt-2 border-t" style={{ borderColor: T.divider }}>
                            <SourceList citations={m.citations} onOpen={onOpenCitation} />
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </div>
              ))
            )}

            {loading && (
              <div className="flex items-center gap-2 text-xs px-3 py-2" style={{ color: T.textMuted }}>
                <Loader2 className="w-3.5 h-3.5 animate-spin" style={{ color: T.primary }} />
                AI đang phân tích hồ sơ CIF {target.cif}...
              </div>
            )}
          </div>

          {/* Input Footer */}
          <form
            onSubmit={(e) => {
              e.preventDefault()
              sendQuestion()
            }}
            className="p-3 shrink-0 flex items-center gap-2"
            style={{ backgroundColor: T.deepWarmBg, borderTop: `1px solid ${T.cardBorder}` }}
          >
            <input
              data-autofocus
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={`Hỏi AI về ${target.full_name || `CIF ${target.cif}`}...`}
              aria-label="Nhập câu hỏi cho AI Copilot"
              className="flex-1 px-3.5 py-2 rounded-xl border text-xs bg-white"
              style={{ borderColor: T.cardBorder, color: T.textHeading }}
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              aria-label="Gửi câu hỏi"
              className="w-9 h-9 rounded-xl text-white flex items-center justify-center cursor-pointer disabled:opacity-40 shrink-0"
              style={{ backgroundColor: T.primary }}
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </>
      )}
    </Drawer>
  )
}

/**
 * Unified Command Palette (Cmd+K / Ctrl+K) replacing the duplicate topbar search box.
 * Lets users jump to any workspace OR inspect any customer cleanly.
 */
export function CommandPaletteModal({
  open,
  onClose,
  customers = [],
  navItems = [],
  onSelectCustomer,
  onOpenFull360,
  onNavigate,
}) {
  const [query, setQuery] = useState('')

  useEffect(() => {
    if (open) setQuery('')
  }, [open])

  const q = query.trim().toLowerCase()

  const matchedNav = useMemo(() => {
    if (!q) return navItems
    return navItems.filter((it) => it.label.toLowerCase().includes(q) || it.key.toLowerCase().includes(q))
  }, [navItems, q])

  const matchedCustomers = useMemo(() => {
    if (!q) return customers.slice(0, 5)
    return customers
      .filter(
        (c) =>
          String(c.cif).includes(q) ||
          (c.full_name || '').toLowerCase().includes(q) ||
          (c.segment || '').toLowerCase().includes(q) ||
          (c.branch_id || '').toLowerCase().includes(q)
      )
      .slice(0, 6)
  }, [customers, q])

  const handleEnter = (e) => {
    if (e.key !== 'Enter') return
    if (matchedCustomers.length > 0 && q) {
      e.preventDefault()
      onSelectCustomer?.(matchedCustomers[0].cif)
      onClose?.()
    } else if (matchedNav.length > 0 && q) {
      e.preventDefault()
      onNavigate?.(matchedNav[0].key)
      onClose?.()
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={null}
      ariaLabel="Tìm nhanh khách hàng hoặc chuyển trang"
      maxWidthClass="max-w-lg"
      contentClassName="p-0"
    >
      <div className="flex items-center gap-2.5 px-4 py-3 border-b" style={{ borderColor: T.cardBorder }}>
        <Search className="w-4 h-4 shrink-0" style={{ color: T.textMuted }} />
        <input
          data-autofocus
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={handleEnter}
          placeholder="Tìm CIF, tên khách hàng hoặc chuyển nhanh màn hình..."
          aria-label="Tìm nhanh CIF, tên khách hàng hoặc màn hình"
          className="flex-1 bg-transparent text-[13.5px] outline-none border-none"
          style={{ color: T.textHeading }}
        />
        <kbd
          className="px-1.5 py-0.5 rounded-md text-[11px] tabular-nums border shrink-0"
          style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textMuted }}
        >
          ESC
        </kbd>
      </div>

      <div className="max-h-[60vh] overflow-y-auto p-3 space-y-4">
        {/* Customers */}
        <div>
          <div className="px-2 pb-1.5 text-[11px] font-bold uppercase tracking-wider" style={{ color: T.textMuted }}>
            {q ? `Khách hàng (${matchedCustomers.length})` : 'Khách hàng gần đây'}
          </div>
          {matchedCustomers.length === 0 ? (
            <div className="px-3 py-3 text-xs text-center" style={{ color: T.textMuted }}>
              Không tìm thấy khách hàng khớp "{query}"
            </div>
          ) : (
            <div className="space-y-0.5">
              {matchedCustomers.map((c) => (
                <div
                  key={c.cif}
                  className="flex items-center justify-between gap-2 px-2.5 py-2 rounded-xl hover:bg-[#f5f8fd] transition"
                >
                  <button
                    type="button"
                    onClick={() => {
                      onSelectCustomer?.(c.cif)
                      onClose?.()
                    }}
                    className="flex items-center gap-2.5 min-w-0 flex-1 text-left cursor-pointer"
                  >
                    <span
                      className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold text-white shrink-0"
                      style={{ backgroundColor: avatarColor(c.full_name) }}
                    >
                      {getInitials(c.full_name)}
                    </span>
                    <div className="min-w-0">
                      <div className="text-[13px] font-bold truncate" style={{ color: T.textHeading }}>
                        {c.full_name}
                      </div>
                      <div className="text-xs truncate" style={{ color: T.textMuted }}>
                        CIF {c.cif} · {c.branch_id} · {c.segment}
                      </div>
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      onOpenFull360?.(c.cif)
                      onClose?.()
                    }}
                    className="px-2.5 py-1 rounded-lg text-xs font-bold shrink-0 cursor-pointer hover:opacity-85"
                    style={{ backgroundColor: T.primaryLight, color: T.primaryDark }}
                  >
                    Hồ sơ 360°
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Workspaces */}
        {matchedNav.length > 0 && (
          <div>
            <div className="px-2 pb-1.5 text-[11px] font-bold uppercase tracking-wider" style={{ color: T.textMuted }}>
              Chuyển nhanh màn hình
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              {matchedNav.map((item) => {
                const Icon = item.icon
                return (
                  <button
                    key={item.key}
                    type="button"
                    onClick={() => {
                      onNavigate?.(item.key)
                      onClose?.()
                    }}
                    className="flex items-center gap-2 px-3 py-2 rounded-xl border text-left text-xs font-semibold hover:bg-[#f5f8fd] transition cursor-pointer"
                    style={{ borderColor: T.cardBorder, color: T.textHeading }}
                  >
                    <Icon className="w-3.5 h-3.5 shrink-0" style={{ color: T.primary }} />
                    <span className="truncate">{item.label}</span>
                  </button>
                )
              })}
            </div>
          </div>
        )}
      </div>
    </Modal>
  )
}
