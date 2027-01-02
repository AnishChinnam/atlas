"""Offline evidence replay. No tools, network or model calls during playback."""

import argparse, asyncio, json, os, tempfile
from html import escape
from pathlib import Path
from .engine import investigate, Task, validate, bind, facts, Evaluator, Rejected
from .memory import Memory
from .functions import catalog
from .run import connect


def snapshot(run):
    # Only validated structured tool results, never the raw question, logs or generated prose.
    ids = {row["id"] for row in run["plan"]}
    record = {
        k: run[k] for k in ("run_id", "plan", "events", "status", "context", "ms")
    }
    record["drafts"] = [
        [k if k in ids else "<invalid>" for k in r["draft"]] for r in run["rounds"]
    ]
    record["gateway"] = [
        {
            k: v
            for k, v in e.items()
            if k in ("ms", "tokens", "reserved_microusd", "status")
        }
        for e in run.get("gateway", [])
    ]
    return record


async def capture(question):
    class Local:
        def draft(self, q, claims, feedback):
            return list(claims)

    with tempfile.TemporaryDirectory() as scratch:
        return await _record(question, Path(scratch), Local())


async def _record(question, directory, generator):
    async with connect() as session:
        run = await investigate(
            session,
            question,
            Memory(directory / "local.db"),
            "demo",
            select=lambda *_: 0,
            route=lambda _: "both",
            generator=generator,
        )
    return snapshot(run)


def replay(record):
    tasks = {
        r["id"]: Task(**{k: v for k, v in r.items() if k != "worker"})
        for r in record["plan"]
    }
    if any(
        t.function == "retrieve" and t.service not in catalog()["services"]
        for t in tasks.values()
    ):
        return dict(status="diverged", after=0, timeline=[])
    tasks["catalog"] = Task("catalog", "catalog")
    state = {}
    timeline = []
    try:
        for event in record["events"]:
            task = tasks[event["task"]]
            if (
                task.function != event["function"]
                or bind(task, state) != event["arguments"]
                or task.id in state
            ):
                raise ValueError("tool binding")
            if event["status"] == "ok":
                validate(task, event["arguments"], event["result"])
                state[task.id] = event["result"]
            elif event["status"] not in ("timeout", "failed"):
                raise ValueError("status")
            timeline.append(
                dict(
                    task=task.id,
                    status=event["status"],
                    ms=event["ms"],
                    available=list(state),
                )
            )
        missing = sorted(set(tasks) - set(state))
        status = "blocked"
        if not missing:
            claims = facts(list(tasks.values()), state)
            if record["drafts"]:
                for i, draft in enumerate(record["drafts"]):
                    review = Evaluator().review(draft, claims)
                    timeline.append(dict(round=i + 1, **review))
                    if review["accepted"]:
                        if i + 1 != len(record["drafts"]):
                            raise ValueError("extra rounds")
                        status = "verified"
            elif len(tasks) == 1:
                status = (
                    record["status"]
                    if record["status"] in ("catalog", "clarify")
                    else "blocked"
                )
        return dict(
            status=status if status == record["status"] else "diverged",
            reconstructed=status,
            missing=missing,
            timeline=timeline,
            tokens=sum(e.get("tokens", 0) for e in record["gateway"]),
            reserved_microusd=sum(
                e.get("reserved_microusd", 0) for e in record["gateway"]
            ),
        )
    except (Rejected, ValueError, KeyError, TypeError, IndexError, ArithmeticError):
        return dict(status="diverged", after=len(timeline), timeline=timeline)


def render(report):
    page = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Atlas · Offline replay</title><style>
    body{margin:6vh auto;padding:0 5%;max-width:760px;background:#081b2a;color:#e8edf4;font:16px/1.6 system-ui}
    h1{font-size:clamp(32px,6vw,60px);letter-spacing:-.04em;margin:.25em 0}
    small,b{color:#f8ce8c}details{border-top:1px solid #436074;padding:17px 0}
    summary{cursor:pointer;font-weight:550}pre{white-space:pre-wrap;overflow-wrap:anywhere;color:#a9dfd5}
    </style><main><small>ATLAS / OFFLINE REPLAY</small>"""
    for run in [report] + ([report["comparison"]] if "comparison" in report else []):
        page += f"<h1>{escape(run['status'].title())}</h1>"
        page += f"<p>{run.get('tokens', 0)} reported tokens · {run.get('reserved_microusd', 0)} µUSD reserved</p>"
        for row in run["timeline"]:
            title = row.get("task", f"Review {row.get('round')}")
            status = row.get("status", "accepted" if row.get("accepted") else "revise")
            duration = str(row["ms"]) + " ms" if "ms" in row else ""
            page += f"<details><summary>{escape(title)} · <b>{escape(str(status))}</b> {escape(duration)}</summary><pre>{escape(json.dumps(row, indent=2))}</pre></details>"
    if "changed" in report:
        page += "<p>Changed: " + escape(", ".join(report["changed"]) or "none") + "</p>"
    return page + "</main></html>"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--record", metavar="QUESTION")
    p.add_argument("--compare", type=Path)
    p.add_argument("--html", type=Path)
    p.add_argument("--allow-gateway", action="store_true")
    a = p.parse_args()
    if a.record and os.getenv("ATLAS_GATEWAY") and not a.allow_gateway:
        p.error(
            "Unset ATLAS_GATEWAY for offline capture or explicitly pass --allow-gateway"
        )
    if a.record:
        result = asyncio.run(capture(a.record))
        with os.fdopen(
            os.open(a.file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
        ) as f:
            json.dump(result, f, indent=2)
    data = json.loads(a.file.read_text())
    report = replay(data)
    if a.compare:
        other = json.loads(a.compare.read_text())
        report["comparison"] = replay(other)
        report["changed"] = [
            k for k in ("plan", "drafts", "status", "gateway") if data[k] != other[k]
        ]

        def steps(r):
            return [{k: v for k, v in e.items() if k != "ms"} for e in r["events"]]

        if steps(data) != steps(other):
            report["changed"].append("events")
    if a.html:
        with a.html.open("x") as out:
            out.write(render(report))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
