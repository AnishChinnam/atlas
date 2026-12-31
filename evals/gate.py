"""Offline, end-to-end regression gate using real local models and MCP."""

import asyncio, json, math, os, sys, tempfile, time
from pathlib import Path
from agent import controls
from agent.engine import investigate
from agent.memory import Memory
from agent.run import connect

CASES = [
    ("What is the checkout failure rate?", ["12 of 150", "8%"]),
    ("What is the search failure rate?", ["3 of 300", "1%"]),
    ("Explain checkout policy", ["exceeds 5%"]),
    ("Explain search policy", ["exceeds 2%"]),
    ("How does checkout recover?", ["two successful"]),
    ("How does search recover?", ["three successful"]),
    (
        "Compare checkout and search against policy and include recovery",
        [
            "Checkout — Escalate",
            "Search — Within policy",
            "+7 percentage points",
            "two successful",
            "three successful",
        ],
    ),
    ("Check inventory", []),
]


def checks(rows, base):
    issues = []
    old = {r["question"]: r for r in base}
    new = {r["question"]: r for r in rows}
    for q in old.keys() - new.keys():
        issues.append("removed case: " + q)
    for q, r in new.items():
        if not r["correct"]:
            issues.append("accuracy or citations: " + q)
        if r["ms"] > 30000:
            issues.append("latency ceiling: " + q)
        if q in old:
            b = old[q]
            if r["ms"] > max(2500, b["ms"] * 4):
                issues.append("latency regression: " + q)
            if r["tokens"] > b["tokens"] * 1.20 + 16:
                issues.append("token regression: " + q)
            if r["usd"] > b["usd"] * 1.2 + 0.000016:
                issues.append("cost regression: " + q)
    return sorted(issues)


async def evaluate():
    if os.getenv("ATLAS_GATEWAY") or os.getenv("ATLAS_PULSE_DB"):
        raise ValueError("Use local models and fixture evidence only")
    rows = []
    with tempfile.TemporaryDirectory() as d:
        memory = Memory(Path(d) / "eval.db")
        async with connect() as session:
            # Warm the router, generator and MCP before measuring latency.
            await investigate(session, CASES[6][0], memory, "warm")
            for i, (q, expected) in enumerate(CASES):
                meter = controls.Meter(controls.Limits(), controls.price())
                handle = controls.current.set(meter)
                try:
                    start = time.perf_counter()
                    r = await investigate(session, q, memory, str(i))
                    ms = round((time.perf_counter() - start) * 1000, 2)
                    report = meter.report(r["status"])
                    ok = (
                        (
                            r["status"] == "verified"
                            and all(x in r["answer"] for x in expected)
                            and all(
                                line.endswith("]") for line in r["answer"].splitlines()
                            )
                            and r["evaluation"]["verdict"] == "pass"
                        )
                        if expected
                        else r["status"] == "clarify"
                    )
                    rows.append(
                        dict(
                            question=q,
                            correct=ok,
                            ms=ms,
                            tokens=report["tokens"],
                            usd=report["usd"],
                            route=r.get("model_route"),
                        )
                    )
                finally:
                    controls.current.reset(handle)
    return rows


def main():
    baseline = Path(sys.argv[1] if len(sys.argv) > 1 else "evals/baseline.json")
    rows = asyncio.run(evaluate())
    base = json.loads(baseline.read_text()) if baseline.exists() else []
    failures = checks(rows, base)
    if not base:
        failures.append("missing comparison baseline")
    previous = {r["question"]: r for r in base}

    def delta(r, k):
        return r[k] - previous.get(r["question"], r)[k]

    lines = [
        "## Atlas prompt evaluation",
        f"{sum(r['correct'] for r in rows)}/{len(rows)} correct · p95 {sorted(r['ms'] for r in rows)[math.ceil(0.95 * len(rows)) - 1]} ms · {sum(r['tokens'] for r in rows)} input tokens · estimated USD {sum(r['usd'] for r in rows):.6f} at {controls.price()} USD per million. Local inference incurs no API fees.",
        "",
        "Question | Correct | ms (change) | Tokens (change) | Estimated USD",
        "---|---|---:|---:|---:",
    ]
    for r in rows:
        lines.append(
            f"{r['question']} | {r['correct']} | {r['ms']} ({delta(r, 'ms'):+.1f}) | {r['tokens']} ({delta(r, 'tokens'):+}) | {r['usd']:.6f}"
        )
    lines.extend(["", *(failures or ["Gate passed"])])
    report = "\n".join(lines) + "\n"
    Path("evaluation.json").write_text(json.dumps(rows, indent=2) + "\n")
    Path("evaluation.md").write_text(report)
    print(report)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(report)
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
