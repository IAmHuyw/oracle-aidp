"""AI Gateway settings must change real traffic, not only the configuration screen."""

import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from contextlib import nullcontext

import httpx
import pytest

from services import gateway
from services.db import pg_connect
from services.gateway_masking import clean_rules, field
from services.prompt_guard import wrap_untrusted_chunks

OK = {"candidates": [{"content": {"parts": [{"text": "ok"}]}}], "usageMetadata": {"totalTokenCount": 5}}
OPENAI_OK = {"choices": [{"message": {"content": "ok"}}], "usage": {"total_tokens": 5}}


def provider(pid, driver="gemini", hosting="Cloud", models=("m1",), **allowed):
    return {
        "id": pid, "name": pid, "driver": driver, "hosting": hosting, "endpoint": f"https://{pid}.test/v1",
        "enabled": True, "connected": True, "models": [{"code": m, "enabled": True} for m in models],
        "allowedData": {"public_kb": True, "masked_c360": True, "confidential_pii": False, **allowed},
    }


def ask(text="xin chào", *extra):
    return {
        "systemInstruction": {"parts": [{"text": "Không bàn luận chính trị."}]},
        "contents": [{"role": "user", "parts": [{"text": text}]}, *extra],
    }


@pytest.fixture()
def gw(monkeypatch):
    class Gateway:
        config = {"_has_saved": True, "providers": [provider("gem")], "apps": []}
        calls = []
        rows = []

        def chain(self, *pairs, feature="chat"):
            self.config["apps"] = [{"id": feature, "enabled": True, "routeChain": [
                {"providerId": p, "modelCode": m, "enabled": True} for p, m in pairs]}]

        def reply(self, url, **kwargs):
            return httpx.Response(200, json=OPENAI_OK if url.endswith("/chat/completions") else OK)

        def generate(self, payload=None, feature="chat"):
            return gateway.generate("m1", "gemini-key", payload or ask(), feature)

    g = Gateway()
    g.config, g.calls, g.rows = dict(Gateway.config), [], []

    def post(url, **kwargs):
        g.calls.append((url, kwargs))
        return g.reply(url, **kwargs)

    with pg_connect() as db:
        db.execute("""CREATE TEMP TABLE gateway_attempts(id bigserial,request_id text,trace_id text,feature text,model text,
            attempt int,status int,latency_ms int,tokens int,created_at timestamptz default now(),reason text,masked jsonb) ON COMMIT DROP""")
        g.db = db
        monkeypatch.setattr(gateway, "pg_connect", lambda: nullcontext(db))
        monkeypatch.setattr(gateway, "policy", lambda: {"enabled": True, "fallback": ""})
        monkeypatch.setattr(gateway, "full_config", lambda **_: g.config)
        monkeypatch.setattr(gateway, "resolve_api_key", lambda pid, *a, fallback_key="": (fallback_key, "ENV"))
        monkeypatch.setattr(gateway, "_post", post)
        monkeypatch.setattr(gateway.time, "sleep", lambda _: None)
        yield g


@pytest.mark.parametrize("retries", [0, 3])
def test_retry_setting_sets_attempts_per_route(gw, retries):
    gw.config["retry"] = retries
    gw.chain(("gem", "m1"), ("gem", "m2"))
    gw.reply = lambda url, **_: httpx.Response(503)
    gw.generate()
    assert len(gw.calls) == 2 * (retries + 1)


def test_timeout_moves_to_the_next_route_at_once(gw):
    gw.config["retry"] = 3
    gw.chain(("gem", "m1"), ("gem", "m2"))

    def reply(url, **_):
        if "m1" in url:
            raise httpx.ReadTimeout("slow")
        return httpx.Response(200, json=OK)

    gw.reply = reply
    assert gw.generate().status_code == 200
    assert len(gw.calls) == 2


def test_refused_requests_do_not_extend_the_rate_limit(gw):
    gw.config["rpm"] = 2
    results = []
    for _ in range(6):
        try:
            results.append(gw.generate().status_code)
        except PermissionError:
            results.append("limit")
    assert results == [200, 200] + ["limit"] * 4
    gw.db.execute("UPDATE gateway_attempts SET created_at=created_at - interval '2 minutes' WHERE status=200")
    assert gw.generate().status_code == 200


def test_input_keywords_check_only_what_the_user_wrote(gw):
    gw.config["input"] = "chính trị"
    quoted = wrap_untrusted_chunks([{"chunk_id": 1, "full_content": "Khách hàng có ảnh hưởng chính trị"}])
    assert gw.generate(ask(f"Hạn mức là bao nhiêu?\n{quoted}")).status_code == 200
    with pytest.raises(gateway.GatewayBlocked):
        gw.generate(ask("Bình luận về chính trị"))
    assert len(gw.calls) == 1


def test_same_model_code_goes_to_the_configured_provider_without_the_gemini_key(gw):
    gw.config["providers"] = [provider("gem"), provider("cloud", "openai", models=("same",)), provider("onprem", "openai", "On-Premise", ("same",))]
    gw.chain(("onprem", "same"))
    gw.generate()
    assert [url for url, _ in gw.calls] == ["https://onprem.test/v1/chat/completions"]
    assert "gemini-key" not in str(gw.calls)


def test_provider_only_receives_the_data_it_is_allowed(gw):
    gw.config["providers"] = [provider("gem", masked_c360=False), provider("other", "openai", models=("m2",))]
    gw.chain(("gem", "m1"), ("other", "m2"))
    gw.generate()
    assert [url for url, _ in gw.calls] == ["https://other.test/v1/chat/completions"]
    gw.chain(("gem", "m1"))
    with pytest.raises(PermissionError):
        gw.generate()
    gw.chain(("gem", "m1"), feature="knowledge")
    assert gw.generate(feature="knowledge").status_code == 200


def secret_payload():
    hits = [
        {"chunk_id": 1, "title": "Biểu phí", "full_content": "phí công khai", "security_level": "PUBLIC"},
        {"chunk_id": 2, "title": "Kế hoạch", "full_content": "số liệu tuyệt mật", "security_level": "CONFIDENTIAL"},
    ]
    tool = {"articles": [{"title": "Kế hoạch", "security_level": "CONFIDENTIAL", "content": "số liệu tuyệt mật"}]}
    return ask(wrap_untrusted_chunks(hits), {"role": "user", "parts": [{"functionResponse": {"name": "policy_rag_search", "response": {"result": tool}}}]})


def test_confidential_text_never_leaves_for_a_cloud_provider(gw):
    gw.chain(("gem", "m1"))
    gw.generate(secret_payload())
    sent = json.dumps(gw.calls[0][1]["json"], ensure_ascii=False)
    assert "tuyệt mật" not in sent and "phí công khai" in sent and "Kế hoạch" in sent


def test_confidential_text_goes_whole_to_an_on_premise_provider(gw):
    gw.config["providers"] = [provider("gem"), provider("onprem", "openai", "On-Premise", ("m2",), confidential_pii=True)]
    gw.chain(("gem", "m1"), ("onprem", "m2"))
    gw.generate(secret_payload())
    assert [url for url, _ in gw.calls] == ["https://onprem.test/v1/chat/completions"]
    assert "tuyệt mật" in json.dumps(gw.calls[0][1]["json"], ensure_ascii=False)


def test_masking_covers_tool_data_but_keeps_codes(gw):
    gw.config["mask"] = [True] * 5
    data = {"note": "Khách Nguyễn Văn An CMND 123456789", "full_name": "Nguyễn Văn An", "lead_id": "LEAD-202612250001", "balance": 1500000000}
    gw.generate(ask("hỏi", {"role": "user", "parts": [{"functionResponse": {"name": "customer_profile_search", "response": {"result": data}}}]}))
    part = gw.calls[0][1]["json"]["contents"][1]["parts"][0]["functionResponse"]
    result = part["response"]["result"]
    assert part["name"] == "customer_profile_search"
    assert result["note"] == "Khách [HO_TEN_1] CMND [CCCD_1]" and result["full_name"] == "[HO_TEN_1]"
    assert result["lead_id"] == "LEAD-202612250001" and result["balance"] == 1500000000


def test_files_are_not_sent_to_a_text_only_adapter(gw):
    gw.config["providers"] = [provider("other", "openai")]
    with pytest.raises(PermissionError):
        gw.generate({"contents": [{"role": "user", "parts": [{"inlineData": {"mimeType": "image/png", "data": "AA=="}}]}]}, "ocr")
    assert gw.calls == []


def test_playground_uses_the_saved_retry_setting(monkeypatch):
    from routers import operations as api

    monkeypatch.setattr(api, "full_config", lambda: {"retry": 1})

    def run(scenario, enabled=True, fallback="b"):
        body = api.Simulation(enabled=enabled, fallback=fallback, primary="a", scenario=scenario)
        return [row.split(" · ", 1)[1] for row in api.simulate(body, user=None)]

    assert run("normal") == ["a · HTTP 200"]
    assert run("first") == ["a · HTTP 503", "a · HTTP 200"]
    assert run("route") == ["a · HTTP 503", "a · HTTP 503", "b · HTTP 200"]
    assert run("timeout") == ["a · HTTP 504", "b · HTTP 200"]
    assert run("timeout", fallback="") == ["a · HTTP 504"]
    assert run("normal", enabled=False) == ["a · HTTP 403"]


def test_reply_from_a_backup_provider_reaches_the_caller(gw):
    gw.config["providers"] = [provider("gem"), provider("other", "openai", models=("m2",))]
    gw.config["retry"] = 2
    gw.chain(("gem", "m1"), ("other", "m2"))
    gw.reply = lambda url, **_: httpx.Response(200, json=OPENAI_OK) if "other" in url else httpx.Response(429)
    response = gw.generate()
    response.raise_for_status()  # raised RuntimeError when the reply was built without a request
    assert response.json()["modelVersion"] == "m2"
    # Out of quota: asking the same provider again only makes the user wait
    assert len(gw.calls) == 2


def test_tool_call_from_a_backup_provider_can_continue_on_gemini(gw):
    gw.config["providers"] = [provider("other", "openai", models=("m2",))]
    gw.chain(("other", "m2"))
    call = {"function": {"name": "find", "arguments": "{\"cif\": \"200001\"}"}}
    gw.reply = lambda url, **_: httpx.Response(200, json={"choices": [{"message": {"tool_calls": [call]}}]})
    part = gw.generate().json()["candidates"][0]["content"]["parts"][0]
    assert part["functionCall"]["args"] == {"cif": "200001"} and part["thoughtSignature"]


RULES = [
    {"name": "Tổng tài sản", "type": "field", "values": ["total_assets"]},
    {"name": "Hợp đồng", "type": "format", "values": ["HD-######"]},
    {"name": "Dự án", "type": "words", "values": ["Sao Mai"]},
]


def test_custom_rules_hide_values_and_the_reply_gets_them_back(gw):
    gw.config["mask"] = [False, False, False, True, False]
    gw.config["mask_rules"] = clean_rules(RULES)
    data = {"cif": "200001", "total_assets": 1850000000.0, "note": "HD-123456 thuộc dự án sao mai, STK 12345678901234"}
    seen = {}

    def reply(url, json=None, **_):
        seen.update(json)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [
            {"text": "Tài sản [TONG_TAI_SAN_1], [HOP_DONG_1], [STK_1], [KH_1]"},
            {"functionCall": {"name": "t", "args": {"amount": "[TONG_TAI_SAN_1]", "q": "tìm [DU_AN_1]"}}},
        ]}}]})

    gw.reply = reply
    ask_tool = ask("HD-123456 là gì?", {"role": "user", "parts": [{"functionResponse": {"name": "t", "response": {"result": data}}}]})
    parts = gw.generate(ask_tool).json()["candidates"][0]["content"]["parts"]
    sent = json.dumps(seen, ensure_ascii=False)
    for secret in ("HD-123456", "1850000000", "sao mai", "12345678901234"):
        assert secret not in sent
    assert "200001" in sent
    assert parts[0]["text"] == "Tài sản 1.850.000.000, HD-123456, 12345678901234, [KH_1]"
    assert parts[1]["functionCall"]["args"] == {"amount": 1850000000.0, "q": "tìm sao mai"}
    assert gw.db.execute("SELECT masked FROM gateway_attempts").fetchone()["masked"] == {
        "Tổng tài sản": 1, "Hợp đồng": 1, "Dự án": 1, "Số tài khoản": 1}

    reply_text = gateway.generate("m1", "k", ask_tool, "chat", may_see_personal=False).json()["candidates"][0]["content"]["parts"][0]["text"]
    assert "12345678901234" not in reply_text and "HD-123456" in reply_text


def test_masking_is_skipped_for_models_inside_the_bank(gw):
    gw.config["mask_rules"] = clean_rules(RULES)
    gw.config["providers"] = [provider("onprem", "openai", "On-Premise")]
    gw.chain(("onprem", "m1"))
    gw.generate(ask(f"HD-123456, tài sản {field('total_assets', '1,85 tỷ')}"))
    content = gw.calls[0][1]["json"]["messages"][-1]["content"]
    assert content == "HD-123456, tài sản 1,85 tỷ"


def test_field_rule_also_covers_values_written_into_a_prompt(gw):
    gw.config["mask_rules"] = clean_rules(RULES)
    gw.generate(ask(f"Tài sản {field('total_assets', '1,85 tỷ')} | Hạng {field('credit_rating', 'AA')}"))
    assert gw.calls[0][1]["json"]["contents"][0]["parts"][0]["text"] == "Tài sản [TONG_TAI_SAN_1] | Hạng AA"


@pytest.mark.parametrize("rule", [
    {"name": "KH", "type": "words", "values": ["abc"]},
    {"name": "Mã", "type": "format", "values": ["HD#"]},
    {"name": "Trường lạ", "type": "field", "values": ["password"]},
    {"name": "Rỗng", "type": "words", "values": []},
])
def test_unsafe_rules_are_refused(rule):
    with pytest.raises(ValueError):
        clean_rules([rule])


def test_refusals_are_logged_with_a_reason(gw):
    gw.config["input"] = "cấm"
    with pytest.raises(gateway.GatewayBlocked):
        gw.generate(ask("từ cấm"))
    assert gw.db.execute("SELECT status, reason FROM gateway_attempts").fetchone() == {"status": 403, "reason": "Từ khóa cấm"}


def test_metrics_count_requests_not_attempts():
    from routers import operations as api

    with pg_connect() as db:
        db.execute("DELETE FROM gateway_attempts")
        for row in [("a", "agent", "m1", 1, 429, 200, 0), ("a", "agent", "m2", 2, 200, 300, 50),
                    ("b", "chat", "m1", 1, 403, 0, 0), ("c", "chat", "m1", 1, 503, 100, 0)]:
            db.execute("""INSERT INTO gateway_attempts(request_id,feature,model,attempt,status,latency_ms,tokens,trace_id)
                VALUES (%s,%s,%s,%s,%s,%s,%s,'')""", row)
    out = api.metrics(24, user=None)
    assert [out[k] for k in ("requests", "successes", "blocked", "errors", "rerouted", "attempts", "tokens")] == [3, 1, 1, 1, 1, 4, 50]
    assert out["latency_ms"] == 300
    assert {f["feature"]: (f["successes"], f["blocked"], f["errors"]) for f in out["by_feature"]} == {"agent": (1, 0, 0), "chat": (0, 1, 1)}


def test_mask_preview_shows_what_the_model_receives():
    from routers import operations as api

    out = api.mask_preview(api.MaskPreview(text="Gọi 0901234567 về HD-123456", mask_rules=RULES), user=None)
    assert out["text"] == "Gọi [PHONE_1] về [HOP_DONG_1]"
    after = {f["key"]: f["after"] for f in out["fields"]}
    assert after["phone"] is None and after["total_assets"] == "[TONG_TAI_SAN_1]" and "balance" not in after


def test_timeout_limits_the_whole_call_even_when_the_provider_keeps_sending_blanks():
    class Blanks(BaseHTTPRequestHandler):
        def do_POST(self):
            self.send_response(200)
            self.end_headers()
            try:
                for _ in range(50):
                    self.wfile.write(b" ")
                    time.sleep(0.1)
            except OSError:  # the caller hung up
                pass

        def log_message(self, *_):
            pass

    with HTTPServer(("127.0.0.1", 0), Blanks) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        start = time.monotonic()
        with pytest.raises(httpx.TimeoutException):
            gateway._post(f"http://127.0.0.1:{server.server_port}", headers={}, json={}, timeout=0.5)
        assert time.monotonic() - start < 2
        server.shutdown()
