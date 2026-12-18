"""Health snapshots for the configured read-only PulseCheck feed."""

import math
import os
import sqlite3
import time

from .engine import Rejected, threshold
from .functions import assess, observations, root


def services():
    output = []
    for service in ("checkout", "search"):
        try:
            values = observations(service)
            limit = threshold({"text": (root / (service + ".md")).read_text()})
            alert = assess(**values, limit=limit)["escalate"]
            output.append(
                dict(
                    service=service,
                    state="breach" if alert else "within policy",
                    limit=limit,
                    **values,
                )
            )
        except (OSError, sqlite3.Error, ValueError, KeyError, Rejected):
            output.append(dict(service=service, state="unavailable"))
    return output


def snapshot(traces):
    times = sorted(t["ms"] for t in traces)
    return dict(
        updated=int(time.time()),
        source="PulseCheck" if os.getenv("ATLAS_PULSE_DB") else "Simulated metrics",
        services=services(),
        recent=traces,
        summary=dict(
            runs=len(times),
            passed=sum(t["status"] == "passed" for t in traces),
            failed=sum(t["status"] == "failed" for t in traces),
            blocked=sum(t["status"] == "blocked" for t in traces),
            p95_ms=times[math.ceil(0.95 * len(times)) - 1] if times else None,
            tokens=sum(t["tokens"] for t in traces),
            usd=round(sum(t["usd"] for t in traces), 8),
        ),
    )


def prometheus(report):
    lines = []
    for name, value in report["summary"].items():
        if value is not None:
            lines.extend(
                [f"# TYPE atlas_recent_{name} gauge", f"atlas_recent_{name} {value}"]
            )
    for s in report["services"]:
        labels = (
            '{service="'
            + s["service"]
            + '",source="'
            + ("pulsecheck" if report["source"] == "PulseCheck" else "fixture")
            + '"}'
        )
        lines.append(
            f"atlas_observations_available{labels} {int(s['state'] != 'unavailable')}"
        )
        if s["state"] != "unavailable":
            lines.append(f"atlas_policy_breach{labels} {int(s['state'] == 'breach')}")
            lines.append(f"atlas_failure_ratio{labels} {s['failed'] / s['requests']}")
    return "\n".join(lines) + "\n"
