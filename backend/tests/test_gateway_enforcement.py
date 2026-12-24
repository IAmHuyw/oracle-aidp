"""AI Gateway settings must change real traffic, not only the configuration screen."""

import json
from contextlib import nullcontext

import httpx
import pytest

from services import gateway
from services.db import pg_connect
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
            attempt int,status int,latency_ms int,tokens int,created_at timestamptz default now()) ON COMMIT DROP""")
        g.db = db
        monkeypatch.setattr(gateway, "pg_connect", lambda: nullcontext(db))
        monkeypatch.setattr(gateway, "policy", lambda: {"enabled": True, "fallback": ""})
        monkeypatch.setattr(gateway, "full_config", lambda **_: g.config)
        monkeypatch.setattr(gateway, "resolve_api_key", lambda pid, *a, fallback_key="": (fallback_key, "ENV"))
        monkeypatch.setattr(gateway.httpx, "post", post)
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
    assert result["note"] == "Khách [HỌ TÊN] CMND [CCCD]" and result["full_name"] == "[HỌ TÊN]"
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
