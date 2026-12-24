"""AI performance funnel and proposal drill-down."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

from app.modules.audit.service import AuditService
from app.modules.customers.gold import GoldRepository
from app.modules.identity.grants import GrantService
from services.c360_enrichment import make_csv_bytes
from services.db import pg_connect


class AiPerformanceService:
    def __init__(self, grants: GrantService, audit: AuditService, gold: GoldRepository) -> None:
        self.grants = grants
        self.audit = audit
        self.gold = gold

    def _build_ai_performance_context(
        self,
        username: str,
        date_range: str = "30d",
        branch_filter: str = "ALL",
        product_code: str = "ALL",
        segment: str = "ALL",
    ) -> Dict[str, Any]:
        grant = self.grants.get_grant(username)
        all_rows = self.gold.rows()
        visible_rows = all_rows if grant["branch_id"] == "ALL" else [r for r in all_rows if r["branch_id"] == grant["branch_id"]]
        branches = sorted({(r["branch_id"], r["branch_name"]) for r in visible_rows})

        rows = [r for r in visible_rows if r["branch_id"] == branch_filter] if branch_filter != "ALL" else visible_rows
        if segment and segment != "ALL":
            rows = [r for r in rows if str(r.get("segment") or "") == segment]
        visible_cifs = {str(r["cif"]): r for r in rows}

        with pg_connect() as conn:
            offers = [dict(r) for r in conn.execute("SELECT * FROM offer_history").fetchall()]
            leads = [dict(r) for r in conn.execute("SELECT * FROM leads").fetchall()]
            telemetry_all = [dict(r) for r in conn.execute("SELECT * FROM ai_telemetry").fetchall()]
            notes_all = [dict(r) for r in conn.execute("SELECT cif, interaction_date, created_at FROM smart_notes").fetchall()]
            rec_feedbacks = [
                dict(r)
                for r in conn.execute("SELECT * FROM recommendation_feedback ORDER BY created_at DESC").fetchall()
            ]
            alerts_all = [
                dict(r)
                for r in conn.execute("SELECT * FROM rm_alerts ORDER BY created_at DESC").fetchall()
            ]

        offers = [o for o in offers if str(o["cif"]) in visible_cifs]
        leads = [l for l in leads if str(l["cif"]) in visible_cifs]
        rec_feedbacks = [f for f in rec_feedbacks if str(f["cif"]) in visible_cifs]
        alerts_scoped = [a for a in alerts_all if str(a["cif"]) in visible_cifs]

        def _parse_date(val: Any):
            if val is None:
                return None
            if hasattr(val, "year") and hasattr(val, "month") and hasattr(val, "day"):
                return val.date() if isinstance(val, datetime) else val
            s = str(val).strip()[:10]
            try:
                return datetime.strptime(s, "%Y-%m-%d").date()
            except Exception:
                return None

        stage_rank_map = {
            "GENERATED": 1,
            "RM_ACCEPTED": 2,
            "CONTACTED": 3,
            "INTERESTED": 4,
            "SUBMITTED": 5,
            "CONVERTED": 6,
        }
        lead_status_to_stage = {
            "NEW": "GENERATED",
            "CONFIRMED_BY_RM": "RM_ACCEPTED",
            "CLOSED": "RM_ACCEPTED",
            "CONTACTED": "CONTACTED",
            "INTERESTED": "INTERESTED",
            "SUBMITTED": "SUBMITTED",
            "CONVERTED": "CONVERTED",
            "REVERSED": "SUBMITTED",  # Reversal preserves pre-conversion funnel stages, excludes from CONVERTED & revenue
        }

        prod_rev_totals: Dict[str, List[float]] = {}
        for o in offers:
            rv = float(o.get("revenue_vnd") or 0)
            if rv > 0:
                prod_rev_totals.setdefault(str(o.get("product_code") or ""), []).append(rv)
        avg_prod_rev = {k: sum(v) / len(v) for k, v in prod_rev_totals.items() if v}

        leads_by_id = {str(l.get("lead_id")): l for l in leads if l.get("lead_id")}
        linked_lead_ids: set = set()

        all_events: List[Dict[str, Any]] = []
        for o in offers:
            lid = str(o.get("lead_id") or "")
            stage = str(o.get("funnel_stage") or "").upper()
            if stage not in stage_rank_map:
                st_fb = str(o.get("response_status") or "").upper()
                stage = (
                    "CONVERTED" if st_fb in ("CONVERTED", "ACCEPTED")
                    else "SUBMITTED" if st_fb == "SUBMITTED"
                    else "INTERESTED" if st_fb == "INTERESTED"
                    else "GENERATED"
                )
            rev = float(o.get("revenue_vnd") or 0)
            status = str(o.get("response_status") or "").upper()
            tx_ref = ""
            if lid and lid in leads_by_id:
                linked_lead_ids.add(lid)
                ld = leads_by_id[lid]
                ld_st = str(ld.get("status") or "").upper()
                tx_ref = str(ld.get("transaction_ref") or "")
                if ld_st == "REVERSED":
                    stage = "SUBMITTED"
                    status = "REVERSED"
                    rev = 0.0
                else:
                    ld_stage = lead_status_to_stage.get(ld_st, stage)
                    if stage_rank_map.get(ld_stage, 1) > stage_rank_map.get(stage, 1):
                        stage = ld_stage
                    if float(ld.get("revenue_vnd") or 0) > rev:
                        rev = float(ld.get("revenue_vnd") or 0)
            dt = _parse_date(o.get("offer_date"))
            cust = visible_cifs.get(str(o["cif"])) or {}
            all_events.append({
                "proposal_id": f"DX-{o.get('offer_id')}",
                "lead_id": lid or None,
                "cif": str(o["cif"]),
                "full_name": cust.get("full_name") or f"CIF {o['cif']}",
                "segment": cust.get("segment") or "Mass",
                "date": dt,
                "date_str": dt.strftime("%Y-%m-%d") if dt else "",
                "product_code": str(o.get("product_code") or "VAB_TD_ONLINE"),
                "product_name": str(o.get("product_name") or o.get("product_code") or "Sản phẩm"),
                "rm_name": o.get("rm_name") or cust.get("rm_name") or "Chưa phân công",
                "branch_id": o.get("branch_id") or cust.get("branch_id") or "",
                "stage": stage,
                "rank": stage_rank_map.get(stage, 1),
                "status": status,
                "transaction_ref": tx_ref,
                "revenue_vnd": rev if stage == "CONVERTED" else 0.0,
                "propensity_score": float(o["propensity_score"]) if o.get("propensity_score") is not None else None,
            })

        for l in leads:
            lid = str(l.get("lead_id") or "")
            if lid and lid in linked_lead_ids:
                continue
            ld_status = str(l.get("status") or "NEW").upper()
            stage = lead_status_to_stage.get(ld_status, "RM_ACCEPTED")
            code = str(l.get("product_code") or "VAB_VISA_PLATINUM")
            rev = 0.0 if ld_status == "REVERSED" else float(l.get("revenue_vnd") or 0)
            if stage == "CONVERTED" and rev <= 0:
                rev = float(avg_prod_rev.get(code, 0.0))
            dt = _parse_date(l.get("created_at"))
            cust = visible_cifs.get(str(l["cif"])) or {}
            all_events.append({
                "proposal_id": lid,
                "lead_id": lid,
                "cif": str(l["cif"]),
                "full_name": l.get("full_name") or cust.get("full_name") or f"CIF {l['cif']}",
                "segment": cust.get("segment") or "Mass",
                "date": dt,
                "date_str": dt.strftime("%Y-%m-%d") if dt else "",
                "product_code": code,
                "product_name": str(l.get("product_name") or code),
                "rm_name": l.get("rm_name") or cust.get("rm_name") or "Chưa phân công",
                "branch_id": l.get("branch_id") or cust.get("branch_id") or "",
                "stage": stage,
                "rank": stage_rank_map.get(stage, 2),
                "status": ld_status,
                "transaction_ref": str(l.get("transaction_ref") or ""),
                "revenue_vnd": rev if stage == "CONVERTED" else 0.0,
                "propensity_score": float(l["propensity_score"]) if l.get("propensity_score") is not None else None,
            })

        available_products = sorted(
            {(e["product_code"], e["product_name"]) for e in all_events},
            key=lambda x: x[1],
        )
        seg_rank = {"Priority": 0, "Affluent": 1, "SME": 2, "Mass": 3}
        available_segments = sorted(
            {str(r.get("segment") or "Mass") for r in visible_rows},
            key=lambda s: (seg_rank.get(s, 99), s),
        )

        events = (
            [e for e in all_events if e["product_code"] == product_code]
            if (product_code and product_code != "ALL")
            else all_events
        )

        dated_events = [e["date"] for e in all_events if e["date"] is not None]
        anchor_date = max(dated_events) if dated_events else datetime.now().date()
        min_date = min(dated_events) if dated_events else anchor_date

        window_days_map = {"7d": 7, "30d": 30, "90d": 90}
        window_days = window_days_map.get(date_range)

        if window_days:
            cur_start = anchor_date - timedelta(days=window_days - 1)
            prev_end = cur_start - timedelta(days=1)
            prev_start = prev_end - timedelta(days=window_days - 1)
            cur_events = [e for e in events if e["date"] and cur_start <= e["date"] <= anchor_date]
            prev_events = [e for e in events if e["date"] and prev_start <= e["date"] <= prev_end]
            period_label = f"{cur_start.strftime('%d/%m/%Y')} · {anchor_date.strftime('%d/%m/%Y')}"
            compare_label = f"vs {prev_start.strftime('%d/%m')}–{prev_end.strftime('%d/%m')}"
        else:
            cur_start = min_date
            cur_events = list(events)
            prev_events = []
            period_label = f"{min_date.strftime('%d/%m/%Y')} · {anchor_date.strftime('%d/%m/%Y')}"
            compare_label = "toàn kỳ"

        telemetry = [
            t for t in telemetry_all
            if (
                (t.get("cif") and str(t["cif"]) in visible_cifs)
                or (not t.get("cif") and branch_filter == "ALL" and grant["branch_id"] == "ALL")
            )
            and (not window_days or ((_parse_date(t.get("created_at")) or anchor_date) >= cur_start))
        ]
        notes_cnt = sum(
            1 for n in notes_all
            if str(n.get("cif") or "") in visible_cifs
            and (not window_days or ((_parse_date(n.get("interaction_date") or n.get("created_at")) or anchor_date) >= cur_start))
        )

        return {
            "grant": grant,
            "rows": rows,
            "branches": branches,
            "available_products": [{"code": c, "name": n} for c, n in available_products],
            "available_segments": available_segments,
            "cur_events": cur_events,
            "prev_events": prev_events,
            "cur_start": cur_start,
            "anchor_date": anchor_date,
            "window_days": window_days,
            "period_label": period_label,
            "compare_label": compare_label,
            "telemetry": telemetry,
            "notes_cnt": notes_cnt,
            "rec_feedbacks": rec_feedbacks,
            "alerts_scoped": alerts_scoped,
        }

    def get_ai_performance(
        self,
        username: str,
        date_range: str = "30d",
        branch_filter: str = "ALL",
        product_code: str = "ALL",
        segment: str = "ALL",
    ) -> Dict[str, Any]:
        ctx = self._build_ai_performance_context(
            username=username,
            date_range=date_range,
            branch_filter=branch_filter,
            product_code=product_code,
            segment=segment,
        )
        grant = ctx["grant"]
        rows = ctx["rows"]
        branches = ctx["branches"]
        cur_events = ctx["cur_events"]
        prev_events = ctx["prev_events"]
        cur_start = ctx["cur_start"]
        anchor_date = ctx["anchor_date"]
        window_days = ctx["window_days"]
        period_label = ctx["period_label"]
        compare_label = ctx["compare_label"]
        telemetry = ctx["telemetry"]
        notes_cnt = ctx["notes_cnt"]
        rec_feedbacks = ctx["rec_feedbacks"]
        alerts_scoped = ctx["alerts_scoped"]

        def _summarize(ev_list: List[Dict[str, Any]]) -> Dict[str, Any]:
            tot = len(ev_list)
            acc = sum(1 for e in ev_list if e["rank"] >= 2)
            cont = sum(1 for e in ev_list if e["rank"] >= 3)
            intr = sum(1 for e in ev_list if e["rank"] >= 4)
            sub = sum(1 for e in ev_list if e["rank"] >= 5)
            conv = sum(1 for e in ev_list if e["rank"] >= 6)
            rev = sum(float(e["revenue_vnd"] or 0) for e in ev_list)
            scored = [e for e in ev_list if e["propensity_score"] is not None]
            if scored:
                correct = sum(
                    1 for e in scored
                    if (e["propensity_score"] >= 0.5 and e["rank"] >= 4)
                    or (e["propensity_score"] < 0.5 and e["rank"] < 4)
                )
                acc_model = round((correct / len(scored)) * 100, 1)
            else:
                acc_model = 0.0
            return {
                "total": tot,
                "acc": acc,
                "cont": cont,
                "intr": intr,
                "sub": sub,
                "conv": conv,
                "rev": rev,
                "acc_rate": round(acc / tot * 100, 1) if tot else 0.0,
                "int_rate": round(intr / tot * 100, 1) if tot else 0.0,
                "conv_rate": round(conv / tot * 100, 1) if tot else 0.0,
                "model_acc": acc_model,
                "scored_cnt": len(scored),
            }

        cur_s = _summarize(cur_events)
        prev_s = _summarize(prev_events)

        def _fmt_rel_delta(curr: float, prev: float) -> str:
            if prev <= 0:
                return ""
            diff = round(((curr - prev) / prev) * 100, 1)
            return f"{'+' if diff >= 0 else ''}{diff}%"

        def _fmt_pp_delta(curr: float, prev: float, has_prev: bool) -> str:
            if not has_prev:
                return ""
            diff = round(curr - prev, 1)
            return f"{'+' if diff >= 0 else ''}{diff}%"

        has_prev = prev_s["total"] > 0
        generated = cur_s["total"]
        rm_accepted = cur_s["acc"]
        contacted = cur_s["cont"]
        interested = cur_s["intr"]
        submitted = cur_s["sub"]
        converted = cur_s["conv"]
        total_ai_rev = cur_s["rev"]
        rm_acc_rate = cur_s["acc_rate"]
        cust_int_rate = cur_s["int_rate"]
        conv_rate = cur_s["conv_rate"]
        accuracy = cur_s["model_acc"]

        prod_colors = {
            "VAB_VISA_PLATINUM": ("#1e4485", "#e8effa", "💳"),
            "VAB_TD_RENEWAL_VIP": ("#0f9d68", "#e3f6ee", "🏦"),
            "VAB_CREDIT_LIMIT_UP": ("#ec2227", "#fdecec", "📈"),
            "VAB_VISA_CLASSIC": ("#6d48c7", "#efeafc", "💎"),
            "VAB_TD_ONLINE": ("#0d9488", "#dff5f2", "💰"),
            "VAB_CASA_GROWTH": ("#0d9488", "#dff5f2", "🏦"),
            "VAB_LOAN_FLEX": ("#bd7d10", "#fbeccd", "📑"),
            "VAB_CONSUMER_LOAN": ("#bd7d10", "#fbeccd", "📑"),
            "VAB_BANCASSURANCE": ("#7c4dc4", "#f0e8fa", "🛡️"),
        }

        prod_stats: Dict[str, Dict[str, Any]] = {}
        for e in cur_events:
            code = e["product_code"]
            if code not in prod_stats:
                c_fg, c_bg, icon = prod_colors.get(code, ("#1e4485", "#e8effa", "⭐"))
                prod_stats[code] = {
                    "code": code,
                    "name": e["product_name"],
                    "recs": 0,
                    "converted": 0,
                    "revenue": 0.0,
                    "color": c_fg,
                    "bg": c_bg,
                    "icon": icon,
                }
            prod_stats[code]["recs"] += 1
            if e["rank"] >= 6:
                prod_stats[code]["converted"] += 1
                prod_stats[code]["revenue"] += e["revenue_vnd"]

        top_recommendations: List[Dict[str, Any]] = []
        for ps in prod_stats.values():
            top_recommendations.append({
                **ps,
                "conv_rate": round(ps["converted"] / max(ps["recs"], 1) * 100, 1),
            })
        top_recommendations.sort(key=lambda x: (-x["revenue"], -x["conv_rate"]))

        revenue_by_product = [
            {
                "name": p["name"],
                "code": p["code"],
                "revenue": p["revenue"],
                "percent": round(p["revenue"] / max(total_ai_rev, 1) * 100, 1) if total_ai_rev > 0 else 0.0,
                "color": p["color"],
            }
            for p in top_recommendations
            if p["revenue"] > 0
        ]

        rm_perf_map: Dict[str, Dict[str, Any]] = {}
        for e in cur_events:
            rm = e["rm_name"]
            if rm not in rm_perf_map:
                rm_perf_map[rm] = {"rm_name": rm, "branch_id": e["branch_id"], "recs": 0, "converted": 0}
            rm_perf_map[rm]["recs"] += 1
            if e["rank"] >= 6:
                rm_perf_map[rm]["converted"] += 1

        all_rms = []
        for idx, rp in enumerate(sorted(rm_perf_map.values(), key=lambda x: (-(x["converted"] / max(x["recs"], 1)), -x["converted"])), 1):
            all_rms.append({
                "no": idx,
                "rm_name": rp["rm_name"],
                "branch_id": rp["branch_id"],
                "recs": rp["recs"],
                "converted": rp["converted"],
                "conv_rate": round(rp["converted"] / max(rp["recs"], 1) * 100, 1),
            })
        top_rms = all_rms[:6]

        # Real Conversion Rate Trend grouped by real DB dates
        conversion_trend: List[Dict[str, Any]] = []
        if window_days == 7:
            for i in range(7):
                day = cur_start + timedelta(days=i)
                evs = [e for e in cur_events if e["date"] == day]
                c_cnt = sum(1 for e in evs if e["rank"] >= 6)
                conversion_trend.append({
                    "label": day.strftime("%d/%m"),
                    "value": round(c_cnt / len(evs) * 100, 1) if evs else 0.0,
                    "recs": len(evs),
                    "converted": c_cnt,
                })
        elif window_days in (30, 90):
            step = 5 if window_days == 30 else 15
            buckets = window_days // step
            for i in range(buckets):
                b_start = cur_start + timedelta(days=i * step)
                b_end = anchor_date if i == buckets - 1 else b_start + timedelta(days=step - 1)
                evs = [e for e in cur_events if e["date"] and b_start <= e["date"] <= b_end]
                c_cnt = sum(1 for e in evs if e["rank"] >= 6)
                conversion_trend.append({
                    "label": b_end.strftime("%d/%m"),
                    "value": round(c_cnt / len(evs) * 100, 1) if evs else 0.0,
                    "recs": len(evs),
                    "converted": c_cnt,
                })
        else:
            month_buckets: Dict[str, List[Dict[str, Any]]] = {}
            for e in cur_events:
                if not e["date"]:
                    continue
                mk = e["date"].strftime("%Y-%m")
                month_buckets.setdefault(mk, []).append(e)
            for mk in sorted(month_buckets.keys()):
                evs = month_buckets[mk]
                c_cnt = sum(1 for e in evs if e["rank"] >= 6)
                yyyy, mm = mk.split("-")
                conversion_trend.append({
                    "label": f"{mm}/{yyyy}",
                    "value": round(c_cnt / len(evs) * 100, 1) if evs else 0.0,
                    "recs": len(evs),
                    "converted": c_cnt,
                })

        avg_latency = round(sum(int(t.get("latency_ms") or 0) for t in telemetry) / len(telemetry)) if telemetry else 0
        suppressed_blocked = sum(1 for r in rows if r["sales_suppressed"] == 1)

        recs_delta = _fmt_rel_delta(generated, prev_s["total"])
        acc_delta = _fmt_pp_delta(rm_acc_rate, prev_s["acc_rate"], has_prev)
        int_delta = _fmt_pp_delta(cust_int_rate, prev_s["int_rate"], has_prev)
        conv_delta = _fmt_pp_delta(conv_rate, prev_s["conv_rate"], has_prev)
        rev_delta = _fmt_rel_delta(total_ai_rev, prev_s["rev"])
        model_delta = _fmt_pp_delta(accuracy, prev_s["model_acc"], prev_s["scored_cnt"] > 0)

        kpis = [
            {"key": "recs", "label": "Đề xuất đã tạo", "value": f"{generated:,}", "unit": "", "base": f"{len(telemetry)} lượt AI · {notes_cnt} Smart Notes", "delta": recs_delta, "compare": compare_label, "color": "#1e4485", "bg": "#e8effa"},
            {"key": "accept", "label": "Tỷ lệ RM tiếp nhận", "value": f"{rm_acc_rate}", "unit": "%", "base": f"{rm_accepted:,} / {generated:,}", "delta": acc_delta, "compare": compare_label, "color": "#1e4485", "bg": "#e8effa"},
            {"key": "interest", "label": "Tỷ lệ KH quan tâm", "value": f"{cust_int_rate}", "unit": "%", "base": f"{interested:,} / {generated:,}", "delta": int_delta, "compare": compare_label, "color": "#6d48c7", "bg": "#efeafc"},
            {"key": "conv", "label": "Tỷ lệ chuyển đổi", "value": f"{conv_rate}", "unit": "%", "base": f"{converted:,} / {generated:,}", "delta": conv_delta, "compare": compare_label, "color": "#ec2227", "bg": "#fdecec"},
            {"key": "rev", "label": "Doanh thu từ AI", "value": f"{total_ai_rev / 1e9:.2f}", "unit": "tỷ VND", "base": f"Độ trễ TB: {avg_latency} ms" if avg_latency else "Từ dữ liệu chốt thực tế", "delta": rev_delta, "compare": compare_label, "color": "#0f9d68", "bg": "#e3f6ee"},
            {"key": "acc", "label": "Độ chính xác mô hình", "value": f"{accuracy}", "unit": "%", "base": f"Chặn bán an toàn: {suppressed_blocked} ca", "delta": model_delta, "compare": "Propensity Score", "color": "#0d9488", "bg": "#dff5f2"},
        ]

        denom = max(generated, 1)
        funnel = [
            {"stage_key": "GENERATED", "stage": "Đề xuất tạo ra", "value": generated, "percent": 100.0 if generated else 0.0, "color": "#1e4485"},
            {"stage_key": "RM_ACCEPTED", "stage": "RM tiếp nhận", "value": rm_accepted, "percent": round(rm_accepted / denom * 100, 1), "color": "#2563eb"},
            {"stage_key": "CONTACTED", "stage": "Đã liên hệ KH", "value": contacted, "percent": round(contacted / denom * 100, 1), "color": "#0284c7"},
            {"stage_key": "INTERESTED", "stage": "KH quan tâm", "value": interested, "percent": round(interested / denom * 100, 1), "color": "#6d48c7"},
            {"stage_key": "SUBMITTED", "stage": "Đã nộp hồ sơ", "value": submitted, "percent": round(submitted / denom * 100, 1), "color": "#0f9d68"},
            {"stage_key": "CONVERTED", "stage": "Chốt thành công", "value": converted, "percent": round(converted / denom * 100, 1), "color": "#ec2227"},
        ]

        pos_fb = sum(1 for t in telemetry if int(t.get("feedback") or 0) > 0)
        neg_fb = sum(1 for t in telemetry if int(t.get("feedback") or 0) < 0)

        # Aggregate live Rejected Reasons & Follow-up loop
        rejected_rows = [f for f in rec_feedbacks if str(f.get("action_type")).upper() == "REJECTED"]
        followup_rows = [f for f in rec_feedbacks if str(f.get("action_type")).upper() == "FOLLOW_UP"]
        rejected_offers = sum(1 for e in cur_events if e["status"] == "REJECTED")

        best_prod = top_recommendations[0] if top_recommendations else None
        key_insights = [
            {
                "tone": "success" if not conv_delta.startswith("-") else "warning",
                "title": f"Chuyển đổi {conv_rate}%{f' ({conv_delta})' if conv_delta else ''}",
                "desc": f"{converted}/{generated} đề xuất chốt thành công ({period_label}).",
            },
            {
                "tone": "info",
                "title": f"RM tiếp nhận {rm_acc_rate}% ({rm_accepted}/{generated})",
                "desc": f"Đã liên hệ {contacted} KH, {submitted} hồ sơ đã nộp.",
            },
            {
                "tone": "info",
                "title": f"Dẫn đầu: {best_prod['name'] if best_prod else '—'}",
                "desc": (
                    f"Chốt {best_prod['converted']}/{best_prod['recs']} ({best_prod['conv_rate']}%), doanh thu {best_prod['revenue']/1e9:.2f} tỷ."
                    if best_prod
                    else "Chưa phát sinh giao dịch chốt."
                ),
            },
            {
                "tone": "warning",
                "title": f"Doanh thu AI {total_ai_rev / 1e9:.2f} tỷ{f' ({rev_delta})' if rev_delta else ''}",
                "desc": f"Độ chính xác Propensity đạt {accuracy}% trên {cur_s['scored_cnt']} lượt chấm điểm.",
            },
            {
                "tone": "error",
                "title": f"{rejected_offers} đề xuất bị từ chối · {suppressed_blocked} ca chặn bán",
                "desc": "Theo dõi nhóm lý do từ chối bên dưới để tinh chỉnh mô hình.",
            },
        ]
        reason_counts: Dict[str, int] = {}
        for rf in rejected_rows:
            reason = (rf.get("reject_reason") or "Lý do khác").strip()
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
        total_rej = max(len(rejected_rows), 1)
        rejected_reasons = [
            {
                "reason": reason,
                "count": cnt,
                "percent": round(cnt / total_rej * 100, 1),
            }
            for reason, cnt in sorted(reason_counts.items(), key=lambda x: -x[1])
        ]

        # Alert handling performance
        alr_total = len(alerts_scoped)
        alr_handled = sum(1 for a in alerts_scoped if a.get("status") == "HANDLED")
        alr_unread = sum(1 for a in alerts_scoped if a.get("status") == "UNREAD")
        alert_stats = {
            "total": alr_total,
            "handled": alr_handled,
            "unread": alr_unread,
            "handling_rate": round(alr_handled / max(alr_total, 1) * 100, 1) if alr_total else 100.0,
        }

        return {
            "user": grant,
            "date_range": date_range,
            "period_label": period_label,
            "compare_label": compare_label,
            "branch_filter": branch_filter,
            "product_filter": product_code,
            "segment_filter": segment,
            "branches": [{"id": b[0], "name": b[1]} for b in branches],
            "filter_options": {
                "products": ctx["available_products"],
                "segments": ctx["available_segments"],
            },
            "kpis": kpis,
            "funnel": funnel,
            "conversion_trend": conversion_trend,
            "key_insights": key_insights,
            "top_recommendations": top_recommendations,
            "top_rms": top_rms,
            "all_rms": all_rms,
            "revenue_by_product": revenue_by_product,
            "total_revenue_bn": round(total_ai_rev / 1e9, 2),
            "rejected_reasons": rejected_reasons,
            "rejected_count": len(rejected_rows),
            "followup_count": len(followup_rows),
            "recent_feedback": rec_feedbacks[:8],
            "alert_stats": alert_stats,
            "feedback_summary": {
                "positive": pos_fb,
                "negative": neg_fb,
                "total": pos_fb + neg_fb,
                "satisfaction_rate": round(pos_fb / max(pos_fb + neg_fb, 1) * 100, 1) if (pos_fb + neg_fb) > 0 else 0.0,
            },
        }

    def get_ai_performance_proposals(
        self,
        username: str,
        date_range: str = "30d",
        branch_filter: str = "ALL",
        product_code: str = "ALL",
        segment: str = "ALL",
        stage: str = "ALL",
        rm_name: str = "ALL",
        search: str = "",
    ) -> Dict[str, Any]:
        """Exact 1-to-1 drill-down behind AI Performance KPIs, Funnel stages, Products, and RMs."""
        ctx = self._build_ai_performance_context(
            username=username,
            date_range=date_range,
            branch_filter=branch_filter,
            product_code=product_code,
            segment=segment,
        )
        stage_min_rank = {
            "ALL": 1,
            "GENERATED": 1,
            "RM_ACCEPTED": 2,
            "CONTACTED": 3,
            "INTERESTED": 4,
            "SUBMITTED": 5,
            "CONVERTED": 6,
        }
        min_rank = stage_min_rank.get(str(stage or "ALL").upper(), 1)
        q = search.strip().lower()
        items: List[Dict[str, Any]] = []
        for e in ctx["cur_events"]:
            if e["rank"] < min_rank:
                continue
            if rm_name and rm_name != "ALL" and e["rm_name"] != rm_name:
                continue
            if q:
                hay = f"{e['proposal_id']} {e.get('lead_id') or ''} {e['cif']} {e['full_name']} {e['product_name']} {e['rm_name']} {e.get('transaction_ref') or ''}".lower()
                if q not in hay:
                    continue
            items.append({
                "proposal_id": e["proposal_id"],
                "lead_id": e["lead_id"],
                "cif": e["cif"],
                "full_name": e["full_name"],
                "segment": e["segment"],
                "branch_id": e["branch_id"],
                "rm_name": e["rm_name"],
                "product_code": e["product_code"],
                "product_name": e["product_name"],
                "date": e["date_str"],
                "stage": e["stage"],
                "status": e["status"],
                "transaction_ref": e["transaction_ref"],
                "revenue_vnd": e["revenue_vnd"],
                "propensity_score": round(e["propensity_score"] * 100, 1) if e["propensity_score"] is not None else None,
            })
        items.sort(key=lambda x: (x["date"], x["revenue_vnd"]), reverse=True)
        return {
            "period_label": ctx["period_label"],
            "stage": str(stage or "ALL").upper(),
            "total": len(items),
            "total_revenue_vnd": sum(float(x["revenue_vnd"] or 0) for x in items),
            "items": items,
        }

    def export_ai_performance_csv(
        self, username: str, date_range: str = "7d", branch_id: str = "ALL"
    ) -> bytes:
        ai = self.get_ai_performance(username, date_range=date_range, branch_filter=branch_id)
        self.audit.log_audit(username, "EXPORT_AI_PERFORMANCE", None, f"Xuất báo cáo AI Performance ({date_range} · {branch_id})")
        headers = ["Nhóm", "Chỉ tiêu / Sản phẩm / RM", "Đề xuất", "Chốt", "Tỷ lệ (%)", "Doanh thu (VND)"]
        rows: List[List[Any]] = []
        for f in ai.get("funnel") or []:
            rows.append(["Phễu chuyển đổi", f["stage"], f["value"], "", f["percent"], ""])
        for p in ai.get("top_recommendations") or []:
            rows.append(["Sản phẩm AI", p["name"], p["recs"], p["converted"], p["conv_rate"], int(p["revenue"])])
        for rm in ai.get("top_rms") or []:
            rows.append(["Hiệu quả RM", f"{rm['rm_name']} ({rm['branch_id']})", rm["recs"], rm["converted"], rm["conv_rate"], ""])
        return make_csv_bytes(headers, rows)
