import asyncio, json, sys
from agent.run import connect, run


def cases():
    for s, pct, limit, count, decision in [
        ("checkout", "8%", "5%", "two", "Escalate."),
        ("search", "1%", "2%", "three", "Below or at threshold."),
    ]:
        yield f"Explain {s} policy", "docs", [limit, s + ".md#1"]
        yield f"How does {s} recovery work?", "docs", [count, s + ".md#2"]
        yield f"How many {s} requests failed?", "metrics", [pct, "metrics.json#" + s]
        yield (
            f"Compare {s} metrics with policy",
            "both",
            [pct, limit, decision, s + ".md#1", "metrics.json#" + s],
        )
        yield f"Give {s} totals", "metrics", [pct]
    for q in ["Check inventory", "Show checkout and search metrics"]:
        yield q, "abstain", ["Specify one supported service."]


async def main():
    rows = []
    tools = {
        "docs": ["retrieve"],
        "metrics": ["metrics", "rate"],
        "both": ["retrieve", "metrics", "rate"],
        "abstain": [],
    }
    async with connect() as session:
        for q, route, expected in cases():
            r = await run(
                session, q, "free" if "--free" in sys.argv else "--generate" in sys.argv
            )
            r["checks"] = dict(
                route=r["plan"] == route,
                tools=sorted(r["tools"]) == sorted(tools[route]),
                facts=all(x in r["answer"] for x in expected),
            )
            rows.append(r)
    scores = {k: sum(r["checks"][k] for r in rows) for k in rows[0]["checks"]}
    print(scores, len(rows))
    with open(
        "results/free.json"
        if "--free" in sys.argv
        else "results/benchmark.json"
        if "--generate" in sys.argv
        else "results/checks.json",
        "w",
    ) as f:
        json.dump(dict(scores=scores, cases=rows), f, indent=2)
    if min(scores.values()) != len(rows):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
