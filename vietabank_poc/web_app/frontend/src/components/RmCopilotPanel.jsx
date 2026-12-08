import React, { useState } from 'react'
import { ArrowUpRight, BookOpen, PlusCircle, Send, Sparkles } from 'lucide-react'
import { api } from '../lib/api'
import { MarkdownText, T } from '../lib/theme'

export default function RmCopilotPanel({
  cif,
  username,
  status,
  disabled = false,
  compact = false,
  onOpenLeadModal,
  onOpenPdfPage,
  onExpandToAgent,
  heightClass = 'h-[calc(100vh-140px)]',
}) {
  const [chatHistory, setChatHistory] = useState([])
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)

  const handleAsk = async (qText) => {
    const q = (qText ?? question).trim()
    if (!q || !cif || disabled) return
    setQuestion('')
    setChatHistory((prev) => [...prev, { role: 'user', content: q }])
    setLoading(true)
    try {
      const res = await api.chatAi(cif, q, username)
      setChatHistory((prev) => [...prev, { role: 'assistant', ...res }])
    } catch (err) {
      setChatHistory((prev) => [...prev, { role: 'error', content: err.message }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div
      className={`bg-white rounded-2xl border flex flex-col overflow-hidden ${heightClass}`}
      style={{ borderColor: T.cardBorder }}
    >
      {/* Header */}
      <div
        className="px-4 py-3 flex items-center gap-2.5 shrink-0"
        style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
      >
        <span
          className="w-8 h-8 rounded-[10px] flex items-center justify-center text-white shrink-0"
          style={{ backgroundColor: T.primary }}
        >
          <Sparkles className="w-4 h-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="text-[13.5px] font-extrabold leading-tight truncate" style={{ color: T.textHeading }}>
            RM Copilot · CIF {cif || '—'}
          </div>
          <div className="text-[11px] mt-0.5 flex items-center gap-1.5" style={{ color: T.textMuted }}>
            <span
              className="w-1.5 h-1.5 rounded-full shrink-0"
              style={{
                backgroundColor:
                  status?.ai_mode === 'GEMINI_LIVE' || status?.ai_mode === 'OCI_GENAI_LIVE'
                    ? T.success
                    : T.primary,
              }}
            />
            <span className="truncate">
              {status?.ai_mode === 'GEMINI_LIVE'
                ? `Gemini Live · ${status.ai_model}`
                : status?.ai_mode === 'OCI_GENAI_LIVE'
                  ? `OCI GenAI Live · ${status.ai_model}`
                  : 'Policy PDF RAG Copilot'}
            </span>
          </div>
        </div>
        {onExpandToAgent && cif && (
          <button
            type="button"
            onClick={() => onExpandToAgent(cif)}
            title="Mở toàn màn hình AI Agent kèm Vết truy xuất"
            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[10.5px] font-bold border bg-white hover:bg-[#e8effa] transition shrink-0 cursor-pointer"
            style={{ borderColor: T.cardBorder, color: T.primaryDark }}
          >
            AI Agent <ArrowUpRight className="w-3 h-3" />
          </button>
        )}
      </div>

      {/* Quick Prompts */}
      <div
        className="px-3.5 py-2 flex flex-wrap gap-1.5 shrink-0"
        style={{ backgroundColor: T.cardBg, borderBottom: `1px solid ${T.divider}` }}
      >
        {[
          { label: 'Gọi bán được không?', q: 'Hôm nay tôi gọi bán sản phẩm cho khách này được không?' },
          { label: 'Gợi ý NBO & NBA', q: 'Nên tư vấn sản phẩm gì (NBO) và hành động gì (NBA)?' },
          ...(compact
            ? []
            : [
                { label: 'Thủ tục & biểu phí', q: 'Thủ tục & biểu phí mở thẻ Visa Platinum là gì?' },
                { label: 'Viết lời mở đầu', q: 'Viết 1 lời mở đầu ngắn gọn, lịch sự cho RM gọi khách hàng này.' },
              ]),
        ].map((item) => (
          <button
            key={item.label}
            type="button"
            disabled={disabled || loading || !cif}
            onClick={() => handleAsk(item.q)}
            className="text-[11px] font-semibold px-2.5 py-1 rounded-full border transition hover:bg-[#e8effa] hover:border-[#1e4485] disabled:opacity-40 cursor-pointer"
            style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder, color: T.textSecondary }}
          >
            {item.label}
          </button>
        ))}
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
        {chatHistory.length === 0 && (
          <div className="h-full flex flex-col items-center justify-center text-center px-4">
            <div
              className="w-10 h-10 rounded-2xl flex items-center justify-center mb-2.5"
              style={{ backgroundColor: T.primaryLight, color: T.primary }}
            >
              <Sparkles className="w-5 h-5" />
            </div>
            <div className="text-xs font-semibold" style={{ color: T.textMuted }}>
              {cif ? `Chọn gợi ý hoặc đặt câu hỏi cho CIF ${cif}` : 'Chọn 1 khách hàng để bắt đầu hỏi RM Copilot'}
            </div>
          </div>
        )}

        {chatHistory.map((m, idx) => (
          <div key={idx} className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}>
            {m.role === 'user' ? (
              <div
                className="max-w-[86%] rounded-2xl rounded-br-sm px-3.5 py-2 text-xs font-medium text-white"
                style={{ backgroundColor: T.sidebarBg }}
              >
                {m.content}
              </div>
            ) : m.role === 'error' ? (
              <div
                className="w-full rounded-xl px-3.5 py-2.5 text-xs border"
                style={{ backgroundColor: T.errorBg, borderColor: '#efc2b7', color: T.errorDark }}
              >
                {m.content}
              </div>
            ) : (
              <div
                className="w-full rounded-2xl border p-3 space-y-2"
                style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
              >
                <MarkdownText text={m.answer} />
                {m.citations?.length > 0 && (
                  <div className="pt-2 space-y-1" style={{ borderTop: `1px solid ${T.cardBorder}` }}>
                    <div className="text-[10px] font-bold uppercase tracking-wider flex items-center gap-1" style={{ color: T.textMuted }}>
                      <BookOpen className="w-3 h-3" /> Trích dẫn PDF
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {m.citations.map((c, ci) => (
                        <button
                          key={ci}
                          type="button"
                          onClick={() => onOpenPdfPage?.(c)}
                          className="text-[10.5px] font-semibold px-2 py-0.5 rounded-md border bg-white hover:bg-[#e8effa] transition cursor-pointer"
                          style={{ borderColor: T.cardBorder, color: T.primaryDark }}
                        >
                          {c.title.split(':')[0]} (Tr.{c.page})
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {m.can_create_lead && m.suggested_lead && onOpenLeadModal && (
                  <button
                    type="button"
                    onClick={() => onOpenLeadModal(m.suggested_lead)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[11px] font-bold text-white cursor-pointer"
                    style={{ backgroundColor: T.primary }}
                  >
                    <PlusCircle className="w-3.5 h-3.5" />
                    Tạo Lead ngay
                  </button>
                )}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div
            className="inline-flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-medium animate-pulse"
            style={{ backgroundColor: T.warningBg, color: T.warning }}
          >
            <Sparkles className="w-3.5 h-3.5" />
            Đang phân tích...
          </div>
        )}
      </div>

      {/* Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          handleAsk()
        }}
        className="p-2.5 flex gap-2 shrink-0"
        style={{ borderTop: `1px solid ${T.cardBorder}`, backgroundColor: T.deepWarmBg }}
      >
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={disabled || loading || !cif}
          placeholder={cif ? `Hỏi về CIF ${cif}...` : 'Chọn khách hàng...'}
          className="flex-1 text-xs bg-white border rounded-xl px-3 py-2 focus:outline-none focus:border-[#1e4485]"
          style={{ borderColor: T.cardBorder, color: T.textHeading }}
        />
        <button
          type="submit"
          disabled={disabled || loading || !question.trim() || !cif}
          className="px-3 py-2 rounded-xl text-white transition hover:opacity-95 disabled:opacity-40 cursor-pointer"
          style={{ backgroundColor: T.primary }}
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </div>
  )
}
