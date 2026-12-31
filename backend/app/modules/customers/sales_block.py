"""The one place that decides when Điều 11/12 stops sales to a customer.

Kinds of block, the most urgent first:
  incident  a ticket is open
  cooling   the cooling period has not elapsed since ticket closure
  card      an ATM still holds the card
  followup  nobody has called yet to hear that the customer is satisfied

A ticket is the header of an interaction note: "[TICKET:TS-1 | STATUS:OPEN | SEVERITY:HIGH] free text". Only that header
counts, so whatever a user types after it changes nothing.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple
from zoneinfo import ZoneInfo

from app.modules.customers.policy_basis import policy_basis
from app.modules.customers.rule_registry import load_release

COOLING_HOURS = 48
_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
_TIME = "%Y-%m-%d %H:%M"
_HEADER_RE = re.compile(r"\s*\[([^\]]*)(?:\]|$)")
_FINISHED = {"CLOSED", "RESOLVED"}  # any other status still blocks


def local_now() -> datetime:
    """Naive wall-clock time in Asia/Ho_Chi_Minh so ticket headers and Gold share one clock."""
    return datetime.now(_TZ).replace(tzinfo=None)


def read_header(notes: Any) -> Optional[Dict[str, str]]:
    """Fields of a ticket header, or None for an ordinary note."""
    match = _HEADER_RE.match(str(notes or ""))
    fields = {}
    for part in match.group(1).split("|") if match else ():
        key, _, value = part.partition(":")
        fields[key.strip().upper()] = value.strip()
    return fields if fields.keys() & {"TICKET", "STATUS"} else None


def is_open_note(notes: Any) -> bool:
    fields = read_header(notes)
    return fields is not None and fields.get("STATUS", "").upper() not in _FINISHED


def _edit_header(notes: str, replaced: Tuple[str, ...], added: str) -> str:
    match = _HEADER_RE.match(notes)
    kept = [part.strip() for part in match.group(1).split("|") if part.strip() and not part.strip().upper().startswith(replaced)]
    return f"[{' | '.join([*kept, added])}]{notes[match.end():]}"


def close_header(notes: str, now: datetime, cooling_hours: int = COOLING_HOURS) -> str:
    """The same note with its ticket closed now. Rounded up to a minute so cooling hours are never cut short."""
    until = now + timedelta(hours=max(0, int(cooling_hours)), minutes=1 if cooling_hours > 0 else 0)
    return _edit_header(notes, ("STATUS", "COOLING_OFF", "FOLLOWUP_CONFIRMED"), f"STATUS:CLOSED | COOLING_OFF_UNTIL:{until.strftime(_TIME)}")


def make_card_incident_header(ticket_id: str, card_id: str, now: datetime, cooling_hours: int = COOLING_HOURS) -> Tuple[str, str]:
    """Create a structured ticket header for an ATM retained-card resolution without an existing ticket."""
    until = now + timedelta(hours=max(0, int(cooling_hours)), minutes=1 if cooling_hours > 0 else 0)
    until_str = until.strftime(_TIME)
    header = (
        f"[TICKET:{ticket_id} | CARD:{card_id} | STATUS:CLOSED | SEVERITY:HIGH "
        f"| COOLING_OFF_UNTIL:{until_str}]"
    )
    return header, until_str


def confirm_header(notes: str, now: datetime) -> str:
    """The same note, saying that the customer was called and is satisfied."""
    return _edit_header(notes, ("FOLLOWUP_CONFIRMED",), f"FOLLOWUP_CONFIRMED:{now.strftime(_TIME)}")


def _time(text: Optional[str]) -> Optional[datetime]:
    try:
        return datetime.strptime(text or "", _TIME)
    except ValueError:
        return None


def _cooling_end(fields: Dict[str, str], cooling_hours: int = COOLING_HOURS) -> Optional[datetime]:
    """When the cooling hours after closing end; None when the note does not say when the ticket was closed."""
    if fields.get("COOLING_OFF_PASSED", "").upper() == "TRUE":
        return datetime.min
    if fields.get("COOLING_OFF_UNTIL"):
        return _time(fields["COOLING_OFF_UNTIL"])
    closed_on = _time(f"{fields.get('RESOLVED_DATE', '')[:10]} 00:00")
    return closed_on + timedelta(days=1, hours=max(0, int(cooling_hours))) if closed_on else None  # no hour given: from the end of that day


def _latest(*times: Optional[datetime]) -> Optional[datetime]:
    return max((t for t in times if t), default=None)


def tickets(rows: Iterable[Dict[str, Any]], now: datetime, cooling_hours: int = COOLING_HOURS) -> List[Dict[str, Any]]:
    """Tickets of one customer, in the order of the notes. Notes with the same code are one ticket.

    `kind` says how the ticket blocks sales (see the top of this file), or None when it is over.
    """
    found: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        fields = read_header(row.get("notes"))
        if fields is None:
            continue
        # A ticket without a code gets one from its note, so that it can still be chosen and closed
        code = fields.get("TICKET", "").upper() or f"IH-{row.get('interaction_id', '')}"
        ticket = found.setdefault(
            code,
            {
                "ticket_id": code,
                "card_id": None,
                "purpose": row.get("purpose"),
                "rows": [],
                "unfinished": False,
                "cooling_end": None,
                "confirmed": None,
            },
        )
        if fields.get("CARD") and not ticket["card_id"]:
            ticket["card_id"] = fields["CARD"]
        ticket["rows"].append(row)
        ticket["unfinished"] = ticket["unfinished"] or is_open_note(row.get("notes"))
        ticket["cooling_end"] = _latest(ticket["cooling_end"], _cooling_end(fields, cooling_hours))
        ticket["confirmed"] = _latest(ticket["confirmed"], _time(fields.get("FOLLOWUP_CONFIRMED")))
    for ticket in found.values():
        end, confirmed = ticket["cooling_end"], ticket["confirmed"]
        ticket["kind"] = (
            "incident" if ticket["unfinished"] or end is None
            else "cooling" if end > now
            else "followup" if confirmed is None or confirmed < end  # a call made before the ticket was closed again is void
            else None
        )
    return list(found.values())


def _name(ticket: Dict[str, Any]) -> str:
    """Điều 11 is about incidents; a XM- ticket only asks to find out whether there was one."""
    return f"{'phiếu xác minh' if _to_verify(ticket) else 'sự cố'} {ticket['ticket_id']}"


def _to_verify(ticket: Dict[str, Any]) -> bool:
    return ticket["ticket_id"].startswith("XM-")


def evaluate(
    incidents: Iterable[Dict[str, Any]],
    card_retained: bool,
    now: Optional[datetime] = None,
    cooling_hours: int = COOLING_HOURS,
) -> Dict[str, Any]:
    """Sales state of one customer from the incident notes, newest first."""
    now = now or local_now()
    found = tickets(incidents, now, cooling_hours=cooling_hours)
    opened = sorted((t for t in found if t["kind"] == "incident"), key=lambda t: (not t["unfinished"], _to_verify(t)))
    cooling_all = sorted((t for t in found if t["kind"] == "cooling"), key=lambda t: t["cooling_end"], reverse=True)
    cooling = cooling_all[0] if cooling_all else None
    waiting = [t for t in found if t["kind"] == "followup"]
    until = cooling["cooling_end"] if cooling else None

    retained = "Thẻ còn bị giữ tại ATM"
    hours_label = f"{int(cooling_hours)} giờ"
    active_reasons: List[str] = []
    for t in opened:
        code = t["ticket_id"]
        if not t["unfinished"]:
            active_reasons.append(f"Phiếu {code} đã đóng nhưng thiếu giờ đóng nên chưa tính được {hours_label}")
        elif _to_verify(t):
            active_reasons.append(f"Chặn thận trọng trong lúc xác minh phiếu {code}")
        else:
            active_reasons.append(f"Sự cố đang mở {code}")
    for t in cooling_all:
        active_reasons.append(f"Chờ đủ {hours_label} sau {_name(t)} (đến {t['cooling_end']:%d/%m/%Y %H:%M})")
    if card_retained:
        active_reasons.append(retained)
    if waiting:
        active_reasons.append(f"Chờ gọi hỏi thăm sau {', '.join(map(_name, waiting))}")

    kind = reason = None
    if opened:
        kind, code = "incident", opened[0]["ticket_id"]
        if not opened[0]["unfinished"]:
            reason = f"Phiếu {code} đã đóng nhưng thiếu giờ đóng nên chưa tính được {hours_label}"
        elif _to_verify(opened[0]):
            reason = f"Chặn thận trọng trong lúc xác minh phiếu {code}"
        else:
            reason = f"Sự cố đang mở {code}"
    elif cooling:
        kind, wait = "cooling", f"đủ {hours_label} sau {_name(cooling)} (đến {until:%d/%m/%Y %H:%M})"
        reason = f"{retained}, và phải chờ {wait}" if card_retained else f"Chờ {wait}"
    elif card_retained:
        kind, reason = "card", retained
    elif waiting:
        kind, reason = "followup", f"Chờ gọi hỏi thăm sau {', '.join(map(_name, waiting))}"
    return {
        "sales_suppressed": int(kind is not None),
        "sales_block_kind": kind,
        "sales_block_reason": reason,
        "active_block_reasons": active_reasons,
        "cooling_hours_used": int(cooling_hours),
        "policy_basis": policy_basis(kind),
        "open_incident_count": len(opened),
        "open_ticket_id": opened[0]["ticket_id"] if opened else None,
        "open_incident_purpose": opened[0]["purpose"] if opened else None,
        "cooling_off_until": until.strftime(_TIME) if until else None,
        "post_incident_ready": len(waiting),
        "has_retained_card": int(card_retained),
    }


def _ticket_rows(conn: Any, cif: Optional[str]) -> Dict[str, List[Dict[str, Any]]]:
    by_cif: Dict[str, List[Dict[str, Any]]] = {}
    for row in conn.execute(
        r"""
        SELECT interaction_id, cif, interaction_date, purpose, notes FROM interaction_history
        WHERE notes ~* '^\s*\[[^]]*(TICKET|STATUS)\s*:' AND (%(cif)s::text IS NULL OR cif = %(cif)s)
        ORDER BY interaction_date DESC, interaction_id DESC
        """,
        {"cif": str(cif) if cif is not None else None},
    ).fetchall():
        by_cif.setdefault(str(row["cif"]), []).append(dict(row))
    return by_cif


def load_tickets(conn: Any, cif: str, cooling_hours: int = COOLING_HOURS) -> List[Dict[str, Any]]:
    return tickets(_ticket_rows(conn, cif).get(str(cif), []), local_now(), cooling_hours=cooling_hours)


def load_sales_blocks(
    conn: Any, cif: Optional[str] = None, cooling_hours: Optional[int] = None, *, release: Optional[dict] = None,
) -> Dict[str, Dict[str, Any]]:
    """State of every customer with an incident or a retained card; others are free to sell to."""
    if cooling_hours is None:
        release = release or load_release(conn)
        cooling_hours = release["parameters"].get("cooling_hours", COOLING_HOURS)
    incidents = _ticket_rows(conn, cif)
    retained = {
        str(row["cif"])
        for row in conn.execute(
            """
            SELECT DISTINCT cif FROM card_account
            WHERE status = 'LOCKED_ATM_RETAINED' AND (%(cif)s::text IS NULL OR cif = %(cif)s)
            """,
            {"cif": str(cif) if cif is not None else None},
        ).fetchall()
    }
    now = local_now()
    states = {
        c: evaluate(incidents.get(c, []), c in retained, now, cooling_hours=cooling_hours)
        for c in incidents.keys() | retained
    }
    for state in states.values():
        kind = state["sales_block_kind"]
        if not kind:
            continue
        release = release or load_release(conn)
        basis = release.get("cooling_basis") if kind == "cooling" else release.get("service_basis", {}).get(kind)
        if basis:
            state["policy_basis"] = basis
        elif release["status"] == "BLOCKED":
            state["policy_basis"] = {"article": "Kiểm tra KBM", "clause": "", "unavailable": True,
                                     "notice": release["notice"], "is_demo": False}
    return states


def sales_block(conn: Any, cif: str, cooling_hours: Optional[int] = None) -> Dict[str, Any]:
    return load_sales_blocks(conn, cif, cooling_hours=cooling_hours).get(str(cif)) or evaluate([], False, cooling_hours=COOLING_HOURS if cooling_hours is None else cooling_hours)


def blocked_cifs(conn: Any, cooling_hours: Optional[int] = None) -> Set[str]:
    return {cif for cif, state in load_sales_blocks(conn, cooling_hours=cooling_hours).items() if state["sales_suppressed"]}
