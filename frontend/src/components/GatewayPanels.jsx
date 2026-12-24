import React, { useMemo, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  ChevronDown,
  ChevronRight,
  Lock,
  Plug,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";
import { useResource } from "./Operations";
import { Modal } from "./OverlayPrimitives";
import { req } from "../lib/api";

export const PII_RULES = [
  { id: "cccd", label: "Số CCCD / CMND", token: "[CCCD]", regex: /\b\d{9,12}\b/g },
  { id: "phone", label: "Số điện thoại", token: "[SĐT]", regex: /\b0\d{9,10}\b/g },
  { id: "email", label: "Địa chỉ Email", token: "[EMAIL]", regex: /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi },
  { id: "acct", label: "Số tài khoản ngân hàng", token: "[STK]", regex: /\b\d{13,16}\b/g },
  {
    id: "name",
    label: "Họ tên khách hàng",
    token: "[HỌ TÊN]",
    regex:
      /\b(?:Nguyễn|Trần|Lê|Phạm|Hoàng|Phan|Vũ|Đặng|Bùi|Đỗ|Hồ|Ngô|Dương|Lý)\s+[A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){1,3}\b/g,
  },
];

export function maskPiiText(text, enabledFlags) {
  let out = String(text || "");
  const order = [2, 3, 1, 0, 4];
  for (const idx of order) {
    if (enabledFlags[idx]) {
      out = out.replace(PII_RULES[idx].regex, PII_RULES[idx].token);
    }
  }
  return out;
}

export function gwTerms(raw) {
  return String(raw || "")
    .split(/[\n,]+/)
    .map((x) => x.trim())
    .filter(Boolean);
}

export function gwMatchTerm(text, raw) {
  const lower = String(text || "").toLowerCase();
  return gwTerms(raw).find((t) => lower.includes(t.toLowerCase())) || null;
}

const getHost = (url) => {
  try {
    return new URL(url).host;
  } catch {
    return url || "—";
  }
};

export function providerBadge(p) {
  const activeModels = (p.models || []).filter((m) => m.enabled !== false).length;
  if (!p.supported_driver) return { cls: "muted", label: "Chưa kết nối" };
  if (!p.key_configured) return { cls: "warn", label: "Thiếu API Key" };
  if (!p.enabled) return { cls: "muted", label: "Tạm tắt" };
  if (p.down) return { cls: "err", label: "Mô phỏng 503" };
  if (activeModels === 0) return { cls: "warn", label: "Chưa có mô hình" };
  return { cls: "ok", label: "Sẵn sàng" };
}

export function GwProvidersPanel({
  hub,
  setHub,
  onGoApps,
  onSave,
  onSaveDirect,
  onUndo,
  onReload,
  dirty,
  sectionDirty,
  dirtyTabs = [],
  busy,
  showToast,
}) {
  const [openIds, setOpenIds] = useState({});
  const [cfgOpen, setCfgOpen] = useState({});
  const [revealKey, setRevealKey] = useState({});
  const [keyDrafts, setKeyDrafts] = useState({});
  const [savingKeyId, setSavingKeyId] = useState(null);
  const [testingId, setTestingId] = useState(null);
  const [syncingId, setSyncingId] = useState(null);
  const [discovered, setDiscovered] = useState(null);
  const [discQuery, setDiscQuery] = useState("");
  const [discFreeOnly, setDiscFreeOnly] = useState(false);
  const [addModelFor, setAddModelFor] = useState(null);
  const [newMod, setNewMod] = useState({
    display: "",
    code: "",
    caps: "Văn bản, OpenAI API",
  });

  const providers = hub.providers || [];
  const connectedProvs = providers.filter(
    (p) => p.connected && p.enabled && !p.down && (p.models || []).some((m) => m.enabled !== false),
  ).length;
  const approvedModels = providers.reduce(
    (s, p) => s + (p.connected && p.enabled ? (p.models || []).filter((m) => m.enabled !== false).length : 0),
    0,
  );
  const onPremCount = providers.filter((p) => p.hosting === "On-Premise").length;
  const hasPendingKeys = Object.values(keyDrafts).some((v) => String(v || "").trim());

  const updateProvider = (id, fn) => {
    setHub({
      ...hub,
      providers: providers.map((p) => {
        if (p.id !== id) return p;
        const cp = { ...p, allowedData: { ...p.allowedData }, models: [...(p.models || [])] };
        fn(cp);
        return cp;
      }),
    });
  };

  const addProvider = () => {
    const id = "prov-" + Date.now();
    const existingCount = providers.filter((p) => p.driver === "openai" && p.hosting === "Cloud").length;
    const defaultName =
      existingCount > 0 ? `Kết nối OpenAI-Compatible #${existingCount + 1}` : "OpenRouter / OpenAI Compatible";
    const item = {
      id,
      name: defaultName,
      driver: "openai",
      hosting: "Cloud",
      endpoint: "https://openrouter.ai/api/v1",
      key: "CUSTOM_AI_KEY",
      enabled: true,
      down: false,
      supported_driver: true,
      key_configured: false,
      key_source: "NONE",
      key_masked: "",
      connected: false,
      price: 0.0,
      ms: 350,
      lastChecked: null,
      lastOk: null,
      lastMessage: "",
      allowedData: { public_kb: true, masked_c360: true, confidential_pii: false },
      models: [],
    };
    setHub({ ...hub, providers: [...providers, item] });
    setOpenIds((prev) => ({ ...prev, [id]: true }));
    setCfgOpen((prev) => ({ ...prev, [id]: true }));
    showToast?.("Đã mở một kết nối nháp, chưa lưu. Dán API Key rồi bấm Lưu API Key.");
  };

  const persistPendingKeys = async (targetProviderId = null) => {
    const entries = Object.entries(keyDrafts).filter(
      ([pid, val]) => (!targetProviderId || pid === targetProviderId) && String(val || "").trim(),
    );
    for (const [pid, val] of entries) {
      await req(`/gateway/providers/${encodeURIComponent(pid)}/key`, {
        method: "PUT",
        body: JSON.stringify({ api_key: String(val).trim() }),
      });
      setKeyDrafts((prev) => ({ ...prev, [pid]: "" }));
    }
    return entries.length > 0;
  };

  const saveAllWithKeys = async () => {
    try {
      const savedAnyKey = await persistPendingKeys();
      const saveFn = onSaveDirect || onSave;
      const ok = await saveFn?.();
      if (savedAnyKey && !dirty) {
        showToast?.("Đã lưu API Key.");
        onReload?.();
      }
      return ok;
    } catch (err) {
      showToast?.(err.message || "Không thể lưu cấu hình / API Key", "error");
      return false;
    }
  };

  const ensureProviderSynced = async (p) => {
    if (dirty) {
      const saveFn = onSaveDirect || onSave;
      const ok = await saveFn?.();
      if (ok === false) return false;
    }
    const hadKey = await persistPendingKeys(p.id);
    if (hadKey) {
      onReload?.();
    }
    return true;
  };

  const commitProviderKey = async (p, rawKey) => {
    setSavingKeyId(p.id);
    try {
      if (dirty) {
        const saveFn = onSaveDirect || onSave;
        const ok = await saveFn?.();
        if (ok === false) return;
      }
      const res = await req(`/gateway/providers/${encodeURIComponent(p.id)}/key`, {
        method: "PUT",
        body: JSON.stringify({ api_key: rawKey }),
      });
      setKeyDrafts((prev) => ({ ...prev, [p.id]: "" }));
      showToast?.(`${p.name}: ${res.message}`);
      onReload?.();
    } catch (err) {
      showToast?.(err.message || "Không thể lưu API Key", "error");
    } finally {
      setSavingKeyId(null);
    }
  };

  const runRealHealthCheck = async (p) => {
    setTestingId(p.id);
    try {
      const ready = await ensureProviderSynced(p);
      if (!ready) return;
      const res = await req(`/gateway/providers/${encodeURIComponent(p.id)}/test`, {
        method: "POST",
      });
      showToast?.(`${p.name}: ${res.message}`, res.ok ? "success" : "error");
      onReload?.();
    } catch (err) {
      showToast?.(err.message || "Không thể kiểm tra kết nối", "error");
    } finally {
      setTestingId(null);
    }
  };

  const runLiveSyncModels = async (p) => {
    setSyncingId(p.id);
    try {
      const ready = await ensureProviderSynced(p);
      if (!ready) return;
      const res = await req(`/gateway/providers/${encodeURIComponent(p.id)}/sync-models`, {
        method: "POST",
      });
      if (!res.ok) {
        showToast?.(res.message || "Không lấy được danh sách model", "error");
        return;
      }
      const existingCodes = new Set((p.models || []).map((m) => m.code));
      const fresh = (res.models || []).filter((m) => !existingCodes.has(m.code));
      if (!fresh.length) {
        showToast?.(`${p.name}: Đã có đủ các model khả dụng từ API.`);
        return;
      }
      setDiscQuery("");
      setDiscFreeOnly(fresh.some((m) => m.code.includes(":free")));
      setDiscovered({ providerId: p.id, providerName: p.name, models: fresh });
    } catch (err) {
      showToast?.(err.message || "Lỗi đồng bộ model từ nhà cung cấp", "error");
    } finally {
      setSyncingId(null);
    }
  };

  const commitAddModel = (p) => {
    const code = newMod.code.trim();
    if (!code) return showToast?.("Nhập mã mô hình trước khi thêm.", "error");
    if (!/^[a-zA-Z0-9._:/-]{2,120}$/.test(code)) {
      return showToast?.("Mã mô hình chỉ dùng chữ, số và ký tự . _ : / -", "error");
    }
    if ((p.models || []).some((m) => m.code === code)) {
      return showToast?.("Mã mô hình này đã tồn tại trong kết nối.", "error");
    }
    const item = {
      code,
      display: newMod.display.trim() || code,
      caps: newMod.caps
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      ms: Number(p.ms || 350),
      enabled: true,
      approved: true,
      builtin: false,
    };
    updateProvider(p.id, (cp) => {
      cp.models = [...cp.models, item];
    });
    setAddModelFor(null);
    setNewMod({ display: "", code: "", caps: "Văn bản, OpenAI API" });
    showToast?.(`Đã thêm mô hình ${code}. Bấm "Lưu cấu hình" để kích hoạt trên toàn hệ thống.`);
  };

  return (
    <div className="gw-panel-stack">
      <div className="gw-bar">
        <div className="gw-bar-row justify-between">
          <div className="gw-bar-row">
            <span className="gw-badge ok">
              {connectedProvs} / {providers.length} kết nối sẵn sàng
            </span>
            <span className="gw-badge info">{approvedModels} mô hình khả dụng</span>
            <span className="gw-badge muted">
              <Lock size={11} /> {onPremCount} hồ sơ On-Premise
            </span>
          </div>
          <div className="gw-bar-row">
            {onGoApps && (
              <button type="button" className="gw-pill-btn" onClick={onGoApps}>
                Gán model vào Tính năng →
              </button>
            )}
            <button type="button" className="gw-pill-btn" onClick={onReload}>
              <RefreshCw size={13} /> Đồng bộ từ máy chủ
            </button>
            <button
              type="button"
              className="gw-pill-btn"
              style={{ background: "var(--vab-primary)", color: "#fff", borderColor: "var(--vab-primary)" }}
              onClick={addProvider}
            >
              <Plus size={14} /> Thêm hồ sơ kết nối
            </button>
          </div>
        </div>
      </div>

      {(dirty || hasPendingKeys) && (
        <div
          className="gw-card flex items-center justify-between gap-3 flex-wrap !py-2.5"
          style={{ background: "var(--vab-warning-bg)", borderColor: "rgba(217,119,6,0.35)" }}
        >
          <span className="text-xs font-semibold" style={{ color: "var(--vab-warning-dark)" }}>
            {sectionDirty || hasPendingKeys
              ? "Bạn có thay đổi nhà cung cấp / mô hình chưa lưu."
              : `Có thay đổi chưa lưu ở mục ${dirtyTabs.join(", ") || "khác"}.`}
          </span>
          <div className="flex items-center gap-2">
            <button type="button" className="gw-pill-btn" disabled={!dirty || busy} onClick={onUndo}>
              <RotateCcw size={13} /> Hoàn tác
            </button>
            <button
              type="button"
              className="gw-pill-btn"
              disabled={busy}
              style={{ background: "var(--vab-primary)", color: "#fff", borderColor: "var(--vab-primary)" }}
              onClick={saveAllWithKeys}
            >
              <Save size={13} /> {busy ? "Đang lưu…" : "Lưu cấu hình ngay"}
            </button>
          </div>
        </div>
      )}

      {providers.map((p) => {
        const isOpen = !!openIds[p.id];
        const isCfg = !!cfgOpen[p.id];
        const isOnPrem = p.hosting === "On-Premise";
        const models = p.models || [];
        const badge = providerBadge(p);
        const canActivate = Boolean(p.supported_driver && p.key_configured);

        return (
          <div key={p.id} className={`gw-acc ${isOpen ? "is-open" : ""}`}>
            <div
              className="gw-acc-head"
              role="button"
              tabIndex={0}
              onClick={() => setOpenIds((prev) => ({ ...prev, [p.id]: !prev[p.id] }))}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  setOpenIds((prev) => ({ ...prev, [p.id]: !prev[p.id] }));
                }
              }}
            >
              <div className="flex items-center gap-2.5 flex-wrap min-w-0">
                {isOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                <strong style={{ fontSize: 15 }}>{p.name}</strong>
                <span className={"gw-badge " + badge.cls}>{badge.label}</span>
                <span className={"gw-badge " + (isOnPrem ? "info" : "muted")}>{p.hosting}</span>
                {isOpen && (
                  <span className="text-xs font-mono ops-muted hidden md:inline">{getHost(p.endpoint)}</span>
                )}
                {isOpen && (
                  <button
                    type="button"
                    className="gw-pill-btn !py-0.5 !px-2 !text-[11px] font-mono"
                    title={
                      p.key_source === "UI"
                        ? `Đang dùng API Key nhập trên UI (${p.key_masked}) — bấm để đổi trong Cấu hình kết nối`
                        : p.key_source === "ENV"
                          ? `Đang dùng biến môi trường ${p.key} — bấm để xem tên biến hoặc cấu hình Key UI`
                          : `Chưa có API Key — bấm để mở Cấu hình kết nối và nhập Key`
                    }
                    onClick={(e) => {
                      e.stopPropagation();
                      if (!p.key_configured || p.key_source === "UI") {
                        setCfgOpen((prev) => ({ ...prev, [p.id]: true }));
                      } else {
                        setRevealKey((prev) => ({ ...prev, [p.id]: !prev[p.id] }));
                      }
                    }}
                  >
                    {p.key_source === "UI"
                      ? `UI: ${p.key_masked}`
                      : revealKey[p.id]
                        ? p.key
                        : p.key_configured
                          ? "ENV: ••••••••"
                          : "Nhập API Key"}
                  </button>
                )}
                <span className="text-xs ops-muted">{models.length} mô hình</span>
                <span
                  className="text-xs font-semibold hidden xl:inline"
                  style={{
                    color: !p.supported_driver
                      ? "var(--vab-text-muted)"
                      : p.lastChecked
                        ? p.lastOk
                          ? "var(--vab-success-dark)"
                          : "var(--vab-error)"
                        : "var(--vab-text-muted)",
                  }}
                >
                  {!p.supported_driver
                    ? "Chưa tích hợp driver máy chủ"
                    : p.lastChecked
                      ? `${p.lastOk ? "Kiểm tra OK" : "Lỗi kiểm tra"} — ${p.lastChecked}`
                      : "Chưa kiểm tra"}
                </span>
              </div>
              <div
                className="ops"
                style={{ border: 0, background: "transparent" }}
                onClick={(e) => e.stopPropagation()}
              >
                <button
                  type="button"
                  role="switch"
                  disabled={!canActivate}
                  title={
                    canActivate
                      ? `Bật / tắt kết nối ${p.name}`
                      : `Chưa thể bật vì ${!p.supported_driver ? "chưa có driver máy chủ" : `chưa có API Key (bấm Cấu hình kết nối để nhập hoặc đặt biến ${p.key})`}`
                  }
                  aria-label={`Bật / tắt ${p.name}`}
                  aria-checked={canActivate && !!p.enabled}
                  onClick={() =>
                    updateProvider(p.id, (cp) => {
                      cp.enabled = !cp.enabled;
                    })
                  }
                />
              </div>
            </div>

            {isOpen && (
              <div className="gw-acc-body">
                {p.lastMessage && (
                  <div
                    className="text-xs px-3 py-2 rounded-lg border"
                    style={{
                      borderColor: "var(--vab-divider)",
                      background: p.lastOk ? "var(--vab-success-bg)" : "var(--vab-warning-bg)",
                      color: p.lastOk ? "var(--vab-success-dark)" : "var(--vab-warning-dark)",
                    }}
                  >
                    <strong>Kết quả kiểm tra gần nhất ({p.lastChecked}):</strong> {p.lastMessage}
                  </div>
                )}

                <div
                  className="flex flex-wrap items-center gap-4 text-xs px-3 py-2.5 rounded-xl border"
                  style={{ background: "var(--vab-warm-bg)", borderColor: "var(--vab-divider)" }}
                >
                  <strong style={{ color: "var(--vab-text-heading)" }}>Loại dữ liệu được phép gửi:</strong>
                  <label className="inline-flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={!!p.allowedData?.public_kb}
                      onChange={(e) =>
                        updateProvider(p.id, (cp) => {
                          cp.allowedData.public_kb = e.target.checked;
                        })
                      }
                    />
                    Tài liệu nội bộ & Quy định
                  </label>
                  <label className="inline-flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={!!p.allowedData?.masked_c360}
                      onChange={(e) =>
                        updateProvider(p.id, (cp) => {
                          cp.allowedData.masked_c360 = e.target.checked;
                        })
                      }
                    />
                    Hồ sơ C360 (đã che PII)
                  </label>
                  <label
                    className={`inline-flex items-center gap-1.5 ${isOnPrem ? "cursor-pointer" : "opacity-55"}`}
                  >
                    <input
                      type="checkbox"
                      disabled={!isOnPrem}
                      checked={isOnPrem && !!p.allowedData?.confidential_pii}
                      onChange={(e) =>
                        updateProvider(p.id, (cp) => {
                          cp.allowedData.confidential_pii = e.target.checked;
                        })
                      }
                    />
                    Dữ liệu Mật / PII gốc {!isOnPrem && <span className="ops-muted">(chỉ On-Premise)</span>}
                  </label>
                </div>

                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2 flex-wrap">
                    <button
                      type="button"
                      className="gw-pill-btn"
                      aria-pressed={addModelFor === p.id}
                      onClick={() => setAddModelFor((cur) => (cur === p.id ? null : p.id))}
                    >
                      <Plus size={13} /> Thêm mô hình
                    </button>
                    {p.supported_driver && (
                      <button
                        type="button"
                        className="gw-pill-btn"
                        disabled={syncingId === p.id}
                        onClick={() => runLiveSyncModels(p)}
                      >
                        <RefreshCw size={13} className={syncingId === p.id ? "animate-spin" : ""} />
                        {syncingId === p.id ? "Đang lấy model…" : "Lấy từ nhà cung cấp"}
                      </button>
                    )}
                    <button
                      type="button"
                      className="gw-pill-btn"
                      disabled={testingId === p.id}
                      onClick={() => runRealHealthCheck(p)}
                    >
                      <Plug size={13} />
                      {testingId === p.id ? "Đang kiểm tra…" : "Thử kết nối thật"}
                    </button>
                  </div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <button
                      type="button"
                      className="gw-pill-btn"
                      aria-pressed={isCfg}
                      onClick={() => setCfgOpen((prev) => ({ ...prev, [p.id]: !prev[p.id] }))}
                    >
                      <SlidersHorizontal size={13} /> {isCfg ? "Ẩn cấu hình" : "Cấu hình kết nối"}
                    </button>
                    {providers.length > 1 && p.id !== "gem" && (
                      <button
                        type="button"
                        className="gw-pill-btn"
                        style={{ color: "var(--vab-error-dark)" }}
                        onClick={() => {
                          setHub({ ...hub, providers: providers.filter((x) => x.id !== p.id) });
                          showToast?.(`Đã gỡ hồ sơ ${p.name} (bấm Lưu cấu hình để áp dụng)`);
                        }}
                      >
                        <Trash2 size={13} /> Xóa
                      </button>
                    )}
                  </div>
                </div>

                {p.connected && models.length === 0 && (
                  <div
                    className="text-xs px-3 py-2.5 rounded-lg border flex items-center justify-between gap-2 flex-wrap"
                    style={{
                      borderColor: "rgba(217,119,6,0.35)",
                      background: "var(--vab-warning-bg)",
                      color: "var(--vab-warning-dark)",
                    }}
                  >
                    <span>
                      <strong>API Key đã lưu, nhưng chưa có mô hình nào.</strong> Hãy bấm{" "}
                      <strong>Lấy từ nhà cung cấp</strong> hoặc <strong>+ Thêm mô hình</strong> để đưa model
                      vào dùng ở tab <strong>Tính năng</strong>.
                    </span>
                    <button
                      type="button"
                      className="gw-pill-btn"
                      disabled={syncingId === p.id}
                      onClick={() => runLiveSyncModels(p)}
                    >
                      <RefreshCw size={12} className={syncingId === p.id ? "animate-spin" : ""} />
                      Lấy model ngay
                    </button>
                  </div>
                )}

                {isCfg && (
                  <div className="ops p-4 space-y-3" style={{ background: "var(--vab-warm-bg)" }}>
                    <div
                      className="p-3 rounded-xl border space-y-2"
                      style={{ borderColor: "var(--vab-card-border)", background: "var(--vab-card-bg)" }}
                    >
                      <div className="flex items-center justify-between gap-2 flex-wrap text-xs">
                        <strong>API Key</strong>
                        <span className={"gw-badge " + (p.key_configured ? "ok" : "warn")}>
                          {p.key_source === "UI"
                            ? `Đang dùng Key UI (${p.key_masked})`
                            : p.key_source === "ENV"
                              ? `Đang dùng ENV (${p.key})`
                              : "Chưa cấu hình Key"}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <input
                          type="password"
                          autoComplete="new-password"
                          className="flex-1 min-w-[220px] font-mono text-xs"
                          placeholder={
                            p.driver === "gemini"
                              ? "Dán Google Gemini API Key (AIza...)"
                              : "Dán API Key (sk-... / Bearer token)"
                          }
                          value={keyDrafts[p.id] || ""}
                          onChange={(e) => setKeyDrafts((prev) => ({ ...prev, [p.id]: e.target.value }))}
                        />
                        <button
                          type="button"
                          className="save"
                          disabled={savingKeyId === p.id || !(keyDrafts[p.id] || "").trim()}
                          onClick={() => commitProviderKey(p, keyDrafts[p.id] || "")}
                        >
                          {savingKeyId === p.id ? "Đang lưu…" : "Lưu API Key"}
                        </button>
                        {p.key_source === "UI" && (
                          <button
                            type="button"
                            disabled={savingKeyId === p.id}
                            style={{ color: "var(--vab-error-dark)" }}
                            onClick={() => commitProviderKey(p, "")}
                          >
                            Xóa key UI
                          </button>
                        )}
                      </div>
                      <p className="ops-muted" style={{ padding: 0 }}>
                        Key chỉ gửi một chiều lên máy chủ và không bao giờ hiển thị lại dạng rõ. Khi nhập key
                        mới, hệ thống ưu tiên dùng key này ngay lập tức.
                      </p>
                    </div>

                    {p.id !== "gem" && (
                      <div className="flex items-center gap-1.5 flex-wrap text-xs">
                        <span className="ops-muted font-semibold">Mẫu nhanh:</span>
                        {[
                          [
                            "OpenRouter",
                            "OpenRouter",
                            "openai",
                            "Cloud",
                            "https://openrouter.ai/api/v1",
                            "OPENROUTER_API_KEY",
                          ],
                          [
                            "OpenAI",
                            "OpenAI",
                            "openai",
                            "Cloud",
                            "https://api.openai.com/v1",
                            "OPENAI_API_KEY",
                          ],
                          [
                            "Ollama (Local)",
                            "Ollama Local",
                            "openai",
                            "On-Premise",
                            "http://localhost:11434/v1",
                            "OLLAMA_API_KEY",
                          ],
                          [
                            "Gemini",
                            "Google Gemini",
                            "gemini",
                            "Cloud",
                            "https://generativelanguage.googleapis.com/v1beta",
                            "GEMINI_API_KEY",
                          ],
                        ].map(([lbl, name, driver, hosting, endpoint, key]) => (
                          <button
                            key={lbl}
                            type="button"
                            className="gw-pill-btn !py-0.5 !px-2.5 !text-[11px]"
                            onClick={() =>
                              updateProvider(p.id, (cp) => {
                                cp.name = name;
                                cp.driver = driver;
                                cp.hosting = hosting;
                                cp.endpoint = endpoint;
                                cp.key = key;
                              })
                            }
                          >
                            {lbl}
                          </button>
                        ))}
                      </div>
                    )}

                    <div className="grid md:grid-cols-2 gap-3 text-xs">
                      <label style={{ display: "grid", gap: 6, fontWeight: 600 }}>
                        Tên nhà cung cấp
                        <input
                          className="w-full"
                          value={p.name}
                          onChange={(e) =>
                            updateProvider(p.id, (cp) => {
                              cp.name = e.target.value;
                            })
                          }
                        />
                      </label>
                      <label style={{ display: "grid", gap: 6, fontWeight: 600 }}>
                        Giao thức API (Driver)
                        <select
                          className="w-full"
                          disabled={p.id === "gem"}
                          value={p.driver || (p.id === "gem" ? "gemini" : "openai")}
                          onChange={(e) =>
                            updateProvider(p.id, (cp) => {
                              cp.driver = e.target.value;
                            })
                          }
                        >
                          <option value="gemini">Google Gemini API</option>
                          <option value="openai">OpenAI Compatible (/v1)</option>
                        </select>
                      </label>
                      <label style={{ display: "grid", gap: 6, fontWeight: 600 }}>
                        API Endpoint
                        <input
                          className="w-full font-mono"
                          value={p.endpoint}
                          placeholder={
                            p.driver === "gemini"
                              ? "https://generativelanguage.googleapis.com/v1beta"
                              : "https://openrouter.ai/api/v1"
                          }
                          onChange={(e) =>
                            updateProvider(p.id, (cp) => {
                              cp.endpoint = e.target.value;
                            })
                          }
                        />
                      </label>
                      <label style={{ display: "grid", gap: 6, fontWeight: 600 }}>
                        Môi trường triển khai
                        <select
                          className="w-full"
                          value={p.hosting}
                          onChange={(e) =>
                            updateProvider(p.id, (cp) => {
                              cp.hosting = e.target.value;
                              if (e.target.value !== "On-Premise") cp.allowedData.confidential_pii = false;
                            })
                          }
                        >
                          {["Cloud", "Private Cloud", "Customer VPC", "On-Premise"].map((h) => (
                            <option key={h} value={h}>
                              {h}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label style={{ display: "grid", gap: 6, fontWeight: 600 }}>
                        Biến môi trường dự phòng (ENV · không bắt buộc nếu đã nhập Key UI)
                        <input
                          className="w-full font-mono"
                          value={p.key}
                          onChange={(e) =>
                            updateProvider(p.id, (cp) => {
                              cp.key = e.target.value;
                            })
                          }
                        />
                      </label>
                    </div>
                    {p.supported_driver && (
                      <div
                        className="flex items-center justify-between gap-3 pt-2 border-t text-xs"
                        style={{ borderColor: "var(--vab-divider)" }}
                      >
                        <div>
                          <strong>Mô phỏng lỗi 503 (áp dụng thật ở Gateway)</strong>
                          <span className="block ops-muted">
                            Khi bật và lưu, các yêu cầu thật đi qua Gateway sẽ gặp HTTP 503 giả lập để kiểm
                            thử retry.
                          </span>
                        </div>
                        <button
                          type="button"
                          role="switch"
                          aria-checked={!!p.down}
                          onClick={() =>
                            updateProvider(p.id, (cp) => {
                              cp.down = !cp.down;
                            })
                          }
                        />
                      </div>
                    )}
                  </div>
                )}

                {addModelFor === p.id && (
                  <div className="ops p-3.5 space-y-2.5" style={{ background: "var(--vab-warm-bg)" }}>
                    <div className="text-xs ops-muted">
                      Nhập chính xác <strong>Mã mô hình</strong> do nhà cung cấp hỗ trợ (VD:{" "}
                      <code className="font-mono">meta-llama/llama-3.3-70b-instruct:free</code>,{" "}
                      <code className="font-mono">deepseek/deepseek-r1:free</code>,{" "}
                      <code className="font-mono">gemini-2.5-flash</code>), sau đó bấm <strong>Thêm</strong>{" "}
                      và <strong>Lưu cấu hình</strong>.
                    </div>
                    <div className="ops-fields" style={{ borderTop: 0, padding: 0 }}>
                      <label>
                        Tên hiển thị
                        <input
                          placeholder="vd. Llama 3.3 70B Free"
                          value={newMod.display}
                          onChange={(e) => setNewMod((s) => ({ ...s, display: e.target.value }))}
                        />
                      </label>
                      <label style={{ flex: "2 1 240px" }}>
                        Mã mô hình *
                        <input
                          className="font-mono"
                          placeholder="vd. meta-llama/llama-3.3-70b-instruct:free"
                          value={newMod.code}
                          onChange={(e) => setNewMod((s) => ({ ...s, code: e.target.value }))}
                        />
                      </label>
                      <label>
                        Khả năng
                        <input
                          value={newMod.caps}
                          onChange={(e) => setNewMod((s) => ({ ...s, caps: e.target.value }))}
                        />
                      </label>
                      <div className="flex gap-1.5">
                        <button type="button" className="save" onClick={() => commitAddModel(p)}>
                          Thêm
                        </button>
                        <button type="button" onClick={() => setAddModelFor(null)}>
                          Hủy
                        </button>
                      </div>
                    </div>
                  </div>
                )}

                <div className="ops overflow-x-auto">
                  <table>
                    <thead>
                      <tr>
                        <th>Tên hiển thị</th>
                        <th>Mã mô hình</th>
                        <th>Khả năng</th>
                        <th>Trạng thái</th>
                        <th style={{ textAlign: "right" }}>Thao tác</th>
                      </tr>
                    </thead>
                    <tbody>
                      {!models.length && (
                        <tr>
                          <td colSpan={5} className="text-center py-6 text-xs ops-muted">
                            Chưa có mô hình nào. Bấm <strong>Lấy từ nhà cung cấp</strong> để tải danh sách
                            model tự động hoặc bấm <strong>+ Thêm mô hình</strong> để nhập thủ công.
                          </td>
                        </tr>
                      )}
                      {models.map((m, mi) => (
                        <tr key={m.code}>
                          <td>
                            <strong>{m.display || m.code}</strong>
                            {mi === 0 && p.connected && (
                              <small className="block" style={{ color: "var(--vab-primary)" }}>
                                Mặc định của kết nối
                              </small>
                            )}
                          </td>
                          <td>
                            <code className="font-mono text-xs">{m.code}</code>
                          </td>
                          <td>
                            <div className="flex flex-wrap gap-1">
                              {(m.caps || ["Văn bản"]).map((c) => (
                                <span key={c} className="gw-badge muted">
                                  {c}
                                </span>
                              ))}
                            </div>
                          </td>
                          <td>
                            <button
                              type="button"
                              disabled={!p.connected}
                              className={
                                "gw-badge !border-0 " +
                                (p.connected && m.enabled !== false ? "ok cursor-pointer" : "muted")
                              }
                              title={p.connected ? "Bấm để bật / tắt mô hình" : "Nhà cung cấp chưa kết nối"}
                              onClick={() => {
                                if (!p.connected) return;
                                const enabledCount = models.filter((x) => x.enabled !== false).length;
                                if (m.enabled !== false && enabledCount <= 1) {
                                  return showToast?.(
                                    "Cần giữ ít nhất 1 mô hình đang bật trên kết nối.",
                                    "error",
                                  );
                                }
                                updateProvider(p.id, (cp) => {
                                  cp.models[mi] = {
                                    ...cp.models[mi],
                                    enabled: !(cp.models[mi].enabled !== false),
                                  };
                                });
                              }}
                            >
                              {!p.connected ? "Chưa kết nối" : m.enabled !== false ? "Đang dùng" : "Tạm tắt"}
                            </button>
                          </td>
                          <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                            <div className="inline-flex gap-1.5">
                              {mi > 0 && p.connected && (
                                <button
                                  type="button"
                                  onClick={() =>
                                    updateProvider(p.id, (cp) => {
                                      const [mv] = cp.models.splice(mi, 1);
                                      mv.enabled = true;
                                      cp.models.unshift(mv);
                                    })
                                  }
                                >
                                  Đặt mặc định
                                </button>
                              )}
                              {(p.id !== "gem" || models.length > 1) && (
                                <button
                                  type="button"
                                  style={{ color: "var(--vab-error-dark)" }}
                                  onClick={() =>
                                    updateProvider(p.id, (cp) => {
                                      cp.models.splice(mi, 1);
                                    })
                                  }
                                >
                                  Gỡ
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        );
      })}

      <div className="gw-card flex items-center justify-between gap-3 flex-wrap">
        <span className="text-xs ops-muted">
          {sectionDirty || hasPendingKeys
            ? "Có thay đổi nhà cung cấp chưa lưu."
            : dirty
              ? `Có thay đổi chưa lưu ở mục ${dirtyTabs.join(", ") || "khác"}.`
              : "Cấu hình nhà cung cấp đã đồng bộ với máy chủ."}
        </span>
        <div className="flex items-center gap-2">
          <button type="button" className="gw-pill-btn" disabled={!dirty || busy} onClick={onUndo}>
            <RotateCcw size={13} /> Hoàn tác
          </button>
          <button
            type="button"
            className="gw-pill-btn"
            disabled={busy}
            style={{ background: "var(--vab-primary)", color: "#fff", borderColor: "var(--vab-primary)" }}
            onClick={saveAllWithKeys}
          >
            <Save size={13} /> {busy ? "Đang lưu…" : "Lưu cấu hình"}
          </button>
        </div>
      </div>

      {discovered &&
        (() => {
          const hasFree = discovered.models.some((m) => m.code.includes(":free"));
          const q = discQuery.trim().toLowerCase();
          const visibleModels = discovered.models.filter((m) => {
            if (discFreeOnly && !m.code.includes(":free")) return false;
            if (!q) return true;
            return `${m.display} ${m.code}`.toLowerCase().includes(q);
          });
          return (
            <Modal
              open
              onClose={() => setDiscovered(null)}
              title={`Chọn model từ ${discovered.providerName}`}
              subtitle={`Tìm thấy ${discovered.models.length} model từ API nhà cung cấp. Bấm "+ Thêm" để đưa vào bảng model.`}
              maxWidthClass="max-w-xl"
            >
              <div className="ops" style={{ border: 0 }}>
                <div
                  className="px-4 pt-3 pb-2 flex items-center gap-2 flex-wrap border-b"
                  style={{ borderColor: "var(--vab-divider)" }}
                >
                  <input
                    type="search"
                    className="flex-1 min-w-[200px] text-xs"
                    placeholder="Tìm model (vd: llama, deepseek, gemini, :free)…"
                    value={discQuery}
                    onChange={(e) => setDiscQuery(e.target.value)}
                  />
                  {hasFree && (
                    <button
                      type="button"
                      className="gw-pill-btn"
                      aria-pressed={discFreeOnly}
                      onClick={() => setDiscFreeOnly((v) => !v)}
                    >
                      Chỉ hiện :free ({discovered.models.filter((m) => m.code.includes(":free")).length})
                    </button>
                  )}
                </div>
                <div className="max-h-80 overflow-y-auto px-4 py-2">
                  {!visibleModels.length && (
                    <div className="py-6 text-center text-xs ops-muted">
                      Không tìm thấy model phù hợp với từ khóa.
                    </div>
                  )}
                  {visibleModels.slice(0, 80).map((m) => (
                    <div key={m.code} className="ops-line">
                      <div className="min-w-0">
                        <strong className="block truncate">{m.display}</strong>
                        <small className="block font-mono ops-muted truncate">{m.code}</small>
                      </div>
                      <button
                        type="button"
                        className="save shrink-0"
                        onClick={() => {
                          updateProvider(discovered.providerId, (cp) => {
                            if (!cp.models.some((x) => x.code === m.code)) {
                              cp.models = [...cp.models, { ...m, builtin: false }];
                            }
                          });
                          setDiscovered((prev) => {
                            const rest = prev.models.filter((x) => x.code !== m.code);
                            return rest.length ? { ...prev, models: rest } : null;
                          });
                          showToast?.(`Đã thêm ${m.code}. Nhớ bấm "Lưu cấu hình".`);
                        }}
                      >
                        + Thêm
                      </button>
                    </div>
                  ))}
                </div>
                <div className="ops-bar justify-between">
                  <span className="text-xs ops-muted">
                    Đang hiện {Math.min(visibleModels.length, 80)} / {visibleModels.length} model
                  </span>
                  <div className="flex items-center gap-2">
                    <button type="button" onClick={() => setDiscovered(null)}>
                      Đóng
                    </button>
                    <button
                      type="button"
                      className="save"
                      disabled={busy}
                      onClick={async () => {
                        setDiscovered(null);
                        await saveAllWithKeys();
                      }}
                    >
                      {busy ? "Đang lưu…" : "Lưu & Đóng"}
                    </button>
                  </div>
                </div>
              </div>
            </Modal>
          );
        })()}
    </div>
  );
}

const FEATURE_DESCRIPTIONS = {
  agent: "Màn AI Assistant & các trợ lý trong Agent Hub (hỗ trợ gọi công cụ).",
  chat: "Khung AI Copilot phân tích & hỏi đáp trực tiếp trên Hồ sơ Customer 360.",
  "smart-note": "Phân tích ghi chú cuộc gọi/gặp mặt, nhận diện sự cố Điều 11 & gợi ý hành động.",
  knowledge: "Khung Hỏi AI (RAG) trong Kho tri thức Knowledge Center.",
};

export function GwAppsPanel({
  hub,
  setHub,
  logs,
  onInspectFeature,
  onGoProviders,
  onSave,
  onUndo,
  dirty,
  sectionDirty,
  dirtyTabs = [],
  busy,
  showToast,
}) {
  const [q, setQ] = useState("");
  const [subF, setSubF] = useState("ALL");
  const [openIds, setOpenIds] = useState({});
  const [addRouteFor, setAddRouteFor] = useState(null);
  const [pickRouteKey, setPickRouteKey] = useState("");
  const [editPromptFor, setEditPromptFor] = useState(null);
  const [promptDraft, setPromptDraft] = useState("");

  const providers = hub.providers || [];
  const apps = hub.apps || [];

  const catalog = useResource("/agent/catalog");
  const agents = catalog.data?.agents || [];
  const [creating, create] = useState(false);
  const assign = (agentId, appId) =>
    setHub({
      ...hub,
      apps: apps.map((a) => ({
        ...a,
        agentIds: [...(a.agentIds || []).filter((x) => x !== agentId), ...(appId === a.id ? [agentId] : [])],
      })),
    });
  const templates = {
    agent: ["AI Assistant", "WORKSPACE", "AI Workspace"],
    chat: ["Copilot", "C360", "Customer 360"],
    "smart-note": ["Smart Note", "C360", "Customer 360"],
    knowledge: ["Hỏi AI trong kho", "KBM", "Knowledge Hub"],
  };
  const missing = Object.keys(templates).filter((id) => !apps.some((a) => a.id === id));
  const connectedEmptyProvs = providers.filter(
    (p) => p.connected && p.enabled && !(p.models || []).some((m) => m.enabled !== false),
  );

  const allRouteOpts = providers
    .filter((p) => p.connected && p.enabled)
    .flatMap((p) =>
      (p.models || [])
        .filter((m) => m.enabled !== false)
        .map((m) => ({
          key: `${p.id}::${m.code}`,
          label: `[${p.name}] ${m.display || m.code} (${m.code})`,
          providerId: p.id,
          modelCode: m.code,
          modelDisplay: m.display || m.code,
        })),
    );

  const updateApp = (appId, fn) => {
    setHub({
      ...hub,
      apps: apps.map((a) => {
        if (a.id !== appId) return a;
        const cp = { ...a, routeChain: [...(a.routeChain || [])], prompts: [...(a.prompts || [])] };
        fn(cp);
        return cp;
      }),
    });
  };

  const moveRoute = (appId, idx, dir) => {
    updateApp(appId, (cp) => {
      const to = idx + dir;
      if (to < 0 || to >= cp.routeChain.length) return;
      const [mv] = cp.routeChain.splice(idx, 1);
      cp.routeChain.splice(to, 0, mv);
    });
  };

  const promoteRoutePrimary = (appId, idx) => {
    updateApp(appId, (cp) => {
      if (idx <= 0 || idx >= cp.routeChain.length) return;
      const [mv] = cp.routeChain.splice(idx, 1);
      mv.enabled = true;
      cp.routeChain.unshift(mv);
    });
  };

  const saveNewPrompt = (app) => {
    const txt = promptDraft.trim();
    if (!txt) return showToast?.("Nội dung prompt không được để trống.", "error");
    const nextVer = Math.max(0, ...(app.prompts || []).map((p) => p.ver)) + 1;
    const today = new Date().toLocaleDateString("vi-VN");
    updateApp(app.id, (cp) => {
      cp.prompts.push({ ver: nextVer, label: `Prompt bản ${nextVer}`, updated: today, temp: 0.2, text: txt });
      cp.activePromptVer = nextVer;
    });
    setEditPromptFor(null);
    showToast?.(`Đã tạo Prompt bản ${nextVer} cho ${app.name} (bấm Lưu cấu hình để áp dụng)`);
  };

  const filtered = apps.filter((a) => {
    if (subF !== "ALL" && a.subsystem?.code !== subF) return false;
    if (q.trim()) {
      const hay =
        `${a.name} ${a.id} ${a.subsystem?.label || ""} ${(a.routeChain || []).map((r) => r.modelCode).join(" ")}`.toLowerCase();
      if (!hay.includes(q.trim().toLowerCase())) return false;
    }
    return true;
  });

  const groups = ["WORKSPACE", "C360", "KBM", "OTHER"]
    .map((code) => {
      const items = filtered.filter((a) => (a.subsystem?.code || "OTHER") === code);
      return { code, label: items[0]?.subsystem?.label || code, items };
    })
    .filter((g) => g.items.length > 0);

  return (
    <div className="gw-panel-stack">
      {creating && (
        <Modal open title="Thêm tính năng" onClose={() => create(false)}>
          <form
            className="ops ing-form"
            onSubmit={(e) => {
              e.preventDefault();
              const { target, model } = Object.fromEntries(new FormData(e.currentTarget));
              const route = allRouteOpts.find((o) => o.key === model);
              if (!route || !target) return;
              const agent = agents.find((a) => "agent:" + (a.agent_id || a.id) === target);
              const [name, code, label] = templates[target] || [agent.name, "WORKSPACE", "AI Workspace"];
              const app = {
                id: target,
                name,
                subsystem: { code, label },
                agentIds: agent ? [agent.agent_id || agent.id] : [],
                enabled: true,
                routeChain: [{ ...route, enabled: true }],
                prompts: [],
              };
              setHub({ ...hub, apps: [...apps, app] });
              setQ("");
              setSubF("ALL");
              setOpenIds({ [target]: true });
              create(false);
            }}
          >
            <label className="col-span-full">
              Tính năng hoặc Agent
              <select required name="target">
                <option value="">Chọn tính năng chưa cấu hình</option>
                {missing.map((id) => (
                  <option key={id} value={id}>
                    {templates[id][0]}
                  </option>
                ))}
                {agents.map((a) => {
                  const id = a.agent_id || a.id;
                  return (
                    !apps.some((x) => x.id === "agent:" + id || x.agentIds?.includes(id)) && (
                      <option key={id} value={"agent:" + id}>
                        Agent · {a.name}
                      </option>
                    )
                  );
                })}
              </select>
            </label>
            <label className="col-span-full">
              Mô hình chính
              <select name="model" required>
                <option value="">Chọn nhà cung cấp và mô hình</option>
                {allRouteOpts.map((o) => (
                  <option key={o.key} value={o.key}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <p className="col-span-full" style={{ padding: 0 }}>
              Mở tính năng đã có để gán Agent hoặc thêm tuyến dự phòng. Bấm Lưu cấu hình để áp dụng.
            </p>
            <div className="col-span-full flex justify-end gap-2">
              <button type="button" onClick={() => create(false)}>
                Hủy
              </button>
              <button type="submit" className="save" disabled={!allRouteOpts.length}>
                Thêm
              </button>
            </div>
          </form>
        </Modal>
      )}
      <div className="gw-bar">
        <div className="gw-bar-row justify-between">
          <div className="gw-bar-row flex-1">
            <input
              type="search"
              placeholder="Tìm theo tên tính năng, mô hình…"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              className="min-w-[220px] flex-1 max-w-xs px-3 py-1.5 rounded-lg border text-xs"
              style={{ borderColor: "var(--vab-card-border)", background: "var(--vab-card-bg)" }}
            />
            <select
              value={subF}
              onChange={(e) => setSubF(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg border text-xs"
              style={{ borderColor: "var(--vab-card-border)", background: "var(--vab-card-bg)" }}
            >
              <option value="ALL">Tất cả phân hệ</option>
              <option value="WORKSPACE">AI Workspace</option>
              <option value="C360">Customer 360</option>
              <option value="KBM">Knowledge Hub</option>
              <option value="OTHER">Tích hợp khác</option>
            </select>
          </div>
          <div className="gw-bar-row">
            <span className="gw-badge ok">
              {apps.filter((a) => a.enabled).length} / {apps.length} tính năng đang bật
            </span>
            <span className="gw-badge info">{allRouteOpts.length} model khả dụng</span>
            <button className="gw-pill-btn" onClick={() => create(true)}>
              + Thêm tính năng
            </button>
            {onGoProviders && (
              <button type="button" className="gw-pill-btn" onClick={onGoProviders}>
                Quản lý Nhà cung cấp →
              </button>
            )}
          </div>
        </div>
      </div>

      {connectedEmptyProvs.length > 0 && (
        <div
          className="gw-card flex items-center justify-between gap-3 flex-wrap !py-2.5"
          style={{ background: "var(--vab-warning-bg)", borderColor: "rgba(217,119,6,0.35)" }}
        >
          <span className="text-xs" style={{ color: "var(--vab-warning-dark)" }}>
            <strong>{connectedEmptyProvs.map((p) => p.name).join(", ")}</strong> đã có API Key nhưng{" "}
            <strong>chưa có mô hình nào</strong> nên chưa chọn được ở đây.
          </span>
          {onGoProviders && (
            <button type="button" className="gw-pill-btn" onClick={onGoProviders}>
              Sang Nhà cung cấp thêm model →
            </button>
          )}
        </div>
      )}

      {dirty && (
        <div
          className="gw-card flex items-center justify-between gap-3 flex-wrap !py-2.5"
          style={{ background: "var(--vab-warning-bg)", borderColor: "rgba(217,119,6,0.35)" }}
        >
          <span className="text-xs font-semibold" style={{ color: "var(--vab-warning-dark)" }}>
            {sectionDirty
              ? "Bạn có thay đổi tuyến mô hình / prompt chưa lưu."
              : `Có thay đổi chưa lưu ở mục ${dirtyTabs.join(", ") || "khác"}.`}
          </span>
          <div className="flex items-center gap-2">
            <button type="button" className="gw-pill-btn" disabled={busy} onClick={onUndo}>
              <RotateCcw size={13} /> Hoàn tác
            </button>
            <button
              type="button"
              className="gw-pill-btn"
              disabled={busy}
              style={{ background: "var(--vab-primary)", color: "#fff", borderColor: "var(--vab-primary)" }}
              onClick={onSave}
            >
              <Save size={13} /> {busy ? "Đang lưu…" : "Lưu cấu hình ngay"}
            </button>
          </div>
        </div>
      )}

      {groups.map((grp) => (
        <div key={grp.code} className="space-y-2.5">
          <div className="gw-group-lbl">{grp.label}</div>
          {grp.items.map((app) => {
            const isOpen = !!openIds[app.id];
            const routes = app.routeChain || [];
            const activeRoutes = routes.filter(
              (rc) =>
                rc.enabled &&
                allRouteOpts.some((o) => o.providerId === rc.providerId && o.modelCode === rc.modelCode),
            );
            const primary = activeRoutes[0];
            const prompts = app.prompts || [];
            const curPrompt = prompts.find((pr) => pr.ver === app.activePromptVer) || prompts[0];
            const appLogs = logs.filter((x) => x.feature === app.id);
            return (
              <div key={app.id} className={`gw-acc ${isOpen ? "is-open" : ""}`}>
                <div
                  className="gw-acc-head"
                  role="button"
                  tabIndex={0}
                  onClick={() => setOpenIds((prev) => ({ ...prev, [app.id]: !prev[app.id] }))}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setOpenIds((prev) => ({ ...prev, [app.id]: !prev[app.id] }));
                    }
                  }}
                >
                  <div className="flex items-center gap-2.5 flex-wrap min-w-0">
                    {isOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                    <strong style={{ fontSize: 14 }}>{app.name}</strong>
                    <span className="text-xs ops-muted">
                      {primary ? primary.modelDisplay || primary.modelCode : "Chưa bật tuyến"}
                      {activeRoutes.length > 1 ? ` +${activeRoutes.length - 1} dự phòng` : ""}
                    </span>
                    <span
                      className={"gw-badge " + (!app.enabled ? "muted" : activeRoutes.length ? "ok" : "warn")}
                    >
                      {!app.enabled ? "Tạm tắt" : activeRoutes.length ? "Sẵn sàng" : "Chưa bật tuyến"}
                    </span>
                    {curPrompt && <span className="gw-badge info">{curPrompt.label}</span>}
                    <span className="gw-badge muted">{appLogs.length} lượt</span>
                  </div>
                  <div
                    className="ops"
                    style={{ border: 0, background: "transparent" }}
                    onClick={(e) => e.stopPropagation()}
                  >
                    <button
                      type="button"
                      role="switch"
                      aria-label={`Bật ${app.name}`}
                      aria-checked={app.enabled}
                      onClick={() =>
                        updateApp(app.id, (cp) => {
                          cp.enabled = !cp.enabled;
                        })
                      }
                    />
                  </div>
                </div>

                {isOpen && (
                  <div className="gw-acc-body">
                    <fieldset className="text-sm space-y-2">
                      <legend>Agent sử dụng cấu hình này</legend>
                      {agents.map((a) => {
                        const id = a.agent_id || a.id;
                        const assigned = apps.find((x) => x.agentIds?.includes(id));
                        return (
                          <label key={id} className="flex gap-2 items-center">
                            <input
                              type="checkbox"
                              checked={assigned?.id === app.id}
                              onChange={(e) => assign(id, e.target.checked ? app.id : null)}
                            />
                            {a.name} · {assigned?.name || "AI Assistant mặc định"}
                          </label>
                        );
                      })}
                      {catalog.error && <p role="alert">{catalog.error}</p>}
                    </fieldset>
                    {FEATURE_DESCRIPTIONS[app.id] && (
                      <p className="text-xs ops-muted" style={{ margin: 0 }}>
                        {FEATURE_DESCRIPTIONS[app.id]} · Mã kỹ thuật:{" "}
                        <code className="font-mono">{app.id}</code>
                      </p>
                    )}
                    <div className="flex items-center justify-between gap-2 flex-wrap">
                      <strong className="text-xs uppercase tracking-wider ops-muted">
                        Thứ tự ưu tiên tuyến mô hình (áp dụng trực tiếp tại AI Gateway)
                      </strong>
                      <button
                        type="button"
                        className="gw-pill-btn"
                        disabled={!allRouteOpts.length}
                        onClick={() => {
                          setAddRouteFor((cur) => (cur === app.id ? null : app.id));
                          setPickRouteKey(allRouteOpts[0]?.key || "");
                        }}
                      >
                        <Plus size={13} /> Thêm tuyến ưu tiên
                      </button>
                    </div>

                    {addRouteFor === app.id && (
                      <div className="ops p-3" style={{ background: "var(--vab-warm-bg)" }}>
                        <div className="ops-fields" style={{ borderTop: 0, padding: 0 }}>
                          <label style={{ flex: 1 }}>
                            Chọn mô hình từ nhà cung cấp đã kết nối
                            <select value={pickRouteKey} onChange={(e) => setPickRouteKey(e.target.value)}>
                              {allRouteOpts.map((opt) => (
                                <option key={opt.key} value={opt.key}>
                                  {opt.label}
                                </option>
                              ))}
                            </select>
                          </label>
                          <button
                            type="button"
                            className="save"
                            onClick={() => {
                              const opt = allRouteOpts.find((o) => o.key === pickRouteKey);
                              if (!opt) return;
                              if (
                                routes.some(
                                  (rc) => rc.providerId === opt.providerId && rc.modelCode === opt.modelCode,
                                )
                              ) {
                                return showToast?.("Tuyến mô hình này đã tồn tại.", "error");
                              }
                              updateApp(app.id, (cp) => {
                                cp.routeChain.push({
                                  providerId: opt.providerId,
                                  modelCode: opt.modelCode,
                                  modelDisplay: opt.modelDisplay,
                                  enabled: true,
                                });
                              });
                              setAddRouteFor(null);
                              showToast?.(
                                `Đã thêm tuyến ${opt.modelCode}. Bấm "Lưu cấu hình ngay" để áp dụng.`,
                              );
                            }}
                          >
                            Thêm tuyến
                          </button>
                          <button type="button" onClick={() => setAddRouteFor(null)}>
                            Hủy
                          </button>
                        </div>
                      </div>
                    )}

                    <div className="ops overflow-x-auto">
                      <table>
                        <thead>
                          <tr>
                            <th style={{ width: 72 }}>Thứ tự</th>
                            <th>Ưu tiên</th>
                            <th>Nhà cung cấp</th>
                            <th>Mô hình</th>
                            <th>Vai trò</th>
                            <th>Bật</th>
                            <th style={{ textAlign: "right" }}>Thao tác</th>
                          </tr>
                        </thead>
                        <tbody>
                          {routes.map((rc, ri) => {
                            const prov = providers.find((p) => p.id === rc.providerId);
                            const provReady = !!(prov && prov.connected && prov.enabled && !prov.down);
                            const isPrimary = rc === primary;
                            return (
                              <tr
                                key={`${rc.providerId}-${rc.modelCode}-${ri}`}
                                style={{ opacity: rc.enabled ? 1 : 0.55 }}
                              >
                                <td>
                                  <div className="inline-flex gap-1">
                                    <button
                                      type="button"
                                      disabled={ri === 0}
                                      onClick={() => moveRoute(app.id, ri, -1)}
                                      title="Tăng ưu tiên"
                                    >
                                      <ArrowUp size={12} />
                                    </button>
                                    <button
                                      type="button"
                                      disabled={ri === routes.length - 1}
                                      onClick={() => moveRoute(app.id, ri, 1)}
                                      title="Giảm ưu tiên"
                                    >
                                      <ArrowDown size={12} />
                                    </button>
                                  </div>
                                </td>
                                <td>
                                  <strong>{ri + 1}</strong>
                                </td>
                                <td>
                                  <strong>{prov?.name || rc.providerId}</strong>
                                  <small className="block ops-muted">{prov?.hosting || "Cloud"}</small>
                                </td>
                                <td>
                                  <strong>{rc.modelDisplay}</strong>
                                  <small className="block font-mono ops-muted">{rc.modelCode}</small>
                                </td>
                                <td>
                                  <span
                                    className={
                                      "gw-badge " +
                                      (!rc.enabled
                                        ? "muted"
                                        : !provReady
                                          ? "warn"
                                          : isPrimary
                                            ? "info"
                                            : "ok")
                                    }
                                  >
                                    {!rc.enabled
                                      ? "Tắt"
                                      : !provReady
                                        ? "NCC chưa sẵn sàng"
                                        : isPrimary
                                          ? "Chính"
                                          : "Dự phòng"}
                                  </span>
                                </td>
                                <td>
                                  <button
                                    type="button"
                                    role="switch"
                                    aria-checked={rc.enabled}
                                    onClick={() =>
                                      updateApp(app.id, (cp) => {
                                        cp.routeChain[ri] = {
                                          ...cp.routeChain[ri],
                                          enabled: !cp.routeChain[ri].enabled,
                                        };
                                      })
                                    }
                                  />
                                </td>
                                <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                                  <div className="inline-flex gap-1.5">
                                    {ri > 0 && (
                                      <button type="button" onClick={() => promoteRoutePrimary(app.id, ri)}>
                                        Đặt làm Chính
                                      </button>
                                    )}
                                    {routes.length > 1 && (
                                      <button
                                        type="button"
                                        style={{ color: "var(--vab-error-dark)" }}
                                        onClick={() =>
                                          updateApp(app.id, (cp) => {
                                            cp.routeChain.splice(ri, 1);
                                          })
                                        }
                                      >
                                        Bỏ
                                      </button>
                                    )}
                                  </div>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>

                    <div className="grid md:grid-cols-2 gap-3 pt-1">
                      <div
                        className="p-3.5 rounded-xl border space-y-2"
                        style={{ background: "var(--vab-warm-bg)", borderColor: "var(--vab-divider)" }}
                      >
                        <div className="flex items-center justify-between gap-2 flex-wrap">
                          <div>
                            <strong className="text-xs block">Chỉ thị Prompt bổ sung (Gateway)</strong>
                            <span className="text-[11px] ops-muted">
                              Áp dụng trực tiếp vào System Prompt khi chạy
                            </span>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <select
                              className="px-2 py-1 rounded-lg border text-xs bg-white"
                              style={{ borderColor: "var(--vab-card-border)" }}
                              value={app.activePromptVer}
                              onChange={(e) =>
                                updateApp(app.id, (cp) => {
                                  cp.activePromptVer = Number(e.target.value);
                                })
                              }
                            >
                              {prompts.map((pr) => (
                                <option key={pr.ver} value={pr.ver}>
                                  {pr.label} ({pr.updated})
                                </option>
                              ))}
                            </select>
                            <button
                              type="button"
                              className="gw-pill-btn !py-1 !px-2"
                              onClick={() => {
                                if (editPromptFor === app.id) setEditPromptFor(null);
                                else {
                                  setEditPromptFor(app.id);
                                  setPromptDraft(curPrompt?.text || "");
                                }
                              }}
                            >
                              {editPromptFor === app.id ? "Đóng" : "Sửa / Bản mới"}
                            </button>
                          </div>
                        </div>
                        {editPromptFor === app.id ? (
                          <div className="space-y-2">
                            <textarea
                              rows={3}
                              value={promptDraft}
                              onChange={(e) => setPromptDraft(e.target.value)}
                              className="w-full p-2.5 rounded-lg border text-xs bg-white"
                              style={{ borderColor: "var(--vab-card-border)" }}
                            />
                            <div className="flex justify-end gap-1.5">
                              <button
                                type="button"
                                className="gw-pill-btn"
                                onClick={() => setEditPromptFor(null)}
                              >
                                Hủy
                              </button>
                              <button
                                type="button"
                                className="gw-pill-btn"
                                style={{
                                  background: "var(--vab-primary)",
                                  color: "#fff",
                                  borderColor: "var(--vab-primary)",
                                }}
                                onClick={() => saveNewPrompt(app)}
                              >
                                Lưu bản {Math.max(0, ...prompts.map((p) => p.ver)) + 1}
                              </button>
                            </div>
                          </div>
                        ) : (
                          <p className="text-xs leading-relaxed ops-muted">{curPrompt?.text}</p>
                        )}
                      </div>

                      <div
                        className="p-3.5 rounded-xl border flex flex-col justify-between gap-2"
                        style={{ background: "var(--vab-warm-bg)", borderColor: "var(--vab-divider)" }}
                      >
                        <div className="space-y-1 text-xs">
                          <strong>Quyền dữ liệu & Thống kê thực tế</strong>
                          <p className="ops-muted">
                            Kho tri thức:{" "}
                            <strong>
                              {app.kbAccess ? `Được phép · Tối đa ${app.maxSecurity}` : "Không truy cập kho"}
                            </strong>
                          </p>
                          <p className="ops-muted">
                            Kỳ này: <strong>{appLogs.length}</strong> lượt ·{" "}
                            <strong>{appLogs.filter((x) => x.status >= 400).length}</strong> lỗi HTTP
                          </p>
                        </div>
                        <div>
                          <button
                            type="button"
                            className="gw-pill-btn"
                            onClick={() => onInspectFeature(app.id)}
                          >
                            Xem nhật ký tính năng <ChevronRight size={13} />
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ))}

      <div className="gw-card flex items-center justify-between gap-3 flex-wrap">
        <span className="text-xs ops-muted">
          {sectionDirty
            ? "Có thay đổi tính năng chưa lưu."
            : dirty
              ? `Có thay đổi chưa lưu ở mục ${dirtyTabs.join(", ") || "khác"}.`
              : "Cấu hình tính năng đã đồng bộ với máy chủ."}
        </span>
        <div className="flex items-center gap-2">
          <button type="button" className="gw-pill-btn" disabled={!dirty || busy} onClick={onUndo}>
            <RotateCcw size={13} /> Hoàn tác
          </button>
          <button
            type="button"
            className="gw-pill-btn"
            disabled={busy}
            style={{ background: "var(--vab-primary)", color: "#fff", borderColor: "var(--vab-primary)" }}
            onClick={onSave}
          >
            <Save size={13} /> {busy ? "Đang lưu…" : "Lưu cấu hình"}
          </button>
        </div>
      </div>
    </div>
  );
}

export function GwPolicyPanel({
  subTab,
  setSubTab,
  hub,
  setHub,
  policyDraft,
  setPolicyDraft,
  models,
  metrics,
  logs,
  onSave,
  onUndo,
  dirty,
  sectionDirty,
  dirtyTabs = [],
  busy,
}) {
  const [spendScope, setSpendScope] = useState("provider");
  const [ruleSample, setRuleSample] = useState("");
  const [piiSample, setPiiSample] = useState(
    "Nguyễn Minh Châu, CCCD 001000000000, SĐT 0900000000, email khachhang@vietabank.com.vn, tài khoản 12345678901234. Hướng dẫn đăng ký Smart OTP?",
  );
  const [limitEdit, setLimitEdit] = useState(null);

  const tokenBudget = Number(hub.token_budget ?? 0);
  const usedTokens = Number(metrics?.tokens || 0);
  const ratio = tokenBudget > 0 ? usedTokens / tokenBudget : 0;
  const fmtTok = (v) => Number(v || 0).toLocaleString("vi-VN") + " token";

  const usageRows = useMemo(() => {
    const modelToProv = new Map();
    for (const p of hub.providers || []) {
      for (const m of p.models || []) {
        modelToProv.set(m.code, p.name);
      }
    }
    const map = new Map();
    for (const row of logs) {
      const key =
        spendScope === "model"
          ? row.model || "Khác"
          : spendScope === "provider"
            ? modelToProv.get(row.model) ||
              (String(row.model || "").startsWith("gemini") ? "Google Gemini" : "Nhà cung cấp khác")
            : hub.apps.find((a) => a.id === row.feature)?.name || row.feature || "Khác";
      const cur = map.get(key) || { name: key, calls: 0, tokens: 0 };
      cur.calls += 1;
      cur.tokens += Number(row.tokens || 0);
      map.set(key, cur);
    }
    return [...map.values()].sort((a, b) => b.tokens - a.tokens || b.calls - a.calls);
  }, [logs, spendScope, hub.providers, hub.apps]);

  const totalLogTokens = useMemo(
    () => usageRows.reduce((s, r) => s + r.tokens, 0),
    [usageRows],
  );

  const limitSubjects = useMemo(
    () => (hub.apps || []).map((a) => ({ key: "app:" + a.id, name: a.name, type: "Tính năng", info: a.id })),
    [hub.apps],
  );
  const hasOnPremReady = (hub.providers || []).some(
    (p) =>
      p.hosting === "On-Premise" &&
      p.connected &&
      p.enabled &&
      !p.down &&
      (p.models || []).some((m) => m.enabled !== false),
  );
  const isMonthTruncated = logs.length >= 500 && Number(metrics?.attempts || 0) > logs.length;

  return (
    <div className="gw-panel-stack">
      <div className="v4-bar pills" style={{ marginBottom: 0 }}>
        <nav className="ops-tabs">
          <button type="button" aria-pressed={subTab === "budget"} onClick={() => setSubTab("budget")}>
            Hạn mức Token & Lưu lượng
          </button>
          <button type="button" aria-pressed={subTab === "guard"} onClick={() => setSubTab("guard")}>
            Bảo vệ dữ liệu (Guardrails & PII)
          </button>
        </nav>
      </div>

      {dirty && (
        <div
          className="gw-card flex items-center justify-between gap-3 flex-wrap !py-2.5"
          style={{ background: "var(--vab-warning-bg)", borderColor: "rgba(217,119,6,0.35)" }}
        >
          <span className="text-xs font-semibold" style={{ color: "var(--vab-warning-dark)" }}>
            {sectionDirty
              ? "Bạn có thay đổi chính sách / hạn mức chưa lưu."
              : `Có thay đổi chưa lưu ở mục ${dirtyTabs.join(", ") || "khác"}.`}
          </span>
          <div className="flex items-center gap-2">
            <button type="button" className="gw-pill-btn" disabled={busy} onClick={onUndo}>
              <RotateCcw size={13} /> Hoàn tác
            </button>
            <button
              type="button"
              className="gw-pill-btn"
              disabled={busy}
              style={{ background: "var(--vab-primary)", color: "#fff", borderColor: "var(--vab-primary)" }}
              onClick={onSave}
            >
              <Save size={13} /> {busy ? "Đang lưu…" : "Lưu cấu hình ngay"}
            </button>
          </div>
        </div>
      )}

      {subTab === "budget" ? (
        <>
          <section className="gw-card space-y-4">
            <header>
              <h3>Hạn mức Token tháng</h3>
              <span className="text-xs ops-muted">Token · Tính từ đầu tháng</span>
            </header>
            <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
              {[
                ["Đã dùng", fmtTok(usedTokens)],
                ["Còn lại", !tokenBudget ? "—" : fmtTok(Math.max(0, tokenBudget - usedTokens))],
                ["Hạn mức tháng", !tokenBudget ? "Không giới hạn" : fmtTok(tokenBudget)],
                [
                  "Tỷ lệ sử dụng",
                  tokenBudget
                    ? (100 * ratio).toLocaleString("vi-VN", { maximumFractionDigits: 2 }) + "%"
                    : "Không giới hạn",
                ],
              ].map(([lbl, val]) => (
                <div key={lbl} className="gw-kpi-box">
                  <span>{lbl}</span>
                  <strong style={{ color: ratio >= 1 ? "var(--vab-error)" : "var(--vab-primary-dark)" }}>
                    {val}
                  </strong>
                </div>
              ))}
            </div>
            <div className="rounded-full h-2 overflow-hidden" style={{ background: "var(--vab-divider)" }}>
              <div
                className="h-full"
                style={{
                  width: tokenBudget > 0 ? Math.min(100, 100 * ratio) + "%" : "0%",
                  background:
                    ratio >= 1
                      ? "var(--vab-error)"
                      : ratio >= 0.8
                        ? "var(--vab-warning)"
                        : "var(--vab-primary)",
                }}
              />
            </div>
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <strong className="text-xs">
                Phân bổ token theo đối tượng ·{" "}
                {isMonthTruncated
                  ? `500 lần gọi gần nhất / tổng ${Number(metrics?.attempts || 0).toLocaleString("vi-VN")} lần gọi trong tháng`
                  : `${logs.length.toLocaleString("vi-VN")} lần gọi trong tháng`}
              </strong>
              <select
                className="px-2.5 py-1.5 rounded-lg border text-xs"
                style={{ borderColor: "var(--vab-card-border)", background: "var(--vab-card-bg)" }}
                value={spendScope}
                onChange={(e) => setSpendScope(e.target.value)}
              >
                <option value="app">Tính năng</option>
                <option value="model">Mô hình</option>
                <option value="provider">Nhà cung cấp</option>
              </select>
            </div>
            <div className="ops overflow-x-auto">
              <table>
                <thead>
                  <tr>
                    <th>Nhóm</th>
                    <th className="text-right">Lần gọi model</th>
                    <th className="text-right">Tổng token</th>
                    <th className="text-right">Tỷ trọng</th>
                  </tr>
                </thead>
                <tbody>
                  {usageRows.length ? (
                    usageRows.map((row) => {
                      const pct = totalLogTokens > 0 ? (100 * row.tokens) / totalLogTokens : 0;
                      return (
                        <tr key={row.name}>
                          <td>
                            <strong>{row.name}</strong>
                          </td>
                          <td className="text-right tabular-nums">{row.calls.toLocaleString("vi-VN")}</td>
                          <td className="text-right tabular-nums">
                            <strong>{row.tokens.toLocaleString("vi-VN")}</strong>
                          </td>
                          <td className="text-right tabular-nums">{pct.toLocaleString("vi-VN", { maximumFractionDigits: 1 })}%</td>
                        </tr>
                      );
                    })
                  ) : (
                    <tr>
                      <td colSpan={4} className="ops-muted">
                        Chưa có lượt sử dụng trong kỳ.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          <details className="gw-card space-y-4">
            <summary className="cursor-pointer text-sm font-bold">
              Điều chỉnh hạn mức và cấu hình Gateway
            </summary>
            <div className="ops p-4 space-y-4" style={{ border: 0 }}>
              <div
                className="flex items-center justify-between gap-3 pb-3 border-b"
                style={{ borderColor: "var(--vab-divider)" }}
              >
                <div>
                  <strong>Kích hoạt AI Gateway</strong>
                  <span className="block ops-muted">
                    Cho phép các tính năng AI gọi qua Gateway tới nhà cung cấp mô hình.
                  </span>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={!!policyDraft.enabled}
                  onClick={() => setPolicyDraft({ ...policyDraft, enabled: !policyDraft.enabled })}
                />
              </div>
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
                <label className="grid gap-1.5 font-semibold">
                  Model dự phòng (khi lỗi 503)
                  <select
                    value={policyDraft.fallback || ""}
                    onChange={(e) => setPolicyDraft({ ...policyDraft, fallback: e.target.value })}
                  >
                    <option value="">Thử lại model ban đầu</option>
                    {(models || []).map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="grid gap-1.5 font-semibold">
                  Hạn mức Token / tháng (0 = không giới hạn)
                  <input
                    type="number"
                    min="0"
                    step="100000"
                    value={hub.token_budget ?? 0}
                    onChange={(e) =>
                      setHub({ ...hub, token_budget: Math.max(0, Number(e.target.value) || 0) })
                    }
                  />
                </label>
                <label className="grid gap-1.5 font-semibold">
                  Yêu cầu tối đa mỗi phút (RPM)
                  <input
                    type="number"
                    min="1"
                    value={hub.rpm}
                    onChange={(e) => setHub({ ...hub, rpm: Number(e.target.value) })}
                  />
                </label>
                <label className="grid gap-1.5 font-semibold">
                  Số lần thử lại mỗi tuyến
                  <input
                    type="number"
                    min="0"
                    max="5"
                    value={hub.retry}
                    onChange={(e) => setHub({ ...hub, retry: Number(e.target.value) })}
                  />
                </label>
                <label className="grid gap-1.5 font-semibold">
                  Thời gian chờ Timeout (giây)
                  <input
                    type="number"
                    min="5"
                    max="300"
                    value={hub.timeout}
                    onChange={(e) => setHub({ ...hub, timeout: Number(e.target.value) })}
                  />
                </label>
              </div>
            </div>
          </details>

          <details className="gw-card space-y-4">
            <summary className="cursor-pointer text-sm font-bold">Hạn mức token theo tính năng</summary>
            <div className="ops overflow-x-auto">
              <table>
                <thead>
                  <tr>
                    <th>Tính năng</th>
                    <th>Mã kỹ thuật</th>
                    <th>Hạn mức Token / tháng</th>
                    <th style={{ textAlign: "right" }}>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {limitSubjects.map((s) => {
                    const lim = hub.limits?.[s.key];
                    return (
                      <tr key={s.key}>
                        <td>
                          <strong>{s.name}</strong>
                        </td>
                        <td>
                          <code className="font-mono text-xs ops-muted">{s.info}</code>
                        </td>
                        <td>
                          {lim?.tokens ? (
                            <strong>{Number(lim.tokens).toLocaleString("vi-VN")} token</strong>
                          ) : (
                            <span className="ops-muted">Theo hạn mức chung</span>
                          )}
                        </td>
                        <td style={{ textAlign: "right" }}>
                          <button
                            type="button"
                            onClick={() =>
                              setLimitEdit({
                                key: s.key,
                                name: s.name,
                                tokens: lim?.tokens ?? 1000000,
                              })
                            }
                          >
                            Điều chỉnh
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </details>
        </>
      ) : (
        <>
          <section className="gw-card space-y-4">
            <header>
              <h3>Chặn theo từ khóa (áp dụng thật ở backend Gateway)</h3>
              <span className="text-xs ops-muted">Mỗi dòng một cụm từ, không phân biệt hoa thường</span>
            </header>
            <div className="grid md:grid-cols-2 gap-4 text-xs">
              {[
                ["input", "Chặn câu hỏi (Input)", "Dừng yêu cầu trước khi gọi mô hình AI (trả HTTP 403)"],
                ["output", "Chặn phản hồi (Output)", "Ẩn câu trả lời trước khi gửi tới người dùng"],
              ].map(([key, title, desc]) => {
                const terms = gwTerms(hub[key]);
                return (
                  <div key={key} className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <strong>{title}</strong>
                      <span className="ops-muted">
                        {terms.length ? `${terms.length} cụm từ` : "Chưa chặn"}
                      </span>
                    </div>
                    <p className="ops-muted">{desc}</p>
                    <textarea
                      rows={3}
                      className="w-full p-2.5 rounded-lg border text-xs"
                      style={{ borderColor: "var(--vab-card-border)", background: "var(--vab-card-bg)" }}
                      value={String(hub[key] || "").replaceAll(",", "\n")}
                      onChange={(e) => setHub({ ...hub, [key]: e.target.value })}
                    />
                  </div>
                );
              })}
            </div>
            <details className="text-xs">
              <summary className="cursor-pointer font-semibold" style={{ color: "var(--vab-primary)" }}>
                Thử kiểm tra từ khóa
              </summary>
              <input
                className="w-full mt-2 px-3 py-2 rounded-lg border text-xs"
                style={{ borderColor: "var(--vab-card-border)", background: "var(--vab-card-bg)" }}
                placeholder="Nhập nội dung giả lập để kiểm tra quy tắc chặn…"
                value={ruleSample}
                onChange={(e) => setRuleSample(e.target.value)}
              />
              {ruleSample.trim() && (
                <div className="grid md:grid-cols-2 gap-3 mt-2.5">
                  {[
                    ["input", "Câu hỏi"],
                    ["output", "Phản hồi"],
                  ].map(([k, lbl]) => {
                    const hit = gwMatchTerm(ruleSample, hub[k]);
                    return (
                      <div
                        key={k}
                        className="p-2.5 rounded-lg border font-semibold"
                        style={{
                          borderColor: "var(--vab-card-border)",
                          color: hit ? "var(--vab-error)" : "var(--vab-success-dark)",
                          background: "var(--vab-warm-bg)",
                        }}
                      >
                        {lbl}: {hit ? `Bị chặn vì chứa “${hit}”` : "Hợp lệ — không khớp từ khóa cấm"}
                      </div>
                    );
                  })}
                </div>
              )}
            </details>
          </section>

          <section className="gw-card flex items-center justify-between gap-3 flex-wrap">
            <div>
              <strong style={{ fontSize: 14, margin: 0 }}>Chính sách Dữ liệu Mật (Confidential)</strong>
              <small className="block mt-1">
                {hasOnPremReady
                  ? "Đã kết nối nhà cung cấp On-Premise sẵn sàng. Dữ liệu Mật được định tuyến nội bộ và không gửi ra Cloud."
                  : "Chỉ xử lý trên hạ tầng nội bộ (On-Premise). Hiện chưa có nhà cung cấp On-Premise sẵn sàng nên nội dung tài liệu Mật bị lược bỏ trước khi gửi ra Cloud."}
              </small>
            </div>
            <span className={"gw-badge " + (hasOnPremReady ? "ok" : "info")}>
              {hasOnPremReady ? "On-Premise sẵn sàng" : "Chưa có On-Premise"}
            </span>
          </section>

          <div className="gw-sides">
            <section className="gw-card">
              <header>
                <h3>Che thông tin cá nhân (PII — áp dụng thật trước khi gửi Cloud)</h3>
              </header>
              <div className="ops" style={{ border: 0 }}>
                {PII_RULES.map((rule, idx) => (
                  <div key={rule.id} className="ops-line">
                    <strong>{rule.label}</strong>
                    <div className="flex items-center gap-3">
                      <code
                        className="text-xs px-2 py-0.5 rounded border"
                        style={{ borderColor: "var(--vab-card-border)", background: "var(--vab-warm-bg)" }}
                      >
                        {rule.token}
                      </code>
                      <button
                        type="button"
                        role="switch"
                        aria-label={rule.label}
                        aria-checked={!!hub.mask?.[idx]}
                        onClick={() =>
                          setHub({
                            ...hub,
                            mask: (hub.mask || [false, false, false, false, false]).map((v, i) =>
                              i === idx ? !v : v,
                            ),
                          })
                        }
                      />
                    </div>
                  </div>
                ))}
              </div>
            </section>

            <section className="gw-card space-y-3">
              <header>
                <h3>Xem trước khi che dữ liệu</h3>
                <span className="text-xs ops-muted">Khớp đúng regex backend gateway.py</span>
              </header>
              <textarea
                rows={4}
                aria-label="Dữ liệu mẫu để thử che PII"
                className="w-full p-2.5 rounded-lg border text-xs"
                style={{ borderColor: "var(--vab-card-border)", background: "var(--vab-card-bg)" }}
                value={piiSample}
                onChange={(e) => setPiiSample(e.target.value)}
              />
              <div>
                <div className="text-xs font-bold mb-1">Sau khi che PII:</div>
                <div
                  className="p-3 rounded-xl border text-xs leading-relaxed whitespace-pre-wrap break-words"
                  style={{ borderColor: "var(--vab-card-border)", background: "var(--vab-warm-bg)" }}
                >
                  {maskPiiText(piiSample, hub.mask || [])}
                </div>
              </div>
              <p className="text-xs ops-muted">Quyền xem PII trên Customer 360 do System Admin quản lý.</p>
            </section>
          </div>
        </>
      )}

      <div className="gw-card flex items-center justify-between gap-3 flex-wrap">
        <span className="text-xs ops-muted">
          {sectionDirty
            ? "Có thay đổi chính sách chưa lưu."
            : dirty
              ? `Có thay đổi chưa lưu ở mục ${dirtyTabs.join(", ") || "khác"}.`
              : "Chính sách AI Gateway đã đồng bộ với máy chủ."}
        </span>
        <div className="flex items-center gap-2">
          <button type="button" className="gw-pill-btn" disabled={!dirty || busy} onClick={onUndo}>
            <RotateCcw size={13} /> Hoàn tác
          </button>
          <button
            type="button"
            className="gw-pill-btn"
            disabled={busy}
            style={{ background: "var(--vab-primary)", color: "#fff", borderColor: "var(--vab-primary)" }}
            onClick={onSave}
          >
            <Save size={13} /> {busy ? "Đang lưu…" : "Lưu cấu hình"}
          </button>
        </div>
      </div>

      {limitEdit && (
        <Modal open onClose={() => setLimitEdit(null)} title={`Hạn mức token tháng · ${limitEdit.name}`}>
          <form
            className="ops"
            style={{ border: 0 }}
            onSubmit={(e) => {
              e.preventDefault();
              const nextTokens = Math.max(0, Number(limitEdit.tokens) || 0);
              const nextLimits = { ...(hub.limits || {}) };
              if (nextTokens > 0) {
                nextLimits[limitEdit.key] = { tokens: nextTokens };
              } else {
                delete nextLimits[limitEdit.key];
              }
              setHub({ ...hub, limits: nextLimits });
              setLimitEdit(null);
            }}
          >
            <div className="ops-fields" style={{ borderTop: 0 }}>
              <label>
                Token tối đa / tháng (0 = theo hạn mức chung)
                <input
                  type="number"
                  min="0"
                  step="100000"
                  value={limitEdit.tokens}
                  onChange={(e) => setLimitEdit((s) => ({ ...s, tokens: e.target.value }))}
                />
              </label>
              <div className="flex justify-between gap-2 w-full pt-2">
                <button
                  type="button"
                  onClick={() => {
                    const next = { ...(hub.limits || {}) };
                    delete next[limitEdit.key];
                    setHub({ ...hub, limits: next });
                    setLimitEdit(null);
                  }}
                >
                  Dùng hạn mức chung
                </button>
                <div className="flex gap-2">
                  <button type="button" onClick={() => setLimitEdit(null)}>
                    Hủy
                  </button>
                  <button type="submit" className="save">
                    Áp dụng
                  </button>
                </div>
              </div>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
