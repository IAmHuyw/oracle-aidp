"""Adding a line to a customer's interaction history."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

# interaction_id is MAX + 1 because the table has no sequence, so writers must take turns: without this lock two people
# saving at the same moment get the same id. Take it after the lock on the customer (hashtext(cif)), never before.
_ID_LOCK = 9_000_000_001  # larger than any hashtext()


def add_interaction(
    conn: Any, cif: str, *, channel: str, purpose: str, notes: str, source: str, day: Optional[str] = None
) -> int:
    """Rows written: 0 when the customer does not exist or is outside the user's branch."""
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (_ID_LOCK,))
    return conn.execute(
        """
        INSERT INTO interaction_history (
            interaction_id, cif, interaction_date, channel, purpose, notes,
            branch_id, department_id, portfolio_id, source_system
        )
        SELECT (SELECT COALESCE(MAX(interaction_id), 90000) + 1 FROM interaction_history),
               m.cif, %s::date, %s, %s, %s, m.branch_id, m.department_id, m.portfolio_id, %s
        FROM customer_master m WHERE m.cif = %s
        """,
        (day or date.today().isoformat(), channel, purpose, notes, source, str(cif)),
    ).rowcount
