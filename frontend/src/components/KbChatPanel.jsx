import React, { useEffect, useRef, useState } from 'react'
import {
  Bot,
  Folder,
  Globe,
  Loader2,
  RotateCcw,
  Send,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
import { T } from '../lib/theme'
import { SourceList, renderCited } from './Citations'

const STARTER_PROMPTS = [
  'Quy chế tiền gửi có kỳ hạn và tiết kiệm dành cho khách hàng cá nhân?',
  'Quy trình phê duyệt trước thẻ tín dụng không tài sản bảo đảm theo lô?',
  'Điều kiện sản phẩm bảo lãnh dành cho khách hàng doanh nghiệp?',
  'Quy định phân loại thông tin và an toàn bảo mật hệ thống thông tin?',
]

function renderInlineBold(text) {
  return String(text || '')
    .split(/(\*\*[^*]+\*\*)/g)
    .map((part, j) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return <strong key={j} style={{ color: T.textHeading }}>{part.slice(2, -2)}</strong>
      }
      return <React.Fragment key={j}>{part}</React.Fragment>
    })
}

function renderFormattedText(text, citations, onOpenCitation) {
  const inline = (t) => renderCited(t, citations, onOpenCitation, renderInlineBold)
  const lines = String(text || '').split('\n')
  const blocks = []
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    const trimmed = line.trim()
    if (trimmed.startsWith('|') && i + 1 < lines.length && lines[i + 1].trim().startsWith('|')) {
      const tblLines = []
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        tblLines.push(lines[i].trim())
        i += 1
      }
      const parseRow = (r) => r.replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim())
      const header = parseRow(tblLines[0])
      const rows = tblLines.slice(2).map(parseRow)
      blocks.push(
        <div key={`tbl-${i}`} className="my-2 rounded-lg border overflow-x-auto" style={{ borderColor: T.cardBorder }}>
          <table className="w-full text-[11.5px] border-collapse">
            <thead>
              <tr style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}>
                {header.map((h, hi) => (
                  <th key={hi} className="px-2 py-1.5 text-left font-bold whitespace-nowrap" style={{ color: T.textHeading }}>
                    {inline(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, ri) => (
                <tr key={ri} style={{ borderTop: `1px solid ${T.divider}` }}>
                  {row.map((cell, ci) => (
                    <td key={ci} className="px-2 py-1.5 align-top" style={{ color: T.textBody }}>
                      {inline(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )
      continue
    }
    if (!trimmed) {
      blocks.push(<div key={i} className="h-1.5" />)
      i += 1
      continue
    }
    const isBullet = /^[-*•]\s+/.test(trimmed)
    const content = isBullet ? trimmed.replace(/^[-*•]\s+/, '') : trimmed
    const parts = inline(content)
    if (isBullet) {
      blocks.push(
        <div key={i} className="flex items-start gap-1.5 pl-1">
          <span className="mt-1.5 w-1 h-1 rounded-full shrink-0" style={{ backgroundColor: T.primary }} />
          <span className="flex-1">{parts}</span>
        </div>
      )
    } else {
      blocks.push(<p key={i}>{parts}</p>)
    }
    i += 1
  }
  return blocks
}

export default function KbChatPanel({
  open,
  onClose,
  docId, initialQuestion="",
  currentFolderLabel = '',
  currentDomainCode = null,
  currentTopicCode = null,
  onOpenSourceDoc,
}) {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState(initialQuestion)
  const [sending, setSending] = useState(false)
  const [scopeToFolder, setScopeToFolder] = useState(false)
  const [ratedIds, setRatedIds] = useState({})
  const bottomRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    if (!currentDomainCode) setScopeToFolder(false)
  }, [currentDomainCode])

  useEffect(() => {
    if (open) {
      setTimeout(() => inputRef.current?.focus(), 80)
    }
  }, [open])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  if (!open) return null

  const sendMessage = async (rawText) => {
    const text = String(rawText ?? input).trim()
    if (!text || sending) return
    setInput('')

    const userMsg = { id: `u-${Date.now()}`, role: 'user', content: text }
    const historyPayload = messages.slice(-4).map((m) => ({ role: m.role, content: m.content }))
    setMessages((prev) => [...prev, userMsg])
    setSending(true)

    try {
      const res = await api.chatKb({
        query: text,
        history: historyPayload,
        doc_id:docId,
        domain_code: scopeToFolder && currentDomainCode ? currentDomainCode : null,
        topic_code: scopeToFolder && currentTopicCode ? currentTopicCode : null,
        top_k: 5,
      })
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          content: res.answer || 'Không có phản hồi.',
          citations: res.citations || [],
          queryText: text,
          latencyMs: res.latency_ms,
        },
      ])
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: 'assistant',
          content: err?.message || 'Không thể kết nối tới trợ lý kho tri thức. Vui lòng thử lại.',
          citations: [],
          isError: true,
        },
      ])
    } finally {
      setSending(false)
    }
  }

  const handleFeedback = async (msg, rating) => {
    if (ratedIds[msg.id]) return
    setRatedIds((prev) => ({ ...prev, [msg.id]: rating }))
    try {
      await api.submitKbFeedback({
        query_text: msg.queryText || '',
        chunk_ids: (msg.citations || []).map((c) => c.chunk_id).filter(Boolean),
        rating,
        comment: '',
        agent_id: 'kb_chatbot',
      })
    } catch {
      // non-blocking
    }
  }

  return (
    <aside
      className="w-full lg:w-[370px] xl:w-[390px] shrink-0 flex flex-col border-t lg:border-t-0 lg:border-l h-[460px] lg:h-full min-h-0"
      style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
    >
      {/* HEADER */}
      <div
        className="px-4 py-3 border-b flex items-center justify-between gap-2 shrink-0"
        style={{ borderColor: T.cardBorder }}
      >
        <div className="flex items-center gap-2 min-w-0">
          <div
            className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0"
            style={{ backgroundColor: T.primaryLight, color: T.primary }}
          >
            <Sparkles className="w-3.5 h-3.5" />
          </div>
          <div className="min-w-0">
            <div className="text-[13px] font-bold leading-tight truncate" style={{ color: T.textHeading }}>
              Trợ lý Kho tri thức
            </div>
            <div className="text-xs truncate" style={{ color: T.textMuted }}>
              Hỏi đáp trực tiếp có trích dẫn trang
            </div>
          </div>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          {messages.length > 0 && (
            <button
              type="button"
              onClick={() => setMessages([])}
              className="w-7 h-7 rounded-lg flex items-center justify-center hover:bg-black/5 cursor-pointer transition"
              style={{ color: T.textMuted }}
              title="Làm mới hội thoại"
              aria-label="Làm mới hội thoại"
            >
              <RotateCcw className="w-3.5 h-3.5" />
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            className="w-7 h-7 rounded-lg flex items-center justify-center hover:bg-black/5 cursor-pointer transition"
            style={{ color: T.textMuted }}
            title="Đóng trợ lý"
            aria-label="Đóng trợ lý"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* OPTIONAL FOLDER SCOPE TOGGLE */}
      {currentDomainCode && (
        <div
          className="px-3.5 py-2 border-b flex items-center justify-between gap-2 text-xs shrink-0"
          style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder }}
        >
          <span style={{ color: T.textMuted }}>Phạm vi hỏi:</span>
          <div className="inline-flex rounded-lg border p-0.5" style={{ borderColor: T.cardBorder, backgroundColor: T.cardBg }}>
            <button
              type="button"
              onClick={() => setScopeToFolder(false)}
              className="px-2 py-0.5 rounded-md inline-flex items-center gap-1 cursor-pointer transition"
              style={{
                backgroundColor: !scopeToFolder ? T.primaryLight : 'transparent',
                color: !scopeToFolder ? T.primary : T.textMuted,
                fontWeight: !scopeToFolder ? 700 : 500,
              }}
            >
              <Globe className="w-3 h-3" /> Toàn kho
            </button>
            <button
              type="button"
              onClick={() => setScopeToFolder(true)}
              className="px-2 py-0.5 rounded-md inline-flex items-center gap-1 cursor-pointer transition max-w-[140px] truncate"
              style={{
                backgroundColor: scopeToFolder ? T.primaryLight : 'transparent',
                color: scopeToFolder ? T.primary : T.textMuted,
                fontWeight: scopeToFolder ? 700 : 500,
              }}
              title={currentFolderLabel}
              aria-label={currentFolderLabel}
            >
              <Folder className="w-3 h-3 shrink-0" />
              <span className="truncate">{currentFolderLabel || 'Thư mục này'}</span>
            </button>
          </div>
        </div>
      )}

      {/* CHAT MESSAGES */}
      <div className="flex-1 min-h-0 overflow-y-auto p-3.5 space-y-3">
        {messages.length === 0 ? (
          <div className="py-4 space-y-3">
            <div className="text-center space-y-1">
              <div
                className="w-10 h-10 mx-auto rounded-2xl flex items-center justify-center"
                style={{ backgroundColor: T.primaryLight, color: T.primary }}
              >
                <Bot className="w-5 h-5" />
              </div>
              <div className="text-[13px] font-semibold" style={{ color: T.textHeading }}>
                Hỏi nhanh quy định & tài liệu
              </div>
              <p className="text-xs leading-relaxed px-2" style={{ color: T.textMuted }}>
                Trả lời dựa trên các văn bản bạn được phép xem và dẫn thẳng tới đúng trang gốc.
              </p>
            </div>

            <div className="space-y-1.5 pt-1">
              {STARTER_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => sendMessage(prompt)}
                  className="w-full text-left px-3 py-2 rounded-xl border text-[12px] leading-snug hover:opacity-90 cursor-pointer transition"
                  style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.textSecondary }}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => {
            if (msg.role === 'user') {
              return (
                <div key={msg.id} className="flex justify-end">
                  <div
                    className="max-w-[85%] px-3 py-2 rounded-2xl rounded-br-md text-[12.5px] leading-relaxed text-white"
                    style={{ backgroundColor: T.primary }}
                  >
                    {msg.content}
                  </div>
                </div>
              )
            }

            return (
              <div key={msg.id} className="flex justify-start">
                <div
                  className="max-w-[94%] rounded-2xl rounded-bl-md border px-3 py-2.5 space-y-2 text-[12.5px] leading-relaxed"
                  style={{
                    backgroundColor: msg.isError ? T.errorBg : T.subtleBg,
                    borderColor: msg.isError ? T.error : T.cardBorder,
                    color: msg.isError ? T.errorDark : T.text,
                  }}
                >
                  <div className="space-y-1">{renderFormattedText(msg.content, msg.citations, onOpenSourceDoc)}</div>

                  {msg.citations?.length > 0 && (
                    <div className="pt-2 border-t" style={{ borderColor: T.cardBorder }}>
                      <SourceList citations={msg.citations} onOpen={onOpenSourceDoc} />
                    </div>
                  )}

                  {!msg.isError && (
                    <div className="flex items-center justify-between pt-0.5 text-xs" style={{ color: T.textLight }}>
                      <span>{msg.latencyMs ? `${(msg.latencyMs / 1000).toFixed(1)}s` : ''}</span>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => handleFeedback(msg, 'UP')}
                          className="p-1 rounded hover:bg-black/5 cursor-pointer"
                          style={{ color: ratedIds[msg.id] === 'UP' ? T.success : T.textLight }}
                          title="Câu trả lời hữu ích"
                          aria-label="Câu trả lời hữu ích"
                        >
                          <ThumbsUp className="w-3 h-3" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleFeedback(msg, 'DOWN')}
                          className="p-1 rounded hover:bg-black/5 cursor-pointer"
                          style={{ color: ratedIds[msg.id] === 'DOWN' ? T.error : T.textLight }}
                          title="Chưa chính xác"
                          aria-label="Chưa chính xác"
                        >
                          <ThumbsDown className="w-3 h-3" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )
          })
        )}

        {sending && (
          <div className="flex items-center gap-2 px-3 py-2 rounded-xl text-[12px]" style={{ color: T.textMuted }}>
            <Loader2 className="w-3.5 h-3.5 animate-spin" style={{ color: T.primary }} />
            Đang tra cứu tài liệu...
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* INPUT BAR */}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          sendMessage()
        }}
        className="p-3 border-t flex items-center gap-2 shrink-0"
        style={{ borderColor: T.cardBorder, backgroundColor: T.cardBg }}
      >
        <input
          ref={inputRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Đặt câu hỏi về tài liệu..."
          disabled={sending}
          className="flex-1 h-[36px] px-3 rounded-xl border text-[12.5px] outline-none"
          style={{ backgroundColor: T.subtleBg, borderColor: T.cardBorder, color: T.text }}
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="w-[36px] h-[36px] rounded-xl flex items-center justify-center text-white cursor-pointer disabled:opacity-40 transition shrink-0"
          style={{ backgroundColor: T.primary }}
          title="Gửi câu hỏi"
          aria-label="Gửi câu hỏi"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </aside>
  )
}
