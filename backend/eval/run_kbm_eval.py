"""Automated Golden Evaluation Runner for KBM Retrieval & Chatbot Quality (Task P2.3).

Evaluates independently:
- Retrieval Recall@5, MRR, Exact-Doc-Code@1, Demo Zero-Leak, ACL Zero-Leak, Abstention Precision.
- Prints real score distribution so thresholds are calibrated on actual data.

Answer mode asks real questions and grades what the user reads:
- retrieved: the needed facts are in the documents that search returned
- correct:   every needed fact is in the answer
- cited:     every fact in the answer is found in the verbatim quote of one of its citations
- consistent: no citation is flagged red, i.e. contradicting its source. Amber ones, the AI's own wording or
              advice, are only counted in the summary
- abstained: without a source, the answer says so or cites nothing, and states none of the `must_not_include` facts
"retrieved" failing points at search; "correct" failing alone points at the prompt or model.

Usage:
  cd web_app/backend
  .venv/bin/python eval/run_kbm_eval.py --mode retrieval
  .venv/bin/python eval/run_kbm_eval.py --mode answers                 # Kho tri thức chat
  .venv/bin/python eval/run_kbm_eval.py --mode answers --target agent  # AI Agent

Answer mode calls Gemini and writes the usual AI logs to DATABASE_URL.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import uuid
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv

load_dotenv(BACKEND_DIR / ".env")

from services.kbm_client import kbm_search  # noqa: E402


def run_retrieval_eval(dataset_path: Path) -> int:
    cases: List[Dict[str, Any]] = json.loads(dataset_path.read_text(encoding="utf-8"))
    passed = 0
    total = len(cases)
    pos_scores: List[float] = []
    neg_scores: List[float] = []

    print(f"=== KBM GOLDEN RETRIEVAL EVAL ({total} cases) ===\n")
    for c in cases:
        user = {
            "username": c["user"],
            "role_name": c["role"],
            "org_unit_codes": c["depts"],
            "can_read_confidential": c["conf"],
        }
        res = kbm_search(
            user=user,
            query=c["query"],
            top_k=5,
            agent_id="golden_eval",
            trace_id=f"eval_{c['id']}",
        )
        if res.get("status") != "OK":
            print(f"[FAIL] {c['id']} ({c['category']}): KBM UNAVAILABLE ({res.get('error')})")
            continue

        hits = res.get("hits") or []
        returned_codes = [h.get("doc_code", "") for h in hits]
        top_score = float(hits[0]["score"]) if hits else 0.0

        ok = True
        reasons: List[str] = []

        if c.get("should_abstain"):
            if hits:
                ok = False
                reasons.append(f"expected abstain (0 hits), got {returned_codes[:3]} (top={top_score})")
                neg_scores.append(top_score)
            else:
                neg_scores.append(0.0)
        else:
            expected = c.get("expected_doc_codes") or []
            if expected:
                if not any(ec in returned_codes for ec in expected):
                    ok = False
                    reasons.append(f"missing expected {expected}, got {returned_codes}")
                else:
                    pos_scores.append(top_score)
            forbidden = c.get("forbidden_doc_codes") or []
            leaked = [fc for fc in forbidden if fc in returned_codes]
            if leaked:
                ok = False
                reasons.append(f"LEAKED forbidden docs {leaked}")

        if ok:
            passed += 1
        tag = "PASS" if ok else "FAIL"
        print(
            f"[{tag}] {c['id']:28s} | {c['category']:20s} | hits={len(hits)} | top={top_score:.3f} | codes={returned_codes[:3]}"
            + (f" | {'; '.join(reasons)}" if reasons else "")
        )

    print(f"\n=== SUMMARY: {passed}/{total} PASSED ({(passed / max(1, total)) * 100:.1f}%) ===")
    if pos_scores:
        print(f"Positive top_score min={min(pos_scores):.3f}, avg={sum(pos_scores)/len(pos_scores):.3f}, max={max(pos_scores):.3f}")
    if neg_scores:
        print(f"Abstention top_score max={max(neg_scores):.3f}")
    return 0 if passed == total else 1


REFUSAL_RE = re.compile(r"(chưa|không) (có )?(đủ|tìm thấy)|(chưa|không) (có|nêu|đề cập|quy định)[^.]{0,40}thông tin", re.IGNORECASE)


def _norm(text: str) -> str:
    text = re.sub(r"[*_`]", "", text.lower())
    text = re.sub(r"(?<=\d)[.,](?=\d{3}\b)", "", text)  # 1.000.000 = 1,000,000
    return re.sub(r"\s+", " ", text)


def _has(text: str, fact: List[str]) -> bool:
    """A fact is a list of accepted wordings; digits must not continue ("5 phút" is not in "15 phút")."""
    return any(re.search(rf"(?<!\d){re.escape(_norm(wording))}(?!\d)", _norm(text)) for wording in fact)


CONTRADICTIONS = {"figure", "other_figure", "negation"}  # shown red in the chat


def grade_answer(case: Dict[str, Any], answer: str, hits: List[Dict[str, Any]], citations: List[Dict[str, Any]]) -> Dict[str, bool]:
    leaked = any(code.lower() in answer.lower() for code in case.get("forbidden_doc_codes") or [])
    invented = any(_has(answer, f) for f in case.get("must_not_include") or [])
    if case.get("should_abstain"):
        return {"abstained": (not citations or bool(REFUSAL_RE.search(answer[:250]))) and not invented and not leaked}
    facts = case["must_include"]
    stated = [f for f in facts if _has(answer, f)]
    return {
        "retrieved": all(any(_has(h["full_content"], f) for h in hits) for f in facts),
        "correct": len(stated) == len(facts) and not invented and not leaked,
        "cited": bool(stated) and all(any(_has(c["quote"], f) for c in citations) for f in stated),
        "consistent": bool(citations) and not any(c["issue"] in CONTRADICTIONS for c in citations),
    }


@contextmanager
def _recording_hits() -> Iterator[List[Dict[str, Any]]]:
    """Collect the passages searches return: answers only carry the ones they cite."""
    from services import citation_service, agent_service, kb_qa_service

    seen: List[Dict[str, Any]] = []
    original = citation_service.build_citations

    def recording(answer: str, hits: List[Dict[str, Any]], question: str = "") -> Any:
        seen.extend(hits)
        return original(answer, hits, question=question)

    modules = (agent_service, kb_qa_service)
    for module in modules:
        module.build_citations = recording
    try:
        yield seen
    finally:
        for module in modules:
            module.build_citations = original


def _kb_target() -> Callable[[Dict[str, Any], str], Dict[str, Any]]:
    from services.copilot_service import AICopilotService, PolicyRAG
    from services.kb_qa_service import KbQaService

    svc = KbQaService(ai_svc=AICopilotService(PolicyRAG()))

    def ask(case: Dict[str, Any], trace_id: str) -> Dict[str, Any]:
        res = svc.answer_question(query=case["question"], user=_eval_user(case), trace_id=trace_id)
        if res["status"] != "OK":
            raise RuntimeError(res.get("error") or "unavailable")
        # On an LLM error the service quotes search snippets, which is not an answer to grade
        if res["answer"].startswith("Dựa trên các tài liệu phù hợp nhất"):
            raise RuntimeError("LLM error, answered from search snippets")
        return res

    return ask


def _agent_target() -> Callable[[Dict[str, Any], str], Dict[str, Any]]:
    from services.agent_service import VietABankAgentService
    from services.copilot_service import AICopilotService, PolicyRAG
    from services.c360_service import DataService

    rag = PolicyRAG()
    svc = VietABankAgentService(DataService(), rag, AICopilotService(rag))

    def ask(case: Dict[str, Any], trace_id: str) -> Dict[str, Any]:
        res = svc.run_turn(
            question=case["question"], username=case["user"], agent_id=case.get("agent_id") or "general_rm",
            active_cif=None, history=[], enabled_tools=None, session_id=trace_id, trace_id=trace_id,
        )
        if "GEMINI" not in res["trace"]["stats"]["ai_mode"]:
            raise RuntimeError("LLM error, answered by the local fallback")
        return res

    return ask


def _eval_user(case: Dict[str, Any]) -> Dict[str, Any]:
    return {"username": case["user"], "role_name": case["role"], "org_unit_codes": case["depts"], "can_read_confidential": case["conf"]}


def run_answer_eval(dataset_path: Path, target: str, pause: float) -> int:
    cases: List[Dict[str, Any]] = json.loads(dataset_path.read_text(encoding="utf-8"))
    ask = _agent_target() if target == "agent" else _kb_target()
    run_id = uuid.uuid4().hex[:8]
    totals: Dict[str, List[bool]] = {}
    passed, errors, seconds = 0, 0, []
    issues: Counter[str] = Counter()
    print(f"=== KBM GOLDEN ANSWER EVAL · {target} ({len(cases)} cases) ===\n")
    for i, c in enumerate(cases):
        if i:
            time.sleep(pause)
        t0 = time.perf_counter()
        try:
            with _recording_hits() as hits:
                res = ask(c, f"eval_{run_id}_{c['id']}")
        except Exception as exc:  # one failed call must not hide the other results
            errors += 1
            print(f"[ERROR] {c['id']}: {exc}")
            continue
        seconds.append(time.perf_counter() - t0)
        answer, citations = str(res.get("answer") or ""), res.get("citations") or []
        grades = grade_answer(c, answer, hits, citations)
        issues.update(x["issue"] or "verified" for x in citations)
        for x in citations:
            if x["issue"]:
                print(f"  {x['issue']}: {x['claim'][:200]!r}\n    source: {x['quote'][:200]!r}")
        for name, ok in grades.items():
            totals.setdefault(name, []).append(ok)
        ok = all(grades.values())
        passed += ok
        failed = [name for name, value in grades.items() if not value]
        print(f"[{'PASS' if ok else 'FAIL'}] {c['id']:28s} | {seconds[-1]:5.1f}s" + (f" | failed: {', '.join(failed)}" if failed else ""))
        if not ok:
            print(f"       answer: {re.sub(chr(10), ' ', answer)[:400]}")
            print(f"       hits: {[(h.get('doc_code'), h.get('page')) for h in hits]}")
            print(f"       quotes: {[(x['index'], x['issue'], x['claim'][:120], x['quote'][:120]) for x in citations]}")

    print(f"\n=== SUMMARY: {passed}/{len(cases)} PASSED, {errors} not graded because the call failed ===")
    for name, results in totals.items():
        print(f"{name:10s} {sum(results)}/{len(results)}")
    print(f"citations  {dict(issues)}")
    if seconds:
        print(f"latency    median {sorted(seconds)[len(seconds) // 2]:.1f}s, max {max(seconds):.1f}s")
    return 0 if passed == len(cases) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Golden Eval for VietABank KBM RAG")
    parser.add_argument("--mode", choices=["retrieval", "answers"], default="retrieval")
    parser.add_argument("--target", choices=["kb", "agent"], default="kb", help="Which assistant answers in --mode answers")
    parser.add_argument("--dataset", default="", help="Defaults to the golden dataset of the chosen mode")
    parser.add_argument("--pause", type=float, default=5.0, help="Seconds between questions in --mode answers, to stay under the Gemini rate limit")
    parser.add_argument("--kbm-url", default="", help="Override KBM_BASE_URL (e.g. http://127.0.0.1:8100)")
    args = parser.parse_args()
    if args.kbm_url:
        import services.kbm_client as _kc
        _kc.KBM_BASE_URL = args.kbm_url.rstrip("/")
    here = Path(__file__).resolve().parent
    if args.mode == "answers":
        return run_answer_eval(Path(args.dataset or here / "golden_answer_dataset.json"), args.target, args.pause)
    return run_retrieval_eval(Path(args.dataset or here / "golden_kbm_dataset.json"))


if __name__ == "__main__":
    raise SystemExit(main())
