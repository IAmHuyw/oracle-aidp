---
id: 0002-c360-ai-sales-copilot
stage: impl
status: done
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-10
related:
  - features/0003-knowledge-management-kbm
---

# Customer 360 & AI Sales Copilot — Implementation Log

## 2026-12-09 — Gap Closures, Privacy Gateway & Topic Guardrail (v3.6)

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope: Recommendation Feedback Loop, Real-time RM Alert Bell, Data Freshness, 2-Way LLM Privacy Gateway, Topic Guardrail + natural *tôi–bạn* pronoun rule, UI line-wrap & sidebar footer polish, 2x HD demo videos.
- Affected files:
  - `web_app/backend/services/privacy_gateway.py`, `alert_feedback_service.py`, `agent_service.py`, `copilot_service.py`
  - `web_app/backend/schemas/llm_dto.py`
  - `web_app/frontend/src/components/AlertBellMenu.jsx`, `RecommendationFeedbackModal.jsx`, `CustomerQuickDrawer.jsx`
  - `web_app/frontend/src/pages/AiAgentPage.jsx`, `RmPortfolioPage.jsx`, `CustomerListPage.jsx`, `AiPerformancePage.jsx`
- Validation:
  - Privacy Gateway verified live: masked 15 PII/identity fields on Top-10 AUM query before Gemini and detokenized cleanly on UI table.
  - Topic Guardrail verified live against Gemini (greeting, phở recipe out-of-scope refusal, travel card in-scope).
  - `npm run build` passed; 2x demo MP4s (`03:05`, 1440×900 30fps) verified with ffmpeg probe.

## 2026-12-10 — Connect `policy_rag_search` & Chat Feedback to KBM Service

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope: Route AI Assistant policy search to KBM Microservice (`:8100`), open KBM citations in `SourceDocDrawer`, and forward 👍/👎 feedback to `/api/kb/feedback`.
- Affected files:
  - `web_app/backend/services/tool_registry.py`
  - `web_app/frontend/src/pages/AiAgentPage.jsx`
  - `web_app/frontend/src/components/SourceDocDrawer.jsx`
- Validation: `kbm_search` returned `01/2026/QĐ-VAB — CHƯƠNG V — Điều 11... · tr.4`; `npm run build` passed (`1.68s`).
