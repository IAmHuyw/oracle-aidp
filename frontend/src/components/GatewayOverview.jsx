import React from "react";
import { ChevronRight } from "lucide-react";
import { useResource } from "./Operations";
const fmt = (n) => n?.toLocaleString("vi-VN") ?? "—";
export function classifyCalls(rows) {
  const requests = new Map();
  for (const row of rows) {
    const key = row.request_id || row;
    if (!requests.has(key)) requests.set(key, []);
    requests.get(key).push(row);
  }
  return [...requests.values()].map((attempts) => {
    attempts.sort((a, b) => a.attempt - b.attempt);
    const sum = (key) => attempts.reduce((n, x) => n + Number(x[key] || 0), 0);
    return {
      ...attempts.at(-1),
      attempts,
      tokens: sum("tokens"),
      latency_ms: sum("latency_ms"),
      rerouted: new Set(attempts.map((x) => x.model)).size > 1,
    };
  });
}
export const SLOW_LATENCY_MS = 5000;
export const filters = {
  "Bị chặn": (x) => x.status === 403,
  "Lỗi kỹ thuật": (x) => x.status >= 400 && x.status !== 403,
  "Chuyển tuyến": (x) => x.rerouted,
  "Chậm > 5 giây": (x) => x.latency_ms > SLOW_LATENCY_MS,
};

export function getProviderStatus(p, gatewayEnabled = true) {
  const activeModels = (p.models || []).filter((m) => m.enabled !== false);
  if (!p.supported_driver) return { ready: false, cls: "muted", label: "Chưa kết nối", activeModels };
  if (!p.key_configured) return { ready: false, cls: "muted", label: "Thiếu khóa", activeModels };
  if (!p.enabled) return { ready: false, cls: "muted", label: "Tắt", activeModels };
  if (p.down) return { ready: false, cls: "err", label: "Lỗi 503", activeModels };
  if (!activeModels.length) return { ready: false, cls: "warn", label: "Chưa có model", activeModels };
  if (!gatewayEnabled) return { ready: false, cls: "muted", label: "Gateway tắt", activeModels };
  return { ready: true, cls: "ok", label: "Sẵn sàng", activeModels };
}
export default function GatewayOverview({ logs, metrics: r, models, policy, hub, inspect, go, goGuard }) {
  const m = r.data || {};
  const rows = classifyCalls(logs.data || []);
  const avgMs = rows.length ? Math.round(rows.reduce((a, x) => a + x.latency_ms, 0) / rows.length) : 0;
  const latency = rows.length
    ? avgMs >= 1000
      ? (avgMs / 1000).toFixed(2).replace(".", ",") + " giây"
      : avgMs + " ms"
    : "—";
  const successes = rows.filter((x) => x.status >= 200 && x.status < 300).length;
  const success = rows.length
    ? ((successes / rows.length) * 100).toLocaleString("vi-VN", {
        maximumFractionDigits: 1,
      }) + "%"
    : "—";
  const cards = [
    ["Yêu cầu gần đây", fmt(m.requests), fmt(m.attempts) + " lần gọi model", 1],
    ["Thành công kỹ thuật", success, fmt(successes) + " / " + fmt(rows.length) + " yêu cầu gần nhất", 1],
    ["Độ trễ trung bình", latency, "Tổng thời gian mỗi yêu cầu", 1],
    [
      "Token tiêu thụ",
      fmt(m.tokens),
      m.requests
        ? `TB ${fmt(Math.round((m.tokens || 0) / m.requests))} token / yêu cầu`
        : "Trong khoảng thời gian đã chọn",
      4,
    ],
  ];
  const counts = Object.entries(
    rows.reduce((o, x) => {
      o[x.model] = (o[x.model] || 0) + 1;
      return o;
    }, {}),
  ).sort((a, b) => b[1] - a[1]);
  const providers = hub?.providers || [];
  const gatewayEnabled = policy?.data?.enabled !== false;
  const providerRows = providers.map((p) => ({ provider: p, status: getProviderStatus(p, gatewayEnabled) }));
  const activeProviders = providerRows.filter((item) => item.status.ready).length;
  const activeApps = (hub?.apps || []).filter((a) => a.enabled).length;
  const activeMaskCount = (hub?.mask || []).filter(Boolean).length;
  const rawAttemptCount = (logs.data || []).length;
  const isTruncated = rawAttemptCount >= 500 && Number(m.attempts || 0) > rawAttemptCount;
  return (
    <div className="gw-overview">
      {(r.error || logs.error || models.error) && (
        <div role="alert" className="gw-card flex items-center justify-between gap-2">
          <span>{r.error || logs.error || models.error}</span>
          <button
            type="button"
            className="gw-pill-btn"
            onClick={() => {
              r.reload();
              logs.reload();
              models.reload();
            }}
          >
            Thử lại
          </button>
        </div>
      )}
      <div className="gw-tiles">
        {cards.map(([label, note, sub, t]) => (
          <button
            type="button"
            className="gw-card"
            key={label}
            onClick={() => (t === 1 ? inspect("") : go(t))}
          >
            <span>
              {label}
              <ChevronRight size={14} />
            </span>
            <strong>{!r.data ? "…" : note}</strong>
            <small>{sub}</small>
          </button>
        ))}
      </div>
      <section className="gw-card">
        <header>
          <b>Theo dõi yêu cầu</b>
          <small>
            {isTruncated
              ? `Đang phân loại từ 500 lần gọi gần nhất (tổng kỳ: ${fmt(m.attempts)} lần gọi)`
              : `${fmt(rows.length)} yêu cầu · ${fmt(rawAttemptCount)} lần gọi model`}
          </small>
        </header>
        <div className="gw-tiles">
          {Object.entries(filters).map(([k, test]) => {
            const count = logs.data ? rows.filter(test).length : null;
            const toneStyle =
              count && k === "Lỗi kỹ thuật"
                ? { color: "var(--vab-error)" }
                : count && (k === "Bị chặn" || k === "Chậm > 5 giây")
                  ? { color: "var(--vab-warning-dark)" }
                  : undefined;
            return (
              <button type="button" key={k} onClick={() => inspect(k)}>
                <b style={toneStyle}>{count == null ? "—" : count}</b>
                {k}
                <ChevronRight size={14} />
              </button>
            );
          })}
        </div>
      </section>
      <div className="gw-sides">
        <section className="gw-card">
          <header>
            <h3>
              Nhà cung cấp ({activeProviders} / {providers.length} sẵn sàng)
            </h3>
            <button type="button" onClick={() => go(3)}>
              Quản lý <ChevronRight size={14} />
            </button>
          </header>
          {providerRows.map(({ provider: p, status: st }) => {
            const modelSummary = !st.activeModels.length
              ? "Chưa có model đang bật"
              : st.activeModels.length === 1
                ? st.activeModels[0].code
                : `${st.activeModels[0].code} (+${st.activeModels.length - 1} model)`;
            return (
              <div key={p.id} className="ops-line">
                <div className="min-w-0">
                  <b>{p.name}</b>
                  <small className="block font-mono truncate">
                    {modelSummary} · {p.hosting}
                  </small>
                </div>
                <span className={"gw-badge shrink-0 " + st.cls}>{st.label}</span>
              </div>
            );
          })}
        </section>
        <section className="gw-card">
          <header>
            <h3>Phân bổ yêu cầu</h3>
            <button type="button" onClick={() => go(2)}>
              Tính năng <ChevronRight size={14} />
            </button>
          </header>
          {counts.map(([name, n]) => (
            <div key={name} className="mt-4">
              <div className="flex items-center justify-between gap-3 mb-2">
                <b className="font-mono text-xs truncate min-w-0">{name}</b>
                <span className="shrink-0 tabular-nums text-xs">
                  {n} lượt ({Math.round((100 * n) / rows.length)}%)
                </span>
              </div>
              <div className="rounded h-2" style={{ background: "var(--vab-divider)" }}>
                <div
                  className="rounded h-2"
                  style={{
                    width: (100 * n) / rows.length + "%",
                    background: "var(--vab-primary)",
                  }}
                />
              </div>
            </div>
          ))}
          {!counts.length && (
            <div className="ops-empty">
              {logs.data ? "Chưa có yêu cầu trong kỳ này." : "Đang tải dữ liệu…"}
            </div>
          )}
        </section>
      </div>
      <section className="gw-card">
        <header>
          <h3>Luồng xử lý</h3>
        </header>
        <div className="gw-tiles flow">
          <button type="button" onClick={() => go(2)}>
            <span>
              Tính năng AI
              <small className="block">{activeApps} tính năng đang bật</small>
            </span>
            <ChevronRight size={14} />
          </button>
          <button type="button" onClick={() => (goGuard ? goGuard() : go(4))}>
            <span>
              Bảo vệ dữ liệu & PII
              <small className="block">{activeMaskCount} quy tắc che PII đang bật</small>
            </span>
            <ChevronRight size={14} />
          </button>
          <button type="button" onClick={() => go(4)}>
            <span>
              Hạn mức sử dụng
              <small className="block">
                {hub?.token_budget ? `${fmt(hub.token_budget)} token/tháng` : "Không giới hạn token"} ·{" "}
                {hub?.rpm || 60} lượt/phút
              </small>
            </span>
            <ChevronRight size={14} />
          </button>
        </div>
      </section>
    </div>
  );
}
