import "../components/agent-workspace.css";
import { Search, Bot, Target, MessageSquare, ChevronDown } from "lucide-react";
import React, { useEffect, useState } from "react";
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
} from "lucide-react";
import { api } from "../lib/api";
import { plainAgentText } from "../lib/format";
import VabSelect from "../components/VabSelect";
import { Modal } from "../components/OverlayPrimitives";
import { EmptyState, ErrorState, TableSkeleton } from "../components/StatePrimitives";
import { ConfirmModal, T } from "../lib/theme";

const READ_ONLY_TOOLS = [
  "customer_profile_search",
  "holdings_and_cards_lookup",
  "interaction_history_lookup",
  "policy_rag_search",
];

const SHORT_TOOL_LABELS = {
  customer_profile_search: "Hồ sơ 360",
  holdings_and_cards_lookup: "Tiền gửi & Thẻ",
  interaction_history_lookup: "Tương tác & Sự cố",
  nbo_nba_recommend: "Gợi ý NBO",
  portfolio_analytics_query: "Thống kê danh mục",
  policy_rag_search: "Quy định PDF",
  lead_create_propose: "Tạo Lead",
};

const KB_SCOPE_LABELS = {
  ALL: "Toàn bộ PDF",
  CARD_CREDIT: "Thẻ & Tín dụng",
  DEPOSIT_LOAN: "Tiền gửi & Vay",
  CSKH_COMPLIANCE: "CSKH & Tuân thủ",
};

function AgentFormModal({
  initial,
  meta,
  username,
  canPublishGlobal = false,
  onOpenGateway,
  onClose,
  onSaved,
  showToast,
}) {
  const isEdit = Boolean(initial?.agent_id);
  const allTools = meta?.tools || [];
  const kbScopes = meta?.kb_scopes || [
    { id: "ALL", label: "Toàn bộ kho tri thức" },
  ];

  const [name, setName] = useState(initial?.name || "");
  const [shortName, setShortName] = useState(initial?.short_name || "");
  const [description, setDescription] = useState(initial?.description || "");
  const [badge, setBadge] = useState(initial?.badge || "Tùy chỉnh");
  const [kbScope, setKbScope] = useState(initial?.kb_scope || "ALL");
  const [memoryEnabled, setMemoryEnabled] = useState(
    initial?.memory_enabled ?? true,
  );
  const [selectedTools, setSelectedTools] = useState(
    initial?.tools?.length
      ? [...initial.tools]
      : ["customer_profile_search", "policy_rag_search"],
  );
  const [systemPrompt, setSystemPrompt] = useState(
    initial?.system_prompt || "",
  );
  const [rpm, setRpm] = useState(initial?.rpm || 30);
  const [status, setStatus] = useState(initial?.status || "DRAFT");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "Escape") onClose?.();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const toggleTool = (tid) => {
    setSelectedTools((prev) =>
      prev.includes(tid) ? prev.filter((x) => x !== tid) : [...prev, tid],
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (name.trim().length < 2) {
      showToast?.("Tên Agent phải có ít nhất 2 ký tự", "error");
      return;
    }
    if (selectedTools.length === 0) {
      showToast?.("Vui lòng chọn ít nhất 1 công cụ cho Agent", "error");
      return;
    }
    setSaving(true);
    try {
      const payload = {
        username,
        name: name.trim(),
        short_name: shortName.trim() || name.trim().slice(0, 26),
        description: description.trim(),
        badge: badge.trim() || "Tùy chỉnh",
        system_prompt: systemPrompt.trim(),
        tools: selectedTools,
        model_name: "",
        memory_enabled: memoryEnabled,
        kb_scope: kbScope,
        status,
        rpm,
        version: initial?.version,
      };
      if (isEdit) {
        await api.updateAgent(initial.agent_id, payload);
        showToast?.(`Đã cập nhật Agent "${payload.name}"`);
      } else {
        await api.createAgent(payload);
        showToast?.(`Đã tạo Agent "${payload.name}"`);
      }
      onSaved?.();
      onClose?.();
    } catch (err) {
      showToast?.(err.message || "Không thể lưu Agent", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={null}
      ariaLabel={isEdit ? `Chỉnh sửa · ${initial.name}` : "Tạo Agent mới"}
      maxWidthClass="max-w-2xl"
      contentClassName="flex-1 flex flex-col min-h-0 overflow-hidden"
    >
      <form
        onSubmit={handleSubmit}
        className="flex flex-col max-h-[90vh] overflow-hidden"
      >
        {/* Header */}
        <div
          className="px-5 py-4 flex items-center justify-between gap-3 shrink-0"
          style={{
            backgroundColor: T.deepWarmBg,
            borderBottom: `1px solid ${T.cardBorder}`,
          }}
        >
          <div className="flex items-center gap-2.5">
            <span
              className="w-8 h-8 rounded-xl flex items-center justify-center text-white"
              style={{ backgroundColor: T.primary }}
            >
              <Sparkles className="w-4 h-4" />
            </span>
            <h3
              className="text-[15px] font-extrabold"
              style={{ color: T.textHeading }}
            >
              {isEdit ? `Chỉnh sửa · ${initial.name}` : "Tạo Agent mới"}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng hộp thoại"
            className="w-8 h-8 rounded-xl border flex items-center justify-center cursor-pointer hover:opacity-80"
            style={{
              backgroundColor: T.cardBg,
              borderColor: T.cardBorder,
              color: T.textSecondary,
            }}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable Form Body */}
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label
                className="block text-xs font-bold mb-1"
                style={{ color: T.textHeading }}
              >
                Tên Agent *
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="VD: Trợ lý Thẩm định & Tín dụng"
                className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none"
                style={{
                  backgroundColor: T.inputBg,
                  borderColor: T.cardBorder,
                  color: T.textHeading,
                }}
              />
            </div>
            <div className="min-w-0">
              <label
                className="block text-xs font-bold mb-1"
                style={{ color: T.textHeading }}
              >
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

          <div>
            <label
              className="block text-xs font-bold mb-1"
              style={{ color: T.textHeading }}
            >
              Mô tả
            </label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Mô tả ngắn nhiệm vụ của Agent..."
              className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none resize-none"
              style={{
                backgroundColor: T.inputBg,
                borderColor: T.cardBorder,
                color: T.textHeading,
              }}
            />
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
              <span
                className="text-xs font-bold"
                style={{ color: T.textHeading }}
              >
                Ghi nhớ hội thoại
              </span>
            </label>

            <div className="flex items-center gap-2">
              <span
                className="text-xs font-bold"
                style={{ color: T.textMuted }}
              >
                Trạng thái:
              </span>
              {canPublishGlobal ? (
                <button
                  type="button"
                  onClick={() =>
                    setStatus((s) =>
                      s === "PUBLISHED" ? "DRAFT" : "PUBLISHED",
                    )
                  }
                  className="px-2.5 py-1 rounded-lg text-xs font-bold border cursor-pointer"
                  style={{
                    backgroundColor:
                      status === "PUBLISHED" ? T.successBg : T.cardBg,
                    borderColor:
                      status === "PUBLISHED" ? "#b8e4cf" : T.cardBorder,
                    color:
                      status === "PUBLISHED" ? T.successDark : T.textSecondary,
                  }}
                >
                  {status === "PUBLISHED" ? "Đã xuất bản" : "Bản nháp"}
                </button>
              ) : (
                <span
                  className="px-2.5 py-1 rounded-lg text-xs font-bold border"
                  style={{
                    backgroundColor: T.cardBg,
                    borderColor: T.cardBorder,
                    color: T.textSecondary,
                  }}
                >
                  Bản nháp cá nhân
                </span>
              )}
            </div>
          </div>

          {/* Tool Checklist */}
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <label
                className="text-xs font-bold"
                style={{ color: T.textHeading }}
              >
                Công cụ ({selectedTools.length}/{allTools.length}) *
              </label>
              <div className="flex items-center gap-1.5 text-xs">
                <button
                  type="button"
                  onClick={() =>
                    setSelectedTools(
                      allTools.filter((t) => !t.paused).map((t) => t.id),
                    )
                  }
                  className="px-2 py-0.5 rounded-md border font-semibold cursor-pointer"
                  style={{
                    borderColor: T.cardBorder,
                    color: T.primary,
                    backgroundColor: T.cardBg,
                  }}
                >
                  Chọn tất cả
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedTools([...READ_ONLY_TOOLS])}
                  className="px-2 py-0.5 rounded-md border font-semibold cursor-pointer"
                  style={{
                    borderColor: T.cardBorder,
                    color: T.textSecondary,
                    backgroundColor: T.cardBg,
                  }}
                >
                  Chỉ đọc
                </button>
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {allTools.map((t) => {
                const checked = selectedTools.includes(t.id);
                const isWrite = t.id === "lead_create_propose";
                return (
                  <button
                    key={t.id}
                    type="button"
                    disabled={t.paused && !checked}
                    onClick={() => toggleTool(t.id)}
                    className="text-left px-3 py-2 rounded-xl border text-xs font-semibold flex items-center justify-between gap-2 transition cursor-pointer"
                    style={{
                      backgroundColor: checked ? T.primaryLight : T.cardBg,
                      borderColor: checked ? "#93b4e8" : T.cardBorder,
                      color: checked ? T.primaryDark : T.textSecondary,
                    }}
                  >
                    <span className="truncate">
                      {SHORT_TOOL_LABELS[t.id] || t.label}
                    </span>
                    <span
                      className="text-xs font-bold px-1.5 py-0.5 rounded shrink-0"
                      style={{
                        backgroundColor: isWrite
                          ? T.warningBg
                          : checked
                            ? T.cardBg
                            : T.warmBg,
                        color: isWrite
                          ? T.warning
                          : checked
                            ? T.primary
                            : T.textMuted,
                      }}
                    >
                      {t.paused
                        ? "Tạm dừng"
                        : isWrite
                          ? "Cần xác nhận"
                          : checked
                            ? "Bật"
                            : "Tắt"}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <details className="text-xs"><summary className="cursor-pointer font-semibold mb-2">Nâng cao</summary>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label
                className="block text-xs font-bold mb-1"
                style={{ color: T.textHeading }}
              >
                Tên ngắn
              </label>
              <input
                type="text"
                value={shortName}
                onChange={(e) => setShortName(e.target.value)}
                placeholder="VD: Thẩm định & Tín dụng"
                className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none"
                style={{
                  backgroundColor: T.inputBg,
                  borderColor: T.cardBorder,
                  color: T.textHeading,
                }}
              />
            </div>
            <div className="min-w-0">
              <label
                className="block text-xs font-bold mb-1"
                style={{ color: T.textHeading }}
              >
                Điều phối mô hình
              </label>
              <div
                className="rounded-xl border px-3 py-2 text-xs flex items-center justify-between gap-2"
                style={{
                  backgroundColor: T.warmBg,
                  borderColor: T.cardBorder,
                  color: T.textSecondary,
                }}
              >
                <span>Theo chính sách AI Gateway</span>
                {canPublishGlobal && onOpenGateway && (
                  <button
                    type="button"
                    className="font-bold hover:underline cursor-pointer shrink-0"
                    style={{ color: T.primary }}
                    onClick={() => {
                      onClose?.();
                      onOpenGateway();
                    }}
                  >
                    Cấu hình →
                  </button>
                )}
              </div>
            </div>
            <div>
              <label
                className="block text-xs font-bold mb-1"
                style={{ color: T.textHeading }}
              >
                Nhãn phân loại
              </label>
              <input
                type="text"
                value={badge}
                onChange={(e) => setBadge(e.target.value)}
                placeholder="VD: Nghiệp vụ, CSKH, Tùy chỉnh"
                className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none"
                style={{
                  backgroundColor: T.inputBg,
                  borderColor: T.cardBorder,
                  color: T.textHeading,
                }}
              />
            </div>
            <div>
              <label
                className="block text-xs font-bold mb-1"
                style={{ color: T.textHeading }}
              >
                Số yêu cầu tối đa mỗi phút
              </label>
              <input
                type="number"
                min="1"
                max="300"
                value={rpm}
                onChange={(e) => setRpm(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none tabular-nums"
                style={{
                  backgroundColor: T.inputBg,
                  borderColor: T.cardBorder,
                  color: T.textHeading,
                }}
              />
            </div>
          </div>

          </details>
          {/* Custom System Prompt */}
          <div>
            <div className="flex items-center justify-between mb-1">
              <label
                className="text-xs font-bold"
                style={{ color: T.textHeading }}
              >
                Hướng dẫn riêng
              </label>
              <span
                className="text-xs inline-flex items-center gap-1"
                style={{ color: T.textMuted }}
              >
                <Shield className="w-3 h-3" /> Không vượt được quy định chặn bán và phạm vi chi nhánh
              </span>
            </div>
            <textarea
              rows={3}
              value={systemPrompt}
              onChange={(e) => setSystemPrompt(e.target.value)}
              placeholder="VD: Trả lời ngắn gọn tối đa 5 ý, ưu tiên nêu rủi ro trước..."
              className="w-full px-3 py-2 rounded-xl border text-[13px] outline-none"
              style={{
                backgroundColor: T.inputBg,
                borderColor: T.cardBorder,
                color: T.textHeading,
              }}
            />
          </div>
        </div>

        {/* Footer */}
        <div
          className="px-5 py-3 flex items-center justify-end gap-2.5 shrink-0"
          style={{
            backgroundColor: T.deepWarmBg,
            borderTop: `1px solid ${T.cardBorder}`,
          }}
        >
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl border text-xs font-bold cursor-pointer"
            style={{
              backgroundColor: T.cardBg,
              borderColor: T.cardBorder,
              color: T.textSecondary,
            }}
          >
            Hủy
          </button>
          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 rounded-xl text-xs font-bold text-white cursor-pointer hover:opacity-95 disabled:opacity-60"
            style={{ backgroundColor: T.primary }}
          >
            {saving ? "Đang lưu..." : isEdit ? "Lưu thay đổi" : "Tạo Agent"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export default function AgentBuilderPage({
  username,
  currentUser,
  onRunAgent,
  onOpenGateway,
  showToast,
}) {
  const [query, setQuery] = useState("");
  const [agents, setAgents] = useState([]);
  const visibleAgents = agents.filter((a) =>
    [
      a.name,
      a.agent_id,
      a.kb_scope_label,
      a.description,
      ...a.tools,
      ...(a.tool_badges || []).map((x) => x.label),
    ]
      .join(" ")
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(null);
  const [modalAgent, setModalAgent] = useState(null); // null = closed, {} = create, {...} = edit
  const [confirmDelete, setConfirmDelete] = useState(null);

  const loadAgents = async () => {
    setLoading(true);
    try {
      const res = await api.listAgents(username);
      setAgents(res.agents || []);
      setMeta(res.meta || null);
      setLoadError(null);
    } catch (err) {
      setLoadError(err.message || "Không thể tải danh sách Agent");
      showToast?.(err.message || "Không thể tải danh sách Agent", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (username) loadAgents();
  }, [username]);

  const handlePublishToggle = async (ag) => {
    const nextStatus = ag.status === "PUBLISHED" ? "DRAFT" : "PUBLISHED";
    try {
      await api.publishAgent(ag.agent_id, nextStatus, username);
      showToast?.(
        nextStatus === "PUBLISHED"
          ? `Đã xuất bản Agent "${ag.name}"`
          : `Đã chuyển Agent "${ag.name}" về Bản nháp`,
      );
      loadAgents();
    } catch (err) {
      showToast?.(err.message, "error");
    }
  };

  const handleClone = async (ag) => {
    try {
      const res = await api.cloneAgent(ag.agent_id, username);
      showToast?.(`Đã nhân bản thành "${res.agent?.name}"`);
      loadAgents();
    } catch (err) {
      showToast?.(err.message, "error");
    }
  };

  const handleDelete = (ag) => {
    setConfirmDelete(ag);
  };

  const executeDelete = async () => {
    if (!confirmDelete) return;
    const ag = confirmDelete;
    setConfirmDelete(null);
    try {
      await api.deleteAgent(ag.agent_id, username);
      showToast?.(`Đã xóa Agent "${ag.name}"`);
      loadAgents();
    } catch (err) {
      showToast?.(err.message, "error");
    }
  };

  const [filter, setFilter] = useState(0);
  const [expanded, expand] = useState(null);
  const groups = [
    ["Tất cả", () => true],
    ["Đã xuất bản", (a) => a.status === "PUBLISHED"],
    ["Bản nháp", (a) => a.status === "DRAFT"],
    ["Hệ thống", (a) => a.is_system],
    ["Của tôi", (a) => !a.is_system && a.created_by === username],
  ];
  const list = visibleAgents.filter(groups[filter][1]);
  const getVisual = (a) => {
    const id = String(a.agent_id || "").toLowerCase();
    const nm = String(a.name || "").toLowerCase();
    if (id === "general_rm" || nm.includes("tổng hợp")) {
      return { bg: T.primaryLight, border: "rgba(30,68,133,0.18)", fg: T.primary, Icon: Sparkles };
    }
    if (id.includes("nbo") || id.includes("credit") || nm.includes("tín dụng")) {
      return { bg: T.warmBg, border: T.cardBorder, fg: T.textHeading, Icon: Target };
    }
    if (id.includes("cskh") || id.includes("support") || id.includes("service") || nm.includes("sự cố")) {
      return { bg: T.warmBg, border: T.cardBorder, fg: T.textHeading, Icon: Shield };
    }
    if (id === "work_guide" || nm.includes("hướng dẫn")) {
      return { bg: T.warmBg, border: T.cardBorder, fg: T.textHeading, Icon: BookOpen };
    }
    return { bg: T.warmBg, border: T.cardBorder, fg: T.primary, Icon: Bot };
  };
  const fmtUpdated = (raw) => {
    if (!raw) return "—";
    const ts = Date.parse(raw);
    return Number.isFinite(ts) ? new Date(ts).toLocaleString("vi-VN") : String(raw);
  };
  return (
    <div className="vab-ah-wrap fade-up">
      <div className="vab-ah-toolbar">
        <div className="vab-ah-left">
          <div className="vab-ah-search">
            <Search
              className="absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              size={15}
              style={{ color: T.textMuted }}
            />
            <input
              type="search"
              aria-label="Tìm kiếm Agent"
              value={query}
              placeholder="Tìm tên, mã Agent, công cụ..."
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div className="vab-ah-tabs" role="tablist">
            {groups.map(([title, match], i) => (
              <button
                key={title}
                type="button"
                role="tab"
                className={"vab-ah-tab " + (filter === i ? "is-active" : "")}
                aria-selected={filter === i}
                aria-pressed={filter === i}
                onClick={() => setFilter(i)}
              >
                {title}
                <span className="vab-ah-tab-cnt">
                  {visibleAgents.filter(match).length}
                </span>
              </button>
            ))}
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            className="vab-ah-ghost-btn"
            onClick={loadAgents}
            aria-label="Tải lại"
          >
            <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
            <span>Tải lại</span>
          </button>
          <button
            type="button"
            className="vab-ah-chat-btn"
            onClick={() => setModalAgent({})}
          >
            <Plus size={16} />
            Tạo Agent
          </button>
        </div>
      </div>
      {loading && !agents.length ? (
        <div className="vab-ah-grid" role="status" aria-label="Đang tải danh sách trợ lý">
          {[1, 2, 3, 4].map((k) => (
            <div
              key={k}
              className="h-60 rounded-2xl border p-5 space-y-3"
              style={{ backgroundColor: T.cardBg, borderColor: T.cardBorder }}
            >
              <div className="vab-skeleton h-5 w-48" />
              <div className="vab-skeleton h-3.5 w-full" />
              <div className="vab-skeleton h-14 w-full rounded-xl" />
              <div className="vab-skeleton h-9 w-32 mt-2" />
            </div>
          ))}
        </div>
      ) : loadError && !agents.length ? (
        <ErrorState title="Không tải được danh sách trợ lý" message={loadError} onRetry={loadAgents} />
      ) : !list.length ? (
        <EmptyState
          icon={Cpu}
          title="Không tìm thấy trợ lý phù hợp"
          description="Thử thay đổi từ khóa tìm kiếm hoặc chuyển bộ lọc trạng thái."
          actionLabel="Xóa bộ lọc"
          onAction={() => {
            setFilter(0);
            setQuery("");
          }}
        />
      ) : (
        <div className="vab-ah-grid">
          {list.map((a) => {
            const id = a.agent_id,
              open = expanded === id,
              published = a.status === "PUBLISHED",
              missing = a.paused_tools || [],
              paused = !!a.tools.length && missing.length >= a.tools.length;
            const { bg, border, fg, Icon: Avatar } = getVisual(a);
            const tools =
              a.tool_badges || a.tools.map((tid) => ({ id: tid, label: tid }));
            const originLabel = a.is_system
              ? "Trợ lý hệ thống"
              : a.created_by === username
                ? "Của tôi"
                : "Chia sẻ nội bộ";
            return (
              <article
                key={id}
                className={"vab-ah-card " + (open ? "is-open" : "")}
              >
                <div className="vab-ah-head">
                  <div className="vab-ah-ident">
                    <span
                      className="vab-ah-avatar"
                      style={{
                        backgroundColor: bg,
                        borderColor: border,
                        color: fg,
                      }}
                    >
                      <Avatar size={20} />
                    </span>
                    <div className="vab-ah-title-wrap">
                      <div className="vab-ah-title-row">
                        <h2 className="vab-ah-title">{a.name}</h2>
                        {a.badge && <span className="vab-ah-rolepill">{a.badge}</span>}
                      </div>
                      <div className="vab-ah-origin">
                        <span>{originLabel}</span>
                        <span>·</span>
                        <span>{tools.length} công cụ</span>
                      </div>
                    </div>
                  </div>
                  <span
                    className={
                      "vab-ah-status " +
                      (published && !paused ? "pub" : "draft")
                    }
                  >
                    <span
                      className="w-1.5 h-1.5 rounded-full"
                      style={{
                        backgroundColor: paused
                          ? T.warning
                          : published
                            ? T.success
                            : T.textMuted,
                      }}
                    />
                    {paused
                      ? "Tạm dừng"
                      : published
                        ? "Đã xuất bản"
                        : "Bản nháp"}
                  </span>
                </div>
                <p className={`vab-ah-desc ${open ? "" : "line-clamp-2"}`}>
                  {plainAgentText(a.description || a.short_name || "Trợ lý tùy chỉnh theo nghiệp vụ.")}
                </p>
                {!!missing.length && (
                  <p className="text-xs font-semibold px-3 py-1.5 rounded-lg" style={{ backgroundColor: T.warningBg, color: T.warningDark }}>
                    Công cụ chưa dùng được: {missing.map((id) => tools.find((t) => t.id === id)?.label || id).join(", ")}
                  </p>
                )}
                <div className="vab-ah-meta-strip">
                  <div className="vab-ah-cap-row">
                    <span className="vab-ah-cap-item">
                      <BookOpen size={14} style={{ color: T.textMuted }} />
                      {KB_SCOPE_LABELS[a.kb_scope] || a.kb_scope_label || "Toàn kho"}
                    </span>
                    <span className="vab-ah-cap-item">
                      <Brain size={14} style={{ color: T.textMuted }} />
                      {a.memory_enabled ? "Lưu ngữ cảnh" : "Không lưu ngữ cảnh"}
                    </span>
                  </div>
                  <div className="vab-ah-tools-row">
                    {tools.slice(0, open ? tools.length : 3).map((t) => (
                      <span className="vab-ah-toolchip" key={t.id} title={t.id}>
                        {SHORT_TOOL_LABELS[t.id] || t.label}
                      </span>
                    ))}
                    {!open && tools.length > 3 && (
                      <button
                        type="button"
                        className="vab-ah-toolmore cursor-pointer"
                        onClick={() => expand(id)}
                      >
                        +{tools.length - 3} công cụ
                      </button>
                    )}
                  </div>
                </div>
                <div className="vab-ah-foot">
                  <button
                    type="button"
                    className="vab-ah-chat-btn"
                    disabled={
                      paused || (!published && a.created_by !== username)
                    }
                    onClick={() => onRunAgent(a)}
                  >
                    <MessageSquare size={15} />
                    {published
                      ? "Trò chuyện"
                      : a.created_by === username
                        ? "Chạy thử"
                        : "Chỉ tác giả"}
                  </button>
                  <div className="vab-ah-foot-right">
                    <button
                      type="button"
                      className="vab-ah-ghost-btn"
                      onClick={() => handleClone(a)}
                      title="Nhân bản trợ lý này"
                    >
                      <Copy size={14} />
                      <span className="hidden sm:inline">Nhân bản</span>
                    </button>
                    {a.can_edit && (
                      <button
                        type="button"
                        className="vab-ah-ghost-btn"
                        onClick={() => setModalAgent(a)}
                        title="Chỉnh sửa cấu hình trợ lý"
                      >
                        <Pencil size={14} />
                        <span className="hidden sm:inline">Sửa</span>
                      </button>
                    )}
                    <button
                      type="button"
                      className={`vab-ah-ghost-btn ${open ? "is-active" : ""}`}
                      aria-expanded={open}
                      onClick={() => expand(open ? null : id)}
                    >
                      {open ? "Thu gọn" : "Hạn mức"}
                      <ChevronDown
                        className={`transition-transform ${open ? "rotate-180" : ""}`}
                        size={14}
                      />
                    </button>
                  </div>
                </div>
                {open && (
                  <div className="vab-ah-detail text-xs">
                    <div className="vab-ah-quota-box space-y-1.5">
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <b style={{ color: T.textSecondary }}>Hạn mức & phạm vi</b>
                        {currentUser?.role_name === "HO_ADMIN" && onOpenGateway ? (
                          <button
                            type="button"
                            className="text-xs font-bold cursor-pointer hover:underline"
                            style={{ color: T.primary }}
                            onClick={onOpenGateway}
                          >
                            Quản lý hạn mức (AI Gateway) →
                          </button>
                        ) : (
                          <span className="text-[11px]" style={{ color: T.textMuted }}>
                            Áp dụng theo AI Gateway
                          </span>
                        )}
                      </div>
                      <div className="flex flex-wrap gap-x-3 gap-y-1" style={{ color: T.textSecondary }}>
                        <span>
                          <strong style={{ color: T.textHeading }}>{a.rpm || 30}</strong> yêu cầu / phút
                        </span>
                        <span>·</span>
                        <span>{a.kb_scope_label || KB_SCOPE_LABELS[a.kb_scope] || "Toàn kho"}</span>
                        <span>·</span>
                        <span>Cập nhật {fmtUpdated(a.updated_at)}</span>
                      </div>
                    </div>
                    <div className="vab-ah-mgmt">
                      <span className="text-[11.5px] font-mono" style={{ color: T.textMuted }}>
                        ID: {a.agent_id}
                      </span>
                      <div className="flex items-center gap-2 flex-wrap">
                        {a.agent_id !== "general_rm" &&
                          a.can_edit &&
                          currentUser?.role_name === "HO_ADMIN" && (
                            <button
                              type="button"
                              className="vab-ah-ghost-btn"
                              disabled={!!missing.length && !published}
                              onClick={() => handlePublishToggle(a)}
                            >
                              <UploadCloud size={14} />
                              {published ? "Gỡ xuất bản" : "Xuất bản"}
                            </button>
                          )}
                        {a.can_delete && (
                          <button
                            type="button"
                            className="vab-ah-ghost-btn"
                            style={{
                              color: T.errorDark,
                              borderColor: "rgba(236,34,39,0.28)",
                            }}
                            onClick={() => handleDelete(a)}
                          >
                            <Trash2 size={14} />
                            Xóa Agent
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}

      {/* Create / Edit Modal */}
      {modalAgent !== null && (
        <AgentFormModal
          initial={modalAgent.agent_id ? modalAgent : null}
          meta={meta}
          username={username}
          canPublishGlobal={currentUser?.role_name === "HO_ADMIN"}
          onOpenGateway={onOpenGateway}
          onClose={() => setModalAgent(null)}
          onSaved={loadAgents}
          showToast={showToast}
        />
      )}

      <ConfirmModal
        open={Boolean(confirmDelete)}
        title="Xóa AI Agent"
        message={
          confirmDelete
            ? `Bạn có chắc chắn muốn xóa Agent "${confirmDelete.name}" khỏi hệ thống không?`
            : ""
        }
        confirmLabel="Xóa Agent"
        danger
        onCancel={() => setConfirmDelete(null)}
        onConfirm={executeDelete}
      />
    </div>
  );
}
