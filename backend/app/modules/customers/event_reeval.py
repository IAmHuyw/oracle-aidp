"""Event-driven & scheduled decision re-evaluation with idempotency and out-of-order safety (T11 / G02)."""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Any, Dict, List, Optional
from uuid import uuid4

from app.modules.customers.product_rules import PRODUCTS
from app.modules.customers.rule_registry import load_release
from services.db import pg_connect


logger = logging.getLogger(__name__)
LOCAL = ZoneInfo("Asia/Ho_Chi_Minh")


@asynccontextmanager
async def scheduled_reevaluation(service):
    seconds = int(os.getenv("C360_SWEEP_SECONDS", "60"))
    stop = asyncio.Event()

    async def worker():
        while not stop.is_set():
            try:
                await asyncio.to_thread(service.run_scheduled_sweep)
            except Exception:
                logger.exception("Scheduled C360 sweep failed")
            try:
                await asyncio.wait_for(stop.wait(), timeout=seconds)
            except asyncio.TimeoutError:
                continue

    task = asyncio.create_task(worker()) if seconds > 0 else None
    try:
        yield
    finally:
        stop.set()
        if task:
            await task


def ensure_event_reeval_schema(conn: Any) -> None:
    """Create event deduplication log and current-decision materialized cache (with RLS)."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS c360_reeval_events (
            event_key TEXT PRIMARY KEY,
            cif TEXT NOT NULL,
            branch_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            event_time TIMESTAMPTZ NOT NULL,
            status TEXT NOT NULL,
            decision_id TEXT,
            previous_decision_id TEXT,
            outcome_action TEXT,
            outcome_offer_code TEXT,
            processed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_c360_reeval_events_cif ON c360_reeval_events (cif, processed_at DESC)"
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS c360_current_decisions (
            cif TEXT PRIMARY KEY,
            branch_id TEXT NOT NULL,
            decision_id TEXT,
            action_code TEXT NOT NULL,
            offer_code TEXT,
            last_event_key TEXT,
            last_event_time TIMESTAMPTZ NOT NULL,
            next_reeval_at TIMESTAMPTZ,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
        )
        """
    )
    conn.execute(
        "ALTER TABLE c360_current_decisions ALTER COLUMN decision_id DROP NOT NULL"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_c360_current_decisions_due ON c360_current_decisions (next_reeval_at) WHERE next_reeval_at IS NOT NULL"
    )
    conn.execute("""ALTER TABLE c360_current_decisions
                    ADD COLUMN IF NOT EXISTS release_id TEXT,
                    ADD COLUMN IF NOT EXISTS release_status TEXT""")
    for table in ("c360_reeval_events", "c360_current_decisions"):
        conn.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        scope = "(current_setting('app.branch_id', true) IN ('ALL', branch_id))"
        for verb, clause in (("SELECT", "USING"), ("INSERT", "WITH CHECK"), ("UPDATE", "USING")):
            policy = f"{table}_{verb.lower()}"
            conn.execute(f"DROP POLICY IF EXISTS {policy} ON {table}")
            if verb == "UPDATE":
                conn.execute(f"CREATE POLICY {policy} ON {table} FOR UPDATE USING {scope} WITH CHECK {scope}")
            else:
                conn.execute(f"CREATE POLICY {policy} ON {table} FOR {verb} {clause} {scope}")


def _compute_next_reeval(row: Dict[str, Any]) -> Optional[str]:
    """Identify the earliest scheduled time when this decision could become stale."""
    candidates: List[str] = []
    if row.get("next_maturity_date") is not None:
        due = datetime.fromisoformat(str(row["next_maturity_date"])[:10])
        window = (row.get("rule_release") or {}).get("parameters", {}).get("maturity_days")
        if window is not None:
            start = due - timedelta(days=window)
            today = datetime.fromisoformat(row["features"]["as_of"][:10])
            # Within the window, recompute urgency and the remaining days each morning.
            if due >= today:
                candidates.append(max(start, today + timedelta(days=1)).isoformat())
    if row.get("cooling_off_until"):
        candidates.append(str(row["cooling_off_until"]))
    if row.get("candidate_expires_at"):
        candidates.append(str(row["candidate_expires_at"]))
    offer = row.get("offer_details") or {}
    if offer.get("effective_to"):
        end = datetime.fromisoformat(str(offer["effective_to"])[:10]) + timedelta(days=1)
        candidates.append(end.isoformat())
    cp = row.get("contact_policy") or {}
    for sup in (cp.get("suppressed_products") or {}).values():
        if sup.get("until"):
            candidates.append(str(sup["until"]))
    instants = []
    for value in candidates:
        at = datetime.fromisoformat(value)
        if at.tzinfo is None:
            at = at.replace(tzinfo=LOCAL)
        instants.append(at.astimezone(timezone.utc))
    return min(instants).isoformat() if instants else None


def schedule_view(conn, row, decision_id):
    """Register deadlines even when this CIF has never received a write event."""
    due = _compute_next_reeval(row)
    release = row["rule_release"]
    code = row.get("next_best_offer_code")
    conn.execute("""
        INSERT INTO c360_current_decisions
            (cif, branch_id, decision_id, action_code, offer_code, last_event_time, next_reeval_at, release_id, release_status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (cif) DO UPDATE SET
            release_id = excluded.release_id, release_status = excluded.release_status,
            decision_id = excluded.decision_id, action_code = excluded.action_code,
            offer_code = excluded.offer_code, next_reeval_at = excluded.next_reeval_at, updated_at = clock_timestamp()
        WHERE c360_current_decisions.last_event_time <= excluded.last_event_time
    """, (row["cif"], row["branch_id"], decision_id, row["next_best_action"],
          code if code in PRODUCTS else None, row["features"]["as_of"], due, release["release_id"], release["status"]))


class EventReevaluationService:
    """Post-commit event processor and catch-up sweep for customer NBA/NBO decisions."""

    def __init__(self, gold: Any) -> None:
        self.gold = gold

    def dispatch_event(
        self,
        cif: str,
        event_type: str,
        event_key: str,
        *,
        event_time: Optional[datetime] = None,
        allow_sweep: bool = False,
    ) -> Dict[str, Any]:
        """Re-evaluate a single CIF safely after a committed domain write.

        - Idempotent on event_key (duplicate deliveries return SKIPPED_DUPLICATE).
        - Out-of-order safe: older event_time than last_event_time returns SKIPPED_STALE (unless scheduled sweep).
        - Always reads latest live DB state via gold.row(cif), so stale events can NEVER reopen sales.
        - Updates c360_current_decisions without polluting c360_decisions with unviewed RM recommendations.
        """
        cid = str(cif)
        ev_time = event_time or datetime.now(timezone.utc)
        if ev_time.tzinfo is None:
            ev_time = ev_time.replace(tzinfo=timezone.utc)

        with pg_connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"reeval:{cid}",))
            existing = conn.execute(
                "SELECT event_key, status, decision_id, outcome_action, outcome_offer_code FROM c360_reeval_events WHERE event_key = %s",
                (event_key,),
            ).fetchone()
            if existing:
                return {
                    "event_key": event_key,
                    "cif": cid,
                    "status": "SKIPPED_DUPLICATE",
                    "decision_id": existing["decision_id"],
                    "action_code": existing["outcome_action"],
                    "offer_code": existing["outcome_offer_code"],
                }

            current = conn.execute(
                "SELECT decision_id, last_event_key, branch_id, action_code, offer_code, last_event_time FROM c360_current_decisions WHERE cif = %s",
                (cid,),
            ).fetchone()

            if not allow_sweep and current and current["last_event_time"]:
                try:
                    last_dt = datetime.fromisoformat(str(current["last_event_time"]).replace(" ", "T"))
                    if last_dt.tzinfo is None:
                        last_dt = last_dt.replace(tzinfo=timezone.utc)
                    if ev_time < last_dt:
                        conn.execute(
                            """
                            INSERT INTO c360_reeval_events
                                (event_key, cif, branch_id, event_type, event_time, status,
                                 decision_id, previous_decision_id, outcome_action, outcome_offer_code)
                            VALUES (%s, %s, %s, %s, %s, 'SKIPPED_STALE', %s, %s, %s, %s)
                            """,
                            (
                                event_key,
                                cid,
                                current["branch_id"],
                                event_type,
                                ev_time,
                                current["decision_id"],
                                current["decision_id"],
                                current["action_code"],
                                current["offer_code"],
                            ),
                        )
                        conn.commit()
                        return {
                            "event_key": event_key,
                            "cif": cid,
                            "status": "SKIPPED_STALE",
                            "decision_id": current["decision_id"],
                            "action_code": current["action_code"],
                            "offer_code": current["offer_code"],
                        }
                except ValueError:
                    pass

        # Read fresh authoritative state outside the event-table transaction, then persist atomically
        live_row = self.gold.row(cid)
        if not live_row:
            return {"event_key": event_key, "cif": cid, "status": "NOT_FOUND"}

        branch_id = str(live_row["branch_id"])
        offer_code = live_row["next_best_offer_code"] if live_row.get("next_best_offer_code") in PRODUCTS else None
        action_code = str(live_row["next_best_action"])
        next_at = _compute_next_reeval(live_row)
        release = live_row["rule_release"]

        with pg_connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"reeval:{cid}",))
            dup = conn.execute("SELECT 1 FROM c360_reeval_events WHERE event_key = %s", (event_key,)).fetchone()
            if dup:
                return {"event_key": event_key, "cif": cid, "status": "SKIPPED_DUPLICATE"}
            prev = conn.execute(
                "SELECT decision_id, last_event_key FROM c360_current_decisions WHERE cif = %s FOR UPDATE", (cid,)
            ).fetchone()
            if (prev or {}).get("last_event_key") != (current or {}).get("last_event_key"):
                return {"event_key": event_key, "cif": cid, "status": "SKIPPED_CONCURRENT"}
            prev_id = prev["decision_id"] if prev else None
            latest_dec = conn.execute(
                """SELECT decision_id, snapshot FROM c360_decisions
                   WHERE cif = %s AND branch_id = %s AND decision_kind = 'RECOMMENDED'
                   ORDER BY decided_at DESC, decision_id LIMIT 1""",
                (cid, branch_id),
            ).fetchone()
            archived = latest_dec["snapshot"] if latest_dec else {}
            same = (archived.get("action_code") == action_code and archived.get("offer_code") == offer_code
                    and archived.get("release_id") == release["release_id"]
                    and archived.get("release_status") == release["status"])
            decision_id = latest_dec["decision_id"] if latest_dec and same else None
            conn.execute(
                """
                INSERT INTO c360_current_decisions
                    (cif, branch_id, decision_id, action_code, offer_code, last_event_key, last_event_time, next_reeval_at, release_id, release_status, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, clock_timestamp())
                ON CONFLICT (cif) DO UPDATE SET
                    branch_id = EXCLUDED.branch_id,
                    decision_id = EXCLUDED.decision_id,
                    action_code = EXCLUDED.action_code,
                    offer_code = EXCLUDED.offer_code,
                    last_event_key = EXCLUDED.last_event_key,
                    last_event_time = GREATEST(c360_current_decisions.last_event_time, EXCLUDED.last_event_time),
                    release_id = EXCLUDED.release_id, release_status = EXCLUDED.release_status,
                    next_reeval_at = EXCLUDED.next_reeval_at,
                    updated_at = clock_timestamp()
                """,
                (cid, branch_id, decision_id, action_code, offer_code, event_key, ev_time, next_at, release["release_id"], release["status"]),
            )
            conn.execute(
                """
                INSERT INTO c360_reeval_events
                    (event_key, cif, branch_id, event_type, event_time, status,
                     decision_id, previous_decision_id, outcome_action, outcome_offer_code)
                VALUES (%s, %s, %s, %s, %s, 'PROCESSED', %s, %s, %s, %s)
                ON CONFLICT (event_key) DO NOTHING
                """,
                (event_key, cid, branch_id, event_type, ev_time, decision_id, prev_id, action_code, offer_code),
            )
            conn.commit()

        return {
            "event_key": event_key,
            "cif": cid,
            "status": "PROCESSED",
            "decision_id": decision_id,
            "previous_decision_id": prev_id,
            "action_code": action_code,
            "offer_code": offer_code,
            "next_reeval_at": next_at,
        }

    def run_scheduled_sweep(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        """Catch-up sweep for due cooling/callback/offer expirations and missed events."""
        ts = now or datetime.now(timezone.utc)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        with pg_connect() as conn:
            release = load_release(conn)
            due_rows = conn.execute(
                """
                SELECT cif, next_reeval_at, updated_at FROM c360_current_decisions
                WHERE next_reeval_at <= %s OR release_id IS DISTINCT FROM %s OR release_status IS DISTINCT FROM %s
                ORDER BY cif
                """,
                (ts, release["release_id"], release["status"]),
            ).fetchall()
        processed: List[Dict[str, Any]] = []
        sweep_id = uuid4().hex[:10]
        for row in due_rows:
            cid = str(row["cif"])
            key = f"sweep:{cid}:{row['next_reeval_at']}:{row['updated_at']}"
            try:
                processed.append(self.dispatch_event(cid, "SCHEDULED_SWEEP", key, event_time=ts, allow_sweep=True))
            except Exception:
                logger.exception("Unable to process one due C360 decision")
                processed.append({"cif": cid, "status": "FAILED"})
        return {
            "sweep_id": sweep_id,
            "ran_at": ts.isoformat(),
            "reevaluated_count": sum(1 for p in processed if p.get("status") == "PROCESSED"),
            "results": processed,
        }
