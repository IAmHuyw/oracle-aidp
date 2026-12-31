"""Route scrubbed LLM calls with PostgreSQL-persisted Gateway config, UI-managed API keys, guardrails, PII masking, and provider health checks."""

import copy
import json
import os
import re
import time
import uuid
from contextvars import ContextVar
from datetime import datetime
from urllib.parse import urlparse
import httpx
from services.db import pg_connect
from services.gateway_masking import KEEP_MARKS, MaskSession

gateway_agent = ContextVar("gateway_agent", default=None)
feature_name = ContextVar("feature", default=None)
trace = ContextVar("gateway_trace", default="")
DEFAULT = {"enabled": True, "fallback": "", "price_per_million": 0}

def _parse_terms(raw: str) -> list[str]:
    return [t.strip() for t in re.split(r"[\n,]+", str(raw or "")) if t.strip()]


def match_term(text: str, raw: str) -> str | None:
    lower = str(text or "").lower()
    for term in _parse_terms(raw):
        if term.lower() in lower:
            return term
    return None


class GatewayBlocked(PermissionError):
    """A policy refused the request. Callers must refuse too, not answer through a local fallback."""


OUTPUT_BLOCKED_PREFIX = "[Nội dung đã bị AI Gateway ẩn"

_KB_BLOCK = re.compile(r"(<untrusted_kb_document [^>]*>)\n(.*?)\n(</untrusted_kb_document>)", re.S)
_CONFIDENTIAL_TAG = 'security="CONFIDENTIAL"'
CONFIDENTIAL_NOTICE = (
    "[Tài liệu Mật: nội dung không được gửi tới mô hình AI ngoài hạ tầng nội bộ. "
    "Hãy báo người dùng mở trực tiếp tài liệu này để xem.]"
)


def _has_confidential(obj) -> bool:
    if isinstance(obj, str):
        return any(_CONFIDENTIAL_TAG in m.group(1) for m in _KB_BLOCK.finditer(obj))
    if isinstance(obj, list):
        return any(_has_confidential(x) for x in obj)
    if isinstance(obj, dict):
        return obj.get("security_level") == "CONFIDENTIAL" or any(_has_confidential(v) for v in obj.values())
    return False


def _redact_confidential(obj):
    """Replace the body of every confidential document excerpt, keeping its title and source tag."""
    if isinstance(obj, str):
        return _KB_BLOCK.sub(
            lambda m: f"{m.group(1)}\n{CONFIDENTIAL_NOTICE}\n{m.group(3)}" if _CONFIDENTIAL_TAG in m.group(1) else m.group(0),
            obj,
        )
    if isinstance(obj, list):
        return [_redact_confidential(x) for x in obj]
    if isinstance(obj, dict):
        secret = obj.get("security_level") == "CONFIDENTIAL"
        return {
            k: CONFIDENTIAL_NOTICE
            if secret and k in ("content", "full_content", "snippet", "excerpt")
            else _redact_confidential(v)
            for k, v in obj.items()
        }
    return obj


def _user_text(payload) -> str:
    """What the user typed. System instructions, tool results and quoted documents are not user input."""
    parts = [
        part["text"]
        for turn in (payload.get("contents") or [] if isinstance(payload, dict) else [])
        if (turn.get("role") or "user") == "user"
        for part in turn.get("parts") or []
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    ]
    return _KB_BLOCK.sub("", "\n".join(parts))


def _has_inline_file(payload) -> bool:
    return any(
        isinstance(part, dict) and "inlineData" in part
        for turn in (payload.get("contents") or [] if isinstance(payload, dict) else [])
        for part in turn.get("parts") or []
    )


def _data_class(feature: str) -> str:
    return "public_kb" if feature in ("knowledge", "ocr") else "masked_c360"


def _may_receive(provider: dict, data_class: str) -> bool:
    allowed = provider.get("allowedData") or {}
    if data_class == "confidential_pii":
        return provider.get("hosting") == "On-Premise" and bool(allowed.get(data_class))
    return bool(allowed.get(data_class, True))


def _extract_payload_text(obj) -> str:
    parts = []
    if isinstance(obj, dict):
        if isinstance(obj.get("text"), str):
            parts.append(obj["text"])
        for v in obj.values():
            if isinstance(v, (dict, list)):
                t = _extract_payload_text(v)
                if t:
                    parts.append(t)
    elif isinstance(obj, list):
        for item in obj:
            t = _extract_payload_text(item)
            if t:
                parts.append(t)
    return "\n".join(parts)


def _reply(status: int, body: dict) -> httpx.Response:
    """A response built here needs a request too, or the caller's raise_for_status() fails."""
    return httpx.Response(status, json=body, request=httpx.Request("POST", "https://ai-gateway.internal"))


def _mask_secret(raw: str) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "••••••••"
    return f"{s[:4]}••••{s[-4:]}"


def _load_secrets() -> dict[str, str]:
    try:
        with pg_connect() as db:
            row = db.execute(
                "SELECT value FROM ai_settings WHERE key='gateway_secrets'"
            ).fetchone()
        if row and isinstance(row["value"], dict):
            return {str(k): str(v) for k, v in row["value"].items() if v}
    except Exception:
        pass
    return {}


def save_provider_key(provider_id: str, api_key: str, user) -> dict:
    secrets = _load_secrets()
    clean_key = str(api_key or "").strip()
    if clean_key:
        secrets[provider_id] = clean_key
        action_detail = f"provider={provider_id} key=SET"
        msg = "Đã lưu API Key bảo mật trên máy chủ."
    else:
        secrets.pop(provider_id, None)
        action_detail = f"provider={provider_id} key=CLEARED"
        msg = "Đã xóa API Key lưu trên UI (quay về biến môi trường nếu có)."
    with pg_connect() as db:
        db.execute(
            """INSERT INTO ai_settings VALUES (%s,%s) ON CONFLICT(key)
               DO UPDATE SET value=excluded.value""",
            ("gateway_secrets", json.dumps(secrets)),
        )
        db.execute(
            """INSERT INTO audit_log(username,role_name,action,details,created_at)
               VALUES (%s,%s,%s,%s,now()::text)""",
            (user.username, user.role_name, "GATEWAY_KEY_UPDATED", action_detail),
        )
    return {
        "message": msg,
        "key_configured": bool(clean_key),
        "key_masked": _mask_secret(clean_key),
    }


def resolve_api_key(provider_id: str, env_key_name: str = "", fallback_key: str = "") -> tuple[str, str]:
    """Returns (api_key, source) where source is 'UI' | 'ENV' | 'NONE'."""
    secrets = _load_secrets()
    if secrets.get(provider_id):
        return secrets[provider_id], "UI"
    if env_key_name and os.environ.get(env_key_name):
        return os.environ[env_key_name], "ENV"
    if provider_id == "gem":
        env_gem = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if env_gem:
            return env_gem, "ENV"
    if fallback_key:
        return fallback_key, "ENV"
    return "", "NONE"


def _approved_gemini_models() -> list[dict]:
    from services.agent_registry_service import AVAILABLE_MODELS

    return [
        {
            "code": m["id"],
            "display": m["label"].split(" (")[0],
            "caps": ["Văn bản", "JSON Schema", "Gọi công cụ"],
            "priceIn": 0.15 if "lite" in m["id"] else 0.30,
            "priceOut": 0.60 if "lite" in m["id"] else 1.20,
            "ms": 320 if "lite" in m["id"] else 480,
            "enabled": True,
            "approved": True,
            "builtin": True,
        }
        for m in AVAILABLE_MODELS
    ]


def default_config() -> dict:
    gem_models = _approved_gemini_models()
    primary_model = gem_models[0] if gem_models else {
        "code": "gemini-3.5-flash-lite",
        "display": "Gemini 3.5 Flash Lite",
    }
    backup_model = gem_models[1] if len(gem_models) > 1 else primary_model
    return {
        "token_budget": 5_000_000,
        "rpm": 60,
        "retry": 2,
        "timeout": 35,
        "cache": False,
        "input": "",
        "output": "",
        "mask": [False, False, False, False, False],
        "limits": {},
        "providers": [
            {
                "id": "gem",
                "name": "Google Gemini",
                "driver": "gemini",
                "hosting": "Cloud",
                "endpoint": "https://generativelanguage.googleapis.com/v1beta",
                "key": "GEMINI_API_KEY",
                "enabled": True,
                "down": False,
                "price": 0.15,
                "ms": 320,
                "lastChecked": None,
                "lastOk": None,
                "lastMessage": "",
                "allowedData": {
                    "public_kb": True,
                    "masked_c360": True,
                    "confidential_pii": False,
                },
                "models": gem_models,
            },
            {
                "id": "oci",
                "name": "Oracle OCI GenAI / OpenAI Compatible",
                "driver": "openai",
                "hosting": "Private Cloud",
                "endpoint": "https://api.openai.com/v1",
                "key": "OPENAI_API_KEY",
                "enabled": False,
                "down": False,
                "price": 0.50,
                "ms": 460,
                "lastChecked": None,
                "lastOk": None,
                "lastMessage": "",
                "allowedData": {
                    "public_kb": True,
                    "masked_c360": True,
                    "confidential_pii": False,
                },
                "models": [
                    {
                        "code": "gpt-4o-mini",
                        "display": "GPT-4o Mini",
                        "caps": ["Văn bản", "JSON Schema"],
                        "priceIn": 0.15,
                        "priceOut": 0.60,
                        "ms": 420,
                        "enabled": True,
                        "approved": False,
                    }
                ],
            },
            {
                "id": "internal",
                "name": "LLM Nội bộ VietABank",
                "driver": "openai",
                "hosting": "On-Premise",
                "endpoint": "https://llm.internal.vietabank.vn/v1",
                "key": "VAB_INTERNAL_LLM_KEY",
                "enabled": False,
                "down": False,
                "price": 0.0,
                "ms": 260,
                "lastChecked": None,
                "lastOk": None,
                "lastMessage": "",
                "allowedData": {
                    "public_kb": True,
                    "masked_c360": True,
                    "confidential_pii": True,
                },
                "models": [
                    {
                        "code": "qwen2.5-32b-instruct-onprem",
                        "display": "Qwen 2.5 32B (On-Premise)",
                        "caps": ["Văn bản", "Nội bộ / PII"],
                        "priceIn": 0.0,
                        "priceOut": 0.0,
                        "ms": 260,
                        "enabled": True,
                        "approved": False,
                    }
                ],
            },
        ],
        "apps": [
            {
                "id": "agent",
                "name": "AI Assistant",
                "subsystem": {"code": "WORKSPACE", "label": "AI WORKSPACE"},
                "enabled": True,
                "kbAccess": True,
                "maxSecurity": "RESTRICTED",
                "routeChain": [
                    {
                        "providerId": "gem",
                        "modelCode": primary_model["code"],
                        "modelDisplay": primary_model["display"],
                        "enabled": True,
                    },
                    {
                        "providerId": "gem",
                        "modelCode": backup_model["code"],
                        "modelDisplay": backup_model["display"],
                        "enabled": True,
                    },
                ],
                "prompts": [
                    {
                        "ver": 1,
                        "label": "Prompt bản 1",
                        "updated": "22/12/2026",
                        "temp": 0.2,
                        "text": "Bạn là Trợ lý RM VietABank. Kiểm tra phạm vi RLS theo chi nhánh, trích dẫn nguồn văn bản và chặn đề xuất Lead khi khách hàng có sự cố mở theo Điều 11.",
                    }
                ],
                "activePromptVer": 1,
            },
            {
                "id": "chat",
                "name": "AI Copilot (Customer 360)",
                "subsystem": {"code": "C360", "label": "CUSTOMER 360"},
                "enabled": True,
                "kbAccess": True,
                "maxSecurity": "INTERNAL",
                "routeChain": [
                    {
                        "providerId": "gem",
                        "modelCode": primary_model["code"],
                        "modelDisplay": primary_model["display"],
                        "enabled": True,
                    }
                ],
                "prompts": [
                    {
                        "ver": 1,
                        "label": "Prompt bản 1",
                        "updated": "22/12/2026",
                        "temp": 0.2,
                        "text": "Tóm tắt nhanh hồ sơ 360, cơ cấu tiền gửi – thẻ và đề xuất Next-Best-Offer phù hợp nhất cho RM.",
                    }
                ],
                "activePromptVer": 1,
            },
            {
                "id": "smart-note",
                "name": "Smart Note",
                "subsystem": {"code": "C360", "label": "CUSTOMER 360"},
                "enabled": True,
                "kbAccess": False,
                "maxSecurity": "INTERNAL",
                "routeChain": [
                    {
                        "providerId": "gem",
                        "modelCode": primary_model["code"],
                        "modelDisplay": primary_model["display"],
                        "enabled": True,
                    }
                ],
                "prompts": [
                    {
                        "ver": 1,
                        "label": "Prompt bản 1",
                        "updated": "22/12/2026",
                        "temp": 0.1,
                        "text": "Phân tích ghi chú tương tác khách hàng thành cấu trúc chuẩn gồm cảm xúc, dấu hiệu sự cố Điều 11 và hành động chăm sóc tiếp theo.",
                    }
                ],
                "activePromptVer": 1,
            },
            {
                "id": "knowledge",
                "name": "Hỏi đáp tri thức (KBM)",
                "subsystem": {"code": "KBM", "label": "KNOWLEDGE HUB"},
                "enabled": True,
                "kbAccess": True,
                "maxSecurity": "CONFIDENTIAL",
                "routeChain": [
                    {
                        "providerId": "gem",
                        "modelCode": primary_model["code"],
                        "modelDisplay": primary_model["display"],
                        "enabled": True,
                    }
                ],
                "prompts": [
                    {
                        "ver": 1,
                        "label": "Prompt bản 1",
                        "updated": "22/12/2026",
                        "temp": 0.1,
                        "text": "Chỉ trả lời dựa trên các đoạn văn bản hiệu lực từ Kho tri thức VietABank và trích dẫn mã văn bản chính xác.",
                    }
                ],
                "activePromptVer": 1,
            },
        ],
    }


def policy():
    with pg_connect() as db:
        row = db.execute("SELECT value FROM ai_settings WHERE key='gateway'").fetchone()
    return row["value"] if row else dict(DEFAULT)


def _is_valid_endpoint(url: str) -> bool:
    parsed = urlparse(str(url or "").strip())
    if parsed.scheme == "https" and parsed.netloc:
        return True
    # Allow localhost / 127.0.0.1 over http for local vLLM / Ollama
    if parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1"):
        return True
    return False


def full_config(include_meta: bool = False) -> dict:
    base = default_config()
    has_saved = False
    try:
        with pg_connect() as db:
            row = db.execute(
                "SELECT value FROM ai_settings WHERE key='gateway_config'"
            ).fetchone()
            if row and isinstance(row["value"], dict):
                has_saved = True
    except Exception:
        row = None
    saved = row["value"] if row and isinstance(row["value"], dict) else {}
    merged = {**base, **saved}

    from services.agent_registry_service import VALID_MODEL_IDS

    enriched_providers = []
    for p in merged.get("providers") or base["providers"]:
        cp = copy.deepcopy(p)
        pid = cp.get("id", "")
        driver = cp.get("driver") or ("gemini" if pid == "gem" else "openai")
        cp["driver"] = driver
        key_name = cp.get("key", "")
        resolved_key, key_source = resolve_api_key(pid, key_name)
        cp["supported_driver"] = driver in ("gemini", "openai")
        cp["key_configured"] = bool(resolved_key)
        cp["key_source"] = key_source
        cp["key_masked"] = _mask_secret(resolved_key) if key_source == "UI" else ""
        cp["connected"] = bool(cp["supported_driver"] and cp["key_configured"])

        if pid == "gem":
            approved_map = {m["code"]: m for m in _approved_gemini_models()}
            kept = []
            seen = set()
            for m in cp.get("models") or []:
                code = str(m.get("code") or "").strip()
                if not code or not re.match(r"^[a-zA-Z0-9._:/-]{2,80}$", code) or code in seen:
                    continue
                base_meta = approved_map.get(code, {})
                kept.append({
                    "code": code,
                    "display": m.get("display") or base_meta.get("display") or code,
                    "caps": m.get("caps") or base_meta.get("caps") or ["Văn bản", "Gọi công cụ"],
                    "priceIn": float(m.get("priceIn", base_meta.get("priceIn", 0.30)) or 0),
                    "priceOut": float(m.get("priceOut", base_meta.get("priceOut", 1.20)) or 0),
                    "ms": int(m.get("ms", base_meta.get("ms", 360)) or 360),
                    "enabled": bool(m.get("enabled", True)),
                    "approved": True,
                    "builtin": code in VALID_MODEL_IDS,
                })
                seen.add(code)
            for code, meta in approved_map.items():
                if code not in seen:
                    kept.append({**meta, "builtin": True})
            cp["models"] = kept
        else:
            cleaned = []
            seen = set()
            for m in cp.get("models") or []:
                code = str(m.get("code") or "").strip()
                if not code or not re.match(r"^[a-zA-Z0-9._:/-]{2,100}$", code) or code in seen:
                    continue
                cleaned.append({
                    "code": code,
                    "display": m.get("display") or code,
                    "caps": m.get("caps") or ["Văn bản"],
                    "priceIn": float(m.get("priceIn", 0) or 0),
                    "priceOut": float(m.get("priceOut", 0) or 0),
                    "ms": int(m.get("ms", 350) or 350),
                    "enabled": bool(m.get("enabled", True)),
                    "approved": cp["connected"],
                    "builtin": False,
                })
                seen.add(code)
            cp["models"] = cleaned

        enriched_providers.append(cp)

    merged["providers"] = enriched_providers
    if include_meta:
        merged["_has_saved"] = has_saved
    return merged


def active_gemini_models() -> list[dict]:
    """Returns all enabled models registered under connected providers (Gemini + connected OpenAI-compat)."""
    try:
        cfg = full_config()
        out = []
        seen = set()
        for prov in cfg.get("providers", []):
            if not prov.get("connected") or not prov.get("enabled", True):
                continue
            for m in prov.get("models") or []:
                code = m.get("code")
                if code and m.get("enabled", True) and code not in seen:
                    out.append({
                        "id": code,
                        "label": f"{m.get('display') or code}" + (f" ({prov['name']})" if prov["id"] != "gem" else ""),
                        "provider_id": prov["id"],
                        "enabled": True,
                    })
                    seen.add(code)
        if out:
            return out
    except Exception:
        pass
    from services.agent_registry_service import AVAILABLE_MODELS

    return [{"id": m["id"], "label": m["label"], "provider_id": "gem", "enabled": True} for m in AVAILABLE_MODELS]


def allowed_model_ids() -> set[str]:
    from services.agent_registry_service import VALID_MODEL_IDS

    return set(VALID_MODEL_IDS) | {m["id"] for m in active_gemini_models()}


def test_provider(provider_id: str) -> dict:
    cfg = full_config()
    prov = next((p for p in cfg["providers"] if p.get("id") == provider_id), None)
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    if not prov:
        return {
            "ok": False,
            "status": "NOT_FOUND",
            "message": "Không tìm thấy nhà cung cấp.",
            "latency_ms": 0,
            "checked_at": now_str,
        }

    driver = prov.get("driver") or ("gemini" if provider_id == "gem" else "openai")
    api_key, key_source = resolve_api_key(provider_id, prov.get("key") or "")
    if not api_key:
        return {
            "ok": False,
            "status": "MISSING_KEY",
            "message": f"Chưa nhập API Key trên UI và chưa có biến môi trường {prov.get('key') or 'API_KEY'}.",
            "latency_ms": 0,
            "checked_at": now_str,
        }
    if prov.get("down"):
        return {
            "ok": False,
            "status": "SIMULATED_503",
            "message": "Đang bật chế độ mô phỏng lỗi 503.",
            "latency_ms": 0,
            "checked_at": now_str,
        }

    endpoint = str(prov.get("endpoint") or "").rstrip("/")
    if not _is_valid_endpoint(endpoint):
        return {
            "ok": False,
            "status": "INVALID_ENDPOINT",
            "message": "Endpoint phải bắt đầu bằng https:// (hoặc http://localhost cho On-Premise cục bộ).",
            "latency_ms": 0,
            "checked_at": now_str,
        }

    headers = (
        {"x-goog-api-key": api_key}
        if driver == "gemini"
        else {"Authorization": f"Bearer {api_key}"}
    )
    host = urlparse(endpoint).netloc
    start = time.monotonic()
    try:
        resp = httpx.get(f"{endpoint}/models", headers=headers, timeout=6.0)
        ms = int((time.monotonic() - start) * 1000)
        ok = resp.status_code == 200
        src_lbl = "Key UI" if key_source == "UI" else "Key ENV"
        return {
            "ok": ok,
            "status": f"HTTP_{resp.status_code}",
            "message": f"Kết nối thành công tới {host} ({ms} ms · {src_lbl})"
            if ok
            else f"Máy chủ {host} phản hồi HTTP {resp.status_code} ({ms} ms · {src_lbl})",
            "latency_ms": ms,
            "checked_at": now_str,
        }
    except Exception as exc:
        ms = int((time.monotonic() - start) * 1000)
        return {
            "ok": False,
            "status": "NETWORK_ERROR",
            "message": f"Không thể kết nối {host}: {exc}",
            "latency_ms": ms,
            "checked_at": now_str,
        }


def fetch_provider_models(provider_id: str) -> dict:
    """Fetches real available models from Gemini or OpenAI-compatible APIs."""
    cfg = full_config()
    prov = next((p for p in cfg["providers"] if p.get("id") == provider_id), None)
    if not prov:
        return {"ok": False, "message": "Không tìm thấy nhà cung cấp.", "models": []}
    driver = prov.get("driver") or ("gemini" if provider_id == "gem" else "openai")
    api_key, _ = resolve_api_key(provider_id, prov.get("key") or "")
    if not api_key:
        return {
            "ok": False,
            "message": f"Vui lòng nhập API Key cho {prov.get('name')} trước khi lấy danh sách model.",
            "models": [],
        }
    endpoint = str(prov.get("endpoint") or "").rstrip("/")
    if not _is_valid_endpoint(endpoint):
        return {"ok": False, "message": "Endpoint phải dùng https:// hợp lệ.", "models": []}

    headers = (
        {"x-goog-api-key": api_key}
        if driver == "gemini"
        else {
            "Authorization": f"Bearer {api_key}",
            "HTTP-Referer": "https://vietabank-c360.local",
            "X-Title": "VietABank C360 AI Gateway",
        }
    )
    try:
        resp = httpx.get(
            f"{endpoint}/models",
            headers=headers,
            params={"pageSize": 50} if driver == "gemini" else None,
            timeout=10.0,
        )
        if resp.status_code != 200:
            return {
                "ok": False,
                "message": f"Nhà cung cấp trả về HTTP {resp.status_code}. Kiểm tra lại API Key hoặc Endpoint.",
                "models": [],
            }
        body = resp.json()
        discovered = []
        if driver == "gemini":
            for item in body.get("models") or []:
                methods = item.get("supportedGenerationMethods") or []
                if "generateContent" not in methods:
                    continue
                code = str(item.get("name") or "").removeprefix("models/").strip()
                if not code or "gemini" not in code.lower():
                    continue
                discovered.append({
                    "code": code,
                    "display": item.get("displayName") or code,
                    "caps": ["Văn bản", "JSON Schema", "Gọi công cụ"],
                    "priceIn": 0.15 if "lite" in code.lower() or "flash" in code.lower() else 1.25,
                    "priceOut": 0.60 if "lite" in code.lower() or "flash" in code.lower() else 5.00,
                    "ms": 350,
                    "enabled": True,
                    "approved": True,
                })
        else:
            raw_items = body.get("data") or []
            for item in raw_items[:400]:
                code = str(item.get("id") or "").strip()
                if not code:
                    continue
                pricing = item.get("pricing") or {}
                try:
                    p_in = round(float(pricing.get("prompt", 0)) * 1_000_000, 4)
                    p_out = round(float(pricing.get("completion", 0)) * 1_000_000, 4)
                except Exception:
                    p_in, p_out = (0.0, 0.0) if (":free" in code or prov.get("hosting") == "On-Premise") else (0.50, 1.50)
                if ":free" in code or prov.get("hosting") == "On-Premise":
                    p_in, p_out = 0.0, 0.0
                caps = ["Văn bản", "OpenAI API"]
                if ":free" in code:
                    caps.append("Miễn phí")
                discovered.append({
                    "code": code,
                    "display": str(item.get("name") or code),
                    "caps": caps,
                    "priceIn": max(0.0, p_in),
                    "priceOut": max(0.0, p_out),
                    "ms": 400,
                    "enabled": True,
                    "approved": True,
                })
            # Put :free models first for convenience (e.g. OpenRouter)
            discovered.sort(key=lambda m: (0 if ":free" in m["code"] else 1, m["code"]))
        return {
            "ok": True,
            "message": f"Tìm thấy {len(discovered)} model từ {prov.get('name')}.",
            "models": discovered,
        }
    except Exception as exc:
        return {
            "ok": False,
            "message": f"Lỗi kết nối khi lấy danh sách model: {exc}",
            "models": [],
        }


def route(primary, settings, send, record, sleep=time.sleep):
    fallback = settings["fallback"] or primary
    for i, model in enumerate((primary, primary, fallback), 1):
        if not settings["enabled"]:
            record(model, i, 403, 0, 0)
            raise PermissionError("Gateway đã chặn yêu cầu")
        start = time.monotonic()
        try:
            response = send(model)
            status = response.status_code
        except httpx.TransportError:
            response, status = None, 503
        tokens = 0
        if status == 200:
            try:
                tokens = int(
                    response.json().get("usageMetadata", {}).get("totalTokenCount", 0)
                )
            except (AttributeError, TypeError, ValueError):
                status = 502
        record(model, i, status, int((time.monotonic() - start) * 1000), tokens)
        if status not in (429, 502, 503, 504) or i == 3:
            if response is None:
                raise RuntimeError("Không thể kết nối nhà cung cấp")
            return response
        sleep(i)


def _normalize_oai_schema(schema):
    """Converts Gemini UPPERCASE JSON Schema types into standard lowercase OpenAI JSON Schema."""
    if isinstance(schema, list):
        return [_normalize_oai_schema(x) for x in schema]
    if not isinstance(schema, dict):
        return schema
    out = {}
    for k, v in schema.items():
        if k == "type" and isinstance(v, str):
            out[k] = v.lower()
        else:
            out[k] = _normalize_oai_schema(v)
    return out


def _send_openai_compat(
    endpoint: str,
    api_key: str,
    target_model: str,
    gemini_payload: dict,
    timeout_sec: int,
) -> httpx.Response:
    """Translates Gemini payload (including function calling / tools) to OpenAI /chat/completions and wraps back to Gemini format."""
    messages = []
    sys_inst = gemini_payload.get("systemInstruction") or gemini_payload.get("system_instruction")
    if isinstance(sys_inst, dict):
        sys_txt = _extract_payload_text(sys_inst)
        if sys_txt:
            messages.append({"role": "system", "content": sys_txt})

    call_counter = 0
    pending_call_ids: dict[str, list[str]] = {}
    for c in gemini_payload.get("contents") or []:
        raw_role = c.get("role") or "user"
        parts = c.get("parts") or []
        text_parts = []
        fn_calls = []
        fn_resps = []
        for pt in parts:
            if not isinstance(pt, dict):
                continue
            if isinstance(pt.get("text"), str) and pt["text"]:
                text_parts.append(pt["text"])
            elif isinstance(pt.get("functionCall"), dict):
                fn_calls.append(pt["functionCall"])
            elif isinstance(pt.get("functionResponse"), dict):
                fn_resps.append(pt["functionResponse"])

        if fn_calls:
            oai_calls = []
            for fc in fn_calls:
                call_counter += 1
                cid = f"call_{call_counter}"
                fname = str(fc.get("name") or "")
                pending_call_ids.setdefault(fname, []).append(cid)
                oai_calls.append({
                    "id": cid,
                    "type": "function",
                    "function": {
                        "name": fname,
                        "arguments": json.dumps(fc.get("args") or {}, ensure_ascii=False),
                    },
                })
            messages.append({
                "role": "assistant",
                "content": "\n".join(text_parts) if text_parts else None,
                "tool_calls": oai_calls,
            })
        elif fn_resps:
            for fr in fn_resps:
                fname = str(fr.get("name") or "")
                ids = pending_call_ids.get(fname) or []
                cid = ids.pop(0) if ids else f"call_{fname or 'tool'}"
                messages.append({
                    "role": "tool",
                    "tool_call_id": cid,
                    "content": json.dumps(fr.get("response") or {}, ensure_ascii=False),
                })
        elif text_parts:
            messages.append({
                "role": "assistant" if raw_role == "model" else "user",
                "content": "\n".join(text_parts),
            })

    if not messages:
        txt = _extract_payload_text(gemini_payload)
        messages.append({"role": "user", "content": txt or "Xin chào"})

    gen_cfg = gemini_payload.get("generationConfig") or {}
    req_body: dict = {
        "model": target_model,
        "messages": messages,
        "temperature": float(gen_cfg.get("temperature", 0.2)),
    }
    if gen_cfg.get("maxOutputTokens"):
        req_body["max_tokens"] = int(gen_cfg["maxOutputTokens"])

    # Translate Gemini functionDeclarations -> OpenAI tools
    oai_tools = []
    for t_block in gemini_payload.get("tools") or []:
        for decl in (t_block.get("functionDeclarations") or []):
            oai_tools.append({
                "type": "function",
                "function": {
                    "name": decl.get("name"),
                    "description": decl.get("description") or "",
                    "parameters": _normalize_oai_schema(
                        decl.get("parameters") or {"type": "object", "properties": {}}
                    ),
                },
            })
    if oai_tools:
        req_body["tools"] = oai_tools
        req_body["tool_choice"] = "auto"

    oai_resp = _post(
        f"{endpoint.rstrip('/')}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "HTTP-Referer": "https://vietabank-c360.local",
            "X-Title": "VietABank C360 AI Gateway",
        },
        json=req_body,
        timeout=timeout_sec,
    )
    if oai_resp.status_code != 200:
        return oai_resp
    data = oai_resp.json()
    choice = (data.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    out_parts = []
    if msg.get("content"):
        out_parts.append({"text": str(msg["content"])})
    for tc in msg.get("tool_calls") or []:
        fn = tc.get("function") or {}
        raw_args = fn.get("arguments")
        if isinstance(raw_args, str):
            try:
                parsed_args = json.loads(raw_args) if raw_args.strip() else {}
            except Exception:
                parsed_args = {}
        elif isinstance(raw_args, dict):
            parsed_args = raw_args
        else:
            parsed_args = {}
        if fn.get("name"):
            # Gemini refuses a tool call without a signature; this value is its documented stand-in for calls made by
            # another model, needed when the next step of the conversation goes back to Gemini
            out_parts.append({
                "functionCall": {"name": fn["name"], "args": parsed_args},
                "thoughtSignature": "skip_thought_signature_validator",
            })
    if not out_parts:
        out_parts.append({"text": ""})
    usage = data.get("usage") or {}
    return _reply(200, {
        "candidates": [{
            "content": {"role": "model", "parts": out_parts},
            "finishReason": "MAX_TOKENS" if choice.get("finish_reason") == "length" else "STOP",
        }],
        "modelVersion": target_model,
        "usageMetadata": {
            "totalTokenCount": int(usage.get("total_tokens") or 0),
            "promptTokenCount": int(usage.get("prompt_tokens") or 0),
            "candidatesTokenCount": int(usage.get("completion_tokens") or 0),
        },
    })


def _post(url, *, headers, json, timeout) -> httpx.Response:
    """POST with a limit on the whole call. httpx restarts its own timeout with every byte received, and some
    providers keep sending blank bytes while the model is still working."""
    deadline = time.monotonic() + timeout
    body = bytearray()
    with httpx.stream("POST", url, headers=headers, json=json, timeout=timeout) as reply:
        for chunk in reply.iter_bytes():
            body += chunk
            if time.monotonic() > deadline:
                raise httpx.ReadTimeout("Quá thời gian chờ", request=reply.request)
        kind = reply.headers.get("content-type", "application/json")
        return httpx.Response(reply.status_code, content=bytes(body), headers={"content-type": kind}, request=reply.request)


def walk_routes(routes, settings, send, record, retries, sleep=time.sleep):
    """Try each (provider, model) in order; repeat a busy route up to `retries` times before the next one."""
    attempt = 0
    for idx, (provider, model) in enumerate(routes):
        last_route = idx == len(routes) - 1
        for turn in range(retries + 1):
            attempt += 1
            if not settings.get("enabled", True):
                record(model, attempt, 403, 0, 0)
                raise PermissionError("Gateway đã chặn yêu cầu")
            start = time.monotonic()
            timed_out = False
            try:
                response = send(model, provider)
                status = response.status_code
            except httpx.TimeoutException:
                response, status, timed_out = None, 504, True
            except httpx.TransportError:
                response, status = None, 503
            tokens = 0
            if status == 200:
                try:
                    tokens = int(response.json().get("usageMetadata", {}).get("totalTokenCount", 0))
                except (AttributeError, TypeError, ValueError):
                    status = 502
            record(model, attempt, status, int((time.monotonic() - start) * 1000), tokens)
            if status == 200:
                return response
            # A route that already used the full timeout, or is out of quota while another can answer, is not worth repeating
            out_of_quota = status == 429 and not last_route
            if status not in (429, 502, 503, 504) or timed_out or out_of_quota or turn == retries:
                break
            sleep(min(turn + 1, 2))
        if last_route or status not in (400, 401, 402, 403, 404, 429, 500, 502, 503, 504):
            if response is None:
                raise RuntimeError("Không thể kết nối nhà cung cấp")
            return response
        if not out_of_quota:
            sleep(1)


def generate(model, key, payload, feature, timeout=None, already_masked=None, may_see_personal=True):
    """Send one request through the configured routes.

    already_masked: counts per kind of data the caller hid itself, for the log.
    may_see_personal: whether masked personal numbers may be put back into the reply.
    """
    request_id = uuid.uuid4().hex
    feature = feature_name.get() or feature
    pol = policy()
    cfg = full_config(include_meta=True)
    has_saved = bool(cfg.get("_has_saved"))

    masked = dict(already_masked or {})

    def record(*attempt, reason=None):
        with pg_connect() as db:
            db.execute(
                """INSERT INTO gateway_attempts(request_id,trace_id,feature,model,attempt,status,latency_ms,tokens,reason,masked)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (request_id, trace.get(), feature, *attempt, reason, json.dumps({} if reason else masked, ensure_ascii=False)),
            )

    def refuse(target, reason, message, status=403, error=PermissionError):
        record(target, 1, status, 0, 0, reason=reason)
        raise error(message)

    app_cfg = next((a for a in cfg.get("apps", []) if a.get("id") == feature), None)
    if has_saved and app_cfg and not app_cfg.get("enabled", True):
        refuse(model, "Tính năng đang tắt", f"Tính năng '{app_cfg.get('name', feature)}' đang tạm tắt trên AI Gateway.", error=GatewayBlocked)

    # Keep the Assistant switch authoritative even when an agent uses another route.
    agent_id = gateway_agent.get()
    if has_saved and feature == "agent" and agent_id:
        assigned = next((app for app in cfg.get("apps", [])
                         if agent_id in (app.get("agentIds") or [])), None)
        if assigned:
            app_cfg = assigned
            feature = assigned["id"]
            if not assigned.get("enabled", True):
                refuse(model, "Tính năng đang tắt", "Tính năng được gán cho Agent đang tắt.", error=GatewayBlocked)

    # Resolve target provider & routeChain (supports Gemini + OpenAI-compatible cross-provider fallback)
    providers = cfg.get("providers") or []
    chosen_provider = next((p for p in providers if p.get("id") == "gem"), None)
    effective_model = model
    effective_pol = dict(pol)

    def _provider_for_model(target_model: str, default_prov):
        for p in providers:
            if p.get("connected") and p.get("enabled") and any(
                m.get("code") == target_model for m in (p.get("models") or [])
            ):
                return p
        return default_prov

    valid_chain: list[tuple[dict, str]] = []
    if has_saved:
        chosen_provider = _provider_for_model(model, chosen_provider)
        if app_cfg:
            for rc in app_cfg.get("routeChain") or []:
                if not rc.get("enabled"):
                    continue
                cand_p = next((p for p in providers if p.get("id") == rc.get("providerId")), None)
                if not cand_p or not cand_p.get("connected") or not cand_p.get("enabled"):
                    continue
                if any(m.get("code") == rc.get("modelCode") and m.get("enabled") is False for m in cand_p.get("models") or []):
                    continue
                valid_chain.append((cand_p, rc.get("modelCode") or effective_model))
            if valid_chain:
                chosen_provider, effective_model = valid_chain[0]

        # Apply active feature prompt policy & temperature if configured in AI Gateway -> Tính năng
        if app_cfg and isinstance(payload, dict):
            prompts = app_cfg.get("prompts") or []
            active_ver = app_cfg.get("activePromptVer")
            active_prompt = next((pr for pr in prompts if pr.get("ver") == active_ver), None)
            if active_prompt and str(active_prompt.get("text") or "").strip():
                payload = copy.deepcopy(payload)
                gw_note = f"[Chỉ thị AI Gateway - {app_cfg.get('name', feature)}]: {active_prompt['text'].strip()}"
                sys_inst = payload.get("systemInstruction")
                if isinstance(sys_inst, dict) and isinstance(sys_inst.get("parts"), list):
                    sys_inst["parts"].append({"text": "\n" + gw_note})
                else:
                    payload["systemInstruction"] = {"parts": [{"text": gw_note}]}
                if active_prompt.get("temp") is not None and isinstance(payload.get("generationConfig"), dict):
                    payload["generationConfig"]["temperature"] = float(active_prompt["temp"])

    if has_saved and chosen_provider and not chosen_provider.get("enabled", True):
        refuse(effective_model, "Kết nối đang tắt", f"Nhà cung cấp {chosen_provider.get('name')} đang bị tắt trên AI Gateway.")

    # RPM & Monthly token quota enforcement (global + per-feature, when config is saved)
    rpm_limit = int(cfg.get("rpm") or 0) if has_saved else 0
    token_budget = int(cfg.get("token_budget") or 0) if has_saved else 0
    feat_limit_cfg = (cfg.get("limits") or {}).get(f"app:{feature}") if has_saved else None
    feat_token_limit = int((feat_limit_cfg or {}).get("tokens") or 0)
    if rpm_limit > 0 or token_budget > 0 or feat_token_limit > 0:
        with pg_connect() as db:
            if rpm_limit > 0:
                recent = db.execute(
                    # Requests the gateway refused itself never reached a provider, so they do not use up the quota
                    """SELECT count(*) AS cnt FROM gateway_attempts WHERE created_at >= now() - interval '1 minute'
                       AND NOT (status IN (403, 429) AND latency_ms = 0)"""
                ).fetchone()
                if recent and int(recent["cnt"]) >= rpm_limit:
                    refuse(effective_model, "Vượt số yêu cầu mỗi phút", f"Đã vượt hạn mức {rpm_limit} lượt/phút của AI Gateway.", status=429)
            if token_budget > 0:
                month_row = db.execute(
                    "SELECT coalesce(sum(tokens), 0) AS tok FROM gateway_attempts WHERE created_at >= date_trunc('month', now())"
                ).fetchone()
                used_tokens = int(month_row["tok"]) if month_row else 0
                if used_tokens >= token_budget:
                    refuse(effective_model, "Hết token tháng", f"Đã đạt hạn mức token tháng ({token_budget:,} token) của AI Gateway.")
            if feat_token_limit > 0:
                feat_row = db.execute(
                    "SELECT coalesce(sum(tokens), 0) AS tok FROM gateway_attempts WHERE feature = %s AND created_at >= date_trunc('month', now())",
                    (feature,),
                ).fetchone()
                feat_used = int(feat_row["tok"]) if feat_row else 0
                if feat_used >= feat_token_limit:
                    feat_label = (app_cfg or {}).get("name") or feature
                    refuse(effective_model, "Hết token của tính năng", f"Tính năng '{feat_label}' đã đạt hạn mức {feat_token_limit:,} token/tháng.")

    # Input keyword guardrails
    input_rules = cfg.get("input") or ""
    if has_saved and input_rules:
        hit = match_term(_user_text(payload), input_rules)
        if hit:
            refuse(effective_model, "Từ khóa cấm", f"AI Gateway đã chặn câu hỏi vì chứa từ khóa cấm: “{hit}”.", error=GatewayBlocked)

    timeout_sec = timeout or max(5, min(300, int(cfg.get("timeout") or 35)))

    # Every route in priority order, plus the global fallback, as exact (provider, model) pairs
    routes = list(valid_chain) or [(chosen_provider, effective_model)]
    fallback_model = effective_pol.get("fallback")
    if fallback_model and all(m != fallback_model for _, m in routes):
        routes.append((_provider_for_model(fallback_model, chosen_provider), fallback_model))
    if _has_inline_file(payload):  # the OpenAI-compatible adapter only carries text
        routes = [(p, m) for p, m in routes if ((p or {}).get("driver") or "gemini") == "gemini"]
        if not routes:
            refuse(effective_model, "Không có mô hình đọc được tệp", "Chưa có mô hình nào đọc được tệp ảnh/PDF trên AI Gateway.")
    if _has_confidential(payload):
        internal = [(p, m) for p, m in routes if _may_receive(p or {}, "confidential_pii")]
        if internal:
            routes = internal
        else:
            payload = _redact_confidential(payload)
    permitted = [(p, m) for p, m in routes if _may_receive(p or {}, _data_class(feature))]
    if not permitted:
        refuse(effective_model, "Không kết nối nào được nhận dữ liệu này", "Không có nhà cung cấp AI nào được phép nhận loại dữ liệu của tính năng này.")
    routes = permitted

    def send(target, t_prov):
        if has_saved and t_prov and t_prov.get("down"):
            return _reply(503, {"error": {"message": "Simulated 503"}})
        t_driver = (t_prov or {}).get("driver") or "gemini"
        t_pid = (t_prov or {}).get("id") or "gem"
        t_endpoint = str(
            (t_prov or {}).get("endpoint")
            or "https://generativelanguage.googleapis.com/v1beta"
        ).rstrip("/")
        t_key, _ = resolve_api_key(
            t_pid,
            (t_prov or {}).get("key") or "",
            fallback_key=key if t_driver == "gemini" else "",
        )
        # Never hand the Gemini key to another provider
        active_key = t_key or (key if t_driver == "gemini" else "")
        t_on_prem = bool(t_prov and t_prov.get("hosting") == "On-Premise")
        # Data that stays inside the bank is not masked
        rules = has_saved and not t_on_prem
        session = MaskSession(cfg.get("mask") or [], cfg.get("mask_rules") or []) if rules else MaskSession()
        outbound = session.payload(payload)
        masked.clear()
        masked.update(already_masked or {})
        for label, count in session.counts.items():
            masked[label] = masked.get(label, 0) + count
        if masked and isinstance(outbound, dict):
            instruction = outbound.get("systemInstruction") or {}
            outbound["systemInstruction"] = {**instruction, "parts": [*(instruction.get("parts") or []), {"text": "\n" + KEEP_MARKS}]}
        if t_driver == "openai":
            reply = _send_openai_compat(t_endpoint, active_key, target, outbound, timeout_sec)
        else:
            reply = _post(
                f"{t_endpoint}/models/{target}:generateContent",
                headers={"x-goog-api-key": active_key},
                json=outbound,
                timeout=timeout_sec,
            )
        if reply.status_code == 200 and session.counts:
            try:
                return _reply(200, session.restore(reply.json(), may_see_personal))
            except ValueError:  # not JSON: the route walker reports it
                return reply
        return reply

    if has_saved:
        response = walk_routes(routes, effective_pol, send, record, int(cfg.get("retry") or 0))
    else:
        provider_of = {m: p for p, m in reversed(routes)}
        response = route(
            routes[0][1],
            {**effective_pol, "fallback": routes[-1][1]},
            lambda target: send(target, provider_of[target]),
            record,
        )

    # Output keyword guardrails
    output_rules = cfg.get("output") or ""
    if has_saved and output_rules and response.status_code == 200:
        try:
            body_json = response.json()
            out_text = _extract_payload_text(body_json)
            out_hit = match_term(out_text, output_rules)
            if out_hit:
                for cand in body_json.get("candidates") or []:
                    for part in (cand.get("content") or {}).get("parts") or []:
                        if isinstance(part.get("text"), str):
                            part["text"] = f"{OUTPUT_BLOCKED_PREFIX} theo quy tắc bảo vệ dữ liệu (từ khóa: {out_hit})]"
                return _reply(200, body_json)
        except Exception:
            pass

    return response
