import React, { useEffect, useState } from 'react'
import {
  BookOpen,
  Brain,
  CheckCircle2,
  Copy,
  Cpu,
  Globe,
  Info,
  Lock,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Shield,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
import VabSelect from '../components/VabSelect'
import { ConfirmModal, T } from '../lib/theme'

const READ_ONLY_TOOLS = [
  'customer_profile_search',
  'holdings_and_cards_lookup',
  'interaction_history_lookup',
  'policy_rag_search',
]

const SHORT_TOOL_LABELS = {
  customer_profile_search: 'Hồ sơ 360',
  holdings_and_cards_lookup: 'Tiền gửi & Thẻ',
  interaction_history_lookup: 'Tương tác & Sự cố',
  nbo_nba_recommend: 'Gợi ý NBO',
  portfolio_analytics_query: 'Thống kê danh mục',
  policy_rag_search: 'Quy định PDF',
  lead_create_propose: 'Tạo Lead',
}

const KB_SCOPE_LABELS = {
  ALL: 'Toàn bộ PDF',
  CARD_CREDIT: 'Thẻ & Tín dụng',
  DEPOSIT_LOAN: 'Tiền gửi & Vay',
  CSKH_COMPLIANCE: 'CSKH & Tuân thủ',
}

function AgentFormModal({ initial, meta, username, canPublishGlobal = false, onClose, onSaved, showToast }) {
  const isEdit = Boolean(initial?.agent_id)
  const allTools = meta?.tools || []
  const models = meta?.models || [{ id: 'gemini-3.5-flash-lite', label: 'Gemini 3.5 Flash Lite' }]
  const kbScopes = meta?.kb_scopes || [{ id: 'ALL', label: 'Toàn bộ Quy định PDF (14 Điều)' }]

  const [name, setName] = useState(initial?.name || '')
  const [shortName, setShortName] = useState(initial?.short_name || '')
  const [description, setDescription] = useState(initial?.description || '')
  const [badge, setBadge] = useState(initial?.badge || 'Tùy chỉnh')
  const [modelName, setModelName] = useState(initial?.model_name || 'gemini-3.5-flash-lite')
  const [kbScope, setKbScope] = useState(initial?.kb_scope || 'ALL')
  const [memoryEnabled, setMemoryEnabled] = useState(initial?.memory_enabled ?? true)
  const [selectedTools, setSelectedTools] = useState(
    initial?.tools?.length ? [...initial.tools] : ['customer_profile_search', 'policy_rag_search']
  )
  const [systemPrompt, setSystemPrompt] = useState(initial?.system_prompt || '')
  const [status, setStatus] = useState(initial?.status || 'DRAFT')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const toggleTool = (tid) => {
    setSelectedTools((prev) =>
      prev.includes(tid) ? prev.filter((x) => x !== tid) : [...prev, tid]
    )
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (name.trim().length < 2) {
      showToast?.('Tên Agent phải có ít nhất 2 ký tự', 'error')
      return
    }
    if (selectedTools.length === 0) {
      showToast?.('Vui lòng chọn ít nhất 1 công cụ cho Agent', 'error')
      return
    }
    setSaving(true)
    try {
      const payload = {
        username,
        name: name.trim(),
        short_name: shortName.trim() || name.trim().slice(0, 26),
        description: description.trim(),
        badge: badge.trim() || 'Tùy chỉnh',
        system_prompt: systemPrompt.trim(),
        tools: selectedTools,
        model_name: modelName,
        memory_enabled: memoryEnabled,
        kb_scope: kbScope,
        status,
      }
      if (isEdit) {
        await api.updateAgent(initial.agent_id, payload)
        showToast?.(`Đã cập nhật Agent "${payload.name}"`)
      } else {
        await api.createAgent(payload)
        showToast?.(`Đã tạo Agent "${payload.name}"`)
      }
      onSaved?.()
      onClose?.()
    } catch (err) {
      showToast?.(err.message || 'Không thể lưu Agent', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-[2px]" onClick={onClose} />
      <form
        onSubmit={handleSubmit}
        className="relative z-10 w-full max-w-2xl max-h-[90vh] flex flex-col rounded-2xl border shadow-2xl overflow-hidden"
        style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
      >
        {/* Header */}
        <div
          className="px-5 py-4 flex items-center justify-between gap-3 shrink-0"
          style={{ backgroundColor: T.deepWarmBg, borderBottom: `1px solid ${T.cardBorder}` }}
        >
          <div className="flex items-center gap-2.5">
            <span
              className="w-8 h-8 rounded-xl flex items-center justify-center text-white"
              style={{ backgroundColor: T.primary }}
            >
              <Sparkles className="w-4 h-4" />
            </span>
            <h3 className="text-[15px] font-extrabold" style={{ color: T.textHeading }}>
              {isEdit ? `Chỉnh sửa · ${initial.name}` : 'Tạo Agent mới'}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-xl border flex items-center justify-center cursor-pointer hover:opacity-80"
            style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable Form Body */}
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
                Tên Agent *
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="VD: Trợ lý Thẩm định & Tín dụng"
                className="w-full px-3 py-2 rounded-xl border text-xs outline-none"
                style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
              />
            </div>
            <div>
              <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
                Tên ngắn
              </label>
              <input
                type="text"
                value={shortName}
                onChange={(e) => setShortName(e.target.value)}
                placeholder="VD: Thẩm định & Tín dụng"
                className="w-full px-3 py-2 rounded-xl border text-xs outline-none"
                style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
              />
            </div>
          </div>

          <div>
            <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
              Mô tả
            </label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Mô tả ngắn nhiệm vụ của Agent..."
              className="w-full px-3 py-2 rounded-xl border text-xs outline-none resize-none"
              style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
            />
          </div>

          {/* Model + KB Scope */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="min-w-0">
              <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
                Model
              </label>
              <VabSelect
                className="w-full"
                value={modelName}
                onChange={setModelName}
                options={models.map((m) => ({ value: m.id, label: m.label }))}
              />
            </div>
            <div className="min-w-0">
              <label className="block text-[11.5px] font-bold mb-1" style={{ color: T.textHeading }}>
                Kho tri thức
              </label>
              <VabSelect
                className="w-full"
                value={kbScope}
                onChange={setKbScope}
                options={kbScopes.map((k) => ({ value: k.id, label: k.label }))}
              />
            </div>
          </div>

          {/* Memory + Status toggles */}
          <div
            className="rounded-xl px-3 py-2.5 border flex items-center justify-between gap-4 flex-wrap"
            style={{ backgroundColor: T.warmBg, borderColor: T.cardBorder }}
          >
            <label className="flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={memoryEnabled}
                onChange={(e) => setMemoryEnabled(e.target.checked)}
                className="w-4 h-4 accent-[#1e4485] rounded cursor-pointer"
              />
              <span className="text-xs font-bold" style={{ color: T.textHeading }}>
                Ghi nhớ hội thoại (Memory)
              </span>
            </label>

            <div className="flex items-center gap-2">
              <span className="text-[11px] font-bold" style={{ color: T.textMuted }}>
                Trạng thái:
              </span>
              {canPublishGlobal ? (
                <button
                  type="button"
                  onClick={() => setStatus((s) => (s === 'PUBLISHED' ? 'DRAFT' : 'PUBLISHED'))}
                  className="px-2.5 py-1 rounded-lg text-[11px] font-bold border cursor-pointer"
                  style={{
                    backgroundColor: status === 'PUBLISHED' ? T.successBg : T.cardBg,
                    borderColor: status === 'PUBLISHED' ? '#b8e4cf' : T.cardBorder,
                    color: status === 'PUBLISHED' ? T.successDark : T.textSecondary,
                  }}
                >
                  {status === 'PUBLISHED' ? 'Đã xuất bản' : 'Bản nháp'}
                </button>
              ) : (
                <span
                  className="px-2.5 py-1 rounded-lg text-[11px] font-bold border"
                  style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
                >
                  Bản nháp cá nhân
                </span>
              )}
            </div>
          </div>

          {/* Tool Checklist */}
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <label className="text-[11.5px] font-bold" style={{ color: T.textHeading }}>
                Công cụ ({selectedTools.length}/{allTools.length}) *
              </label>
              <div className="flex items-center gap-1.5 text-[11px]">
                <button
                  type="button"
                  onClick={() => setSelectedTools(allTools.map((t) => t.id))}
                  className="px-2 py-0.5 rounded-md border font-semibold cursor-pointer"
                  style={{ borderColor: T.cardBorder, color: T.primary, backgroundColor: T.cardBg }}
                >
                  Chọn tất cả
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedTools([...READ_ONLY_TOOLS])}
                  className="px-2 py-0.5 rounded-md border font-semibold cursor-pointer"
                  style={{ borderColor: T.cardBorder, color: T.textSecondary, backgroundColor: T.cardBg }}
                >
                  Chỉ đọc
                </button>
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {allTools.map((t) => {
                const checked = selectedTools.includes(t.id)
                const isWrite = t.id === 'lead_create_propose'
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => toggleTool(t.id)}
                    className="text-left px-3 py-2 rounded-xl border text-[11.5px] font-semibold flex items-center justify-between gap-2 transition cursor-pointer"
                    style={{
                      backgroundColor: checked ? T.primaryLight : T.cardBg,
                      borderColor: checked ? '#93b4e8' : T.cardBorder,
                      color: checked ? T.primaryDark : T.textSecondary,
                    }}
                  >
                    <span className="truncate">{SHORT_TOOL_LABELS[t.id] || t.label}</span>
                    <span
                      className="text-[9.5px] font-bold px-1.5 py-0.5 rounded shrink-0"
                      style={{
                        backgroundColor: isWrite ? T.warningBg : checked ? T.cardBg : T.warmBg,
                        color: isWrite ? T.warning : checked ? T.primary : T.textMuted,
                      }}
                    >
                      {isWrite ? 'HITL' : checked ? 'Bật' : 'Tắt'}
                    </span>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Custom System Prompt */}
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-[11.5px] font-bold" style={{ color: T.textHeading }}>
                Hướng dẫn riêng (System Prompt)
              </label>
              <span className="text-[10px] inline-flex items-center gap-1" style={{ color: T.textMuted }}>
                <Shield className="w-3 h-3" /> Không vượt Điều 11 & RLS
              </span>
            </div>
            <textarea
              rows={3}
              value={systemPrompt}
              onChange={(e) => setSystemPrompt(e.target.value)}
              placeholder="VD: Trả lời ngắn gọn tối đa 5 ý, ưu tiên nêu rủi ro trước..."
              className="w-full px-3 py-2 rounded-xl border text-xs outline-none"
              style={{ backgroundColor: T.inputBg, borderColor: T.cardBorder, color: T.textHeading }}
            />
          </div>
        </div>

        {/* Footer */}
        <div
          className="px-5 py-3 flex items-center justify-end gap-2.5 shrink-0"
          style={{ backgroundColor: T.deepWarmBg, borderTop: `1px solid ${T.cardBorder}` }}
        >
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl border text-xs font-bold cursor-pointer"
            style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textSecondary }}
          >
            Hủy
          </button>
          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 rounded-xl text-xs font-bold text-white cursor-pointer hover:opacity-95 disabled:opacity-60"
            style={{ backgroundColor: T.primary }}
          >
            {saving ? 'Đang lưu...' : isEdit ? 'Lưu thay đổi' : 'Tạo Agent'}
          </button>
        </div>
      </form>
    </div>
  )
}

export default function AgentBuilderPage({ username, currentUser, onRunAgent, showToast }) {
  const [agents, setAgents] = useState([])
  const [meta, setMeta] = useState(null)
  const [loading, setLoading] = useState(true)
  const [modalAgent, setModalAgent] = useState(null) // null = closed, {} = create, {...} = edit
  const [confirmDelete, setConfirmDelete] = useState(null)

  const loadAgents = async () => {
    setLoading(true)
    try {
      const res = await api.listAgents(username)
      setAgents(res.agents || [])
      setMeta(res.meta || null)
    } catch (err) {
      showToast?.(err.message || 'Không thể tải danh sách Agent', 'error')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (username) loadAgents()
  }, [username])

  const handlePublishToggle = async (ag) => {
    const nextStatus = ag.status === 'PUBLISHED' ? 'DRAFT' : 'PUBLISHED'
    try {
      await api.publishAgent(ag.agent_id, nextStatus, username)
      showToast?.(
        nextStatus === 'PUBLISHED'
          ? `Đã xuất bản Agent "${ag.name}"`
          : `Đã chuyển Agent "${ag.name}" về Bản nháp`
      )
      loadAgents()
    } catch (err) {
      showToast?.(err.message, 'error')
    }
  }

  const handleClone = async (ag) => {
    try {
      const res = await api.cloneAgent(ag.agent_id, username)
      showToast?.(`Đã nhân bản thành "${res.agent?.name}"`)
      loadAgents()
    } catch (err) {
      showToast?.(err.message, 'error')
    }
  }

  const handleDelete = (ag) => {
    setConfirmDelete(ag)
  }

  const executeDelete = async () => {
    if (!confirmDelete) return
    const ag = confirmDelete
    setConfirmDelete(null)
    try {
      await api.deleteAgent(ag.agent_id, username)
      showToast?.(`Đã xóa Agent "${ag.name}"`)
      loadAgents()
    } catch (err) {
      showToast?.(err.message, 'error')
    }
  }

  return (
    <div className="space-y-4">
      {/* Top Action Bar */}
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div
          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border text-[11.5px]"
          style={{ backgroundColor: T.primaryLight, borderColor: '#b8cce8', color: T.primaryDark }}
        >
          <Info className="w-3.5 h-3.5 shrink-0" style={{ color: T.primary }} />
          <span>
            Agent chỉ <strong>thu hẹp</strong> quyền của bạn · Giữ nguyên RLS (<strong>{currentUser?.branch_id || 'ALL'}</strong>) & Điều 11
          </span>
        </div>

        <div className="flex items-center gap-2">
          <span
            className="text-[11px] font-bold px-2.5 py-1.5 rounded-xl"
            style={{ backgroundColor: T.warmBg, color: T.textSecondary }}
          >
            {agents.length} Agent
          </span>
          <button
            type="button"
            onClick={loadAgents}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-bold transition hover:opacity-90 cursor-pointer"
            style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textHeading }}
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Tải lại
          </button>
          <button
            type="button"
            onClick={() => setModalAgent({})}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold text-white shadow-xs transition hover:opacity-95 cursor-pointer"
            style={{ backgroundColor: T.primary }}
          >
            <Plus className="w-4 h-4" />
            Tạo Agent
          </button>
        </div>
      </div>

      {/* Agent Cards Grid */}
      {loading && agents.length === 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {[1, 2, 3].map((k) => (
            <div
              key={k}
              className="h-56 rounded-2xl border animate-pulse"
              style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
            />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {agents.map((ag) => {
            const isPublished = ag.status === 'PUBLISHED'
            return (
              <div
                key={ag.agent_id}
                className="rounded-2xl border p-4 flex flex-col justify-between gap-3.5 transition hover:shadow-md"
                style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
              >
                <div className="space-y-3">
                  {/* Card Header: Status Dot + Name + 4 Action Icons */}
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className="w-2 h-2 rounded-full shrink-0"
                        style={{ backgroundColor: isPublished ? T.success : T.textMuted }}
                      />
                      <h3
                        className="text-[14px] font-extrabold truncate"
                        style={{ color: T.textHeading }}
                        title={ag.name}
                      >
                        {ag.name}
                      </h3>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      <button
                        type="button"
                        onClick={() => onRunAgent?.(ag)}
                        title="Mở chat ngay với Agent này"
                        className="w-7 h-7 rounded-lg flex items-center justify-center transition hover:opacity-80 cursor-pointer"
                        style={{ backgroundColor: T.primaryLight, color: T.primary }}
                      >
                        <Play className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleClone(ag)}
                        title="Nhân bản Agent"
                        className="w-7 h-7 rounded-lg flex items-center justify-center transition hover:opacity-80 cursor-pointer"
                        style={{ backgroundColor: T.warmBg, color: T.textSecondary }}
                      >
                        <Copy className="w-3.5 h-3.5" />
                      </button>
                      {ag.can_edit && (
                        <button
                          type="button"
                          onClick={() => setModalAgent(ag)}
                          title="Chỉnh sửa Agent"
                          className="w-7 h-7 rounded-lg flex items-center justify-center transition hover:opacity-80 cursor-pointer"
                          style={{ backgroundColor: T.warmBg, color: T.textSecondary }}
                        >
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                      )}
                      {ag.can_delete && (
                        <button
                          type="button"
                          onClick={() => handleDelete(ag)}
                          title="Xóa Agent"
                          className="w-7 h-7 rounded-lg flex items-center justify-center transition hover:opacity-80 cursor-pointer"
                          style={{ backgroundColor: T.errorBg, color: T.errorDark }}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Description */}
                  <p className="text-[11.5px] leading-relaxed line-clamp-2" style={{ color: T.textSecondary }}>
                    {ag.description || 'AI Agent tùy chỉnh theo phạm vi công cụ và quy định VietABank.'}
                  </p>

                  {/* Assigned Tool Chips */}
                  <div className="flex flex-wrap gap-1.5">
                    {(ag.tool_badges || []).map((tb) => (
                      <span
                        key={tb.id}
                        className="text-[10.5px] font-semibold px-2 py-0.5 rounded-md border"
                        style={{
                          backgroundColor: T.primaryLight,
                          borderColor: '#c7daf7',
                          color: T.primaryDark,
                        }}
                      >
                        {SHORT_TOOL_LABELS[tb.id] || tb.label}
                      </span>
                    ))}
                  </div>

                  {/* Config Badges: Model · Memory · KB Scope */}
                  <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                    <span
                      className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-md font-mono"
                      style={{ backgroundColor: T.deepWarmBg, color: T.textHeading }}
                    >
                      <Cpu className="w-3 h-3" />
                      {ag.model_name}
                    </span>
                    <span
                      className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-md"
                      style={{
                        backgroundColor: ag.memory_enabled ? T.purpleBg : T.warmBg,
                        color: ag.memory_enabled ? T.purple : T.textMuted,
                      }}
                    >
                      <Brain className="w-3 h-3" />
                      {ag.memory_enabled ? 'Memory bật' : 'Memory tắt'}
                    </span>
                    <span
                      className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-md"
                      style={{ backgroundColor: T.successBg, color: T.successDark }}
                    >
                      <BookOpen className="w-3 h-3" />
                      {KB_SCOPE_LABELS[ag.kb_scope] || ag.kb_scope}
                    </span>
                  </div>
                </div>

                {/* Card Footer: Edit | Published Status | Publish Toggle */}
                <div
                  className="pt-3 flex items-center justify-between gap-2"
                  style={{ borderTop: `1px solid ${T.divider}` }}
                >
                  <div className="flex items-center gap-1.5">
                    {ag.can_edit ? (
                      <button
                        type="button"
                        onClick={() => setModalAgent(ag)}
                        className="px-2.5 py-1 rounded-lg border text-[11px] font-bold cursor-pointer hover:opacity-90"
                        style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder, color: T.textHeading }}
                      >
                        Sửa
                      </button>
                    ) : (
                      <span
                        className="inline-flex items-center gap-1 text-[10.5px] font-semibold"
                        style={{ color: T.textMuted }}
                      >
                        <Lock className="w-3 h-3" /> {ag.created_by}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    <span
                      className="inline-flex items-center gap-1 text-[10.5px] font-bold"
                      style={{ color: isPublished ? T.successDark : T.textMuted }}
                    >
                      {isPublished ? <CheckCircle2 className="w-3 h-3" /> : <Globe className="w-3 h-3" />}
                      {isPublished ? 'Đã xuất bản' : 'Bản nháp'}
                    </span>

                    {ag.can_edit && currentUser?.role_name === 'HO_ADMIN' && (
                      <button
                        type="button"
                        onClick={() => handlePublishToggle(ag)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border text-[11px] font-bold cursor-pointer transition hover:opacity-90"
                        style={{
                          backgroundColor: isPublished ? T.warmBg : T.primaryLight,
                          borderColor: isPublished ? T.cardBorder : '#93b4e8',
                          color: isPublished ? T.textSecondary : T.primaryDark,
                        }}
                      >
                        <UploadCloud className="w-3 h-3" />
                        {isPublished ? 'Gỡ xuất bản' : 'Xuất bản'}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}

      {/* Create / Edit Modal */}
      {modalAgent !== null && (
        <AgentFormModal
          initial={modalAgent.agent_id ? modalAgent : null}
          meta={meta}
          username={username}
          canPublishGlobal={currentUser?.role_name === 'HO_ADMIN'}
          onClose={() => setModalAgent(null)}
          onSaved={loadAgents}
          showToast={showToast}
        />
      )}

      <ConfirmModal
        open={Boolean(confirmDelete)}
        title="Xóa AI Agent"
        message={confirmDelete ? `Bạn có chắc chắn muốn xóa Agent "${confirmDelete.name}" khỏi hệ thống không?` : ''}
        confirmLabel="Xóa Agent"
        danger
        onCancel={() => setConfirmDelete(null)}
        onConfirm={executeDelete}
      />
    </div>
  )
}
