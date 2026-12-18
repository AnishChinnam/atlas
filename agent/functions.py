"""Read-only function implementations, exposed via FastMCP."""

import json, os, sqlite3
from pathlib import Path
from datetime import datetime, timezone, timedelta
from decimal import Decimal

root = Path(__file__).resolve().parents[1] / "knowledge"


def catalog() -> dict:
    """List monitored services with available runbooks."""
    return {"services": sorted(json.loads((root / "metrics.json").read_text()))}


def observations(service: str) -> dict:
    """Load a fixture or a configured read-only PulseCheck database."""
    if service not in catalog()["services"]:
        raise ValueError("Unknown service")
    location = os.getenv("ATLAS_PULSE_DB")
    if not location:
        return json.loads((root / "metrics.json").read_text())[service]
    path = Path(location).resolve()
    now = datetime.now(timezone.utc)
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)
    try:
        enabled = (
            " AND enabled=1"
            if any(
                col[1] == "enabled" for col in db.execute("pragma table_info(monitors)")
            )
            else ""
        )
        rows = db.execute(
            "SELECT id FROM monitors WHERE lower(name) IN (?, ?)" + enabled,
            (service, service + " service"),
        ).fetchall()
        if len(rows) != 1:
            raise ValueError("No unique monitor")
        count, failed, newest, valid = db.execute(
            "SELECT count(*),sum(case when ok=0 then 1 else 0 end), max(julianday(checked_at)), sum(case when ok in (0,1) then 1 else 0 end) FROM checks WHERE monitor_id=? AND julianday(checked_at) BETWEEN julianday(?) AND julianday(?)",
            (rows[0][0], (now - timedelta(minutes=10)).isoformat(), now.isoformat()),
        ).fetchone()
        cutoff = db.execute(
            "select julianday(?)", ((now - timedelta(minutes=3)).isoformat(),)
        ).fetchone()[0]
        if not count or valid != count or newest < cutoff:
            raise ValueError("No observations")
        return dict(failed=failed, requests=count)
    finally:
        db.close()


def assess(failed: int, requests: int, limit: float) -> dict:
    """Apply a strict escalation threshold to raw counts before rounding."""
    if not (0 <= failed <= requests and requests > 0 and 0 <= limit <= 100):
        raise ValueError("Invalid policy input")
    return {"escalate": 100 * failed > Decimal(str(limit)) * requests}


def difference(first: float, second: float) -> dict:
    """Return the signed gap in percentage points between two rates."""
    if not 0 <= first <= 100 or not 0 <= second <= 100:
        raise ValueError("Invalid rates")
    return {"points": round(first - second, 2)}
