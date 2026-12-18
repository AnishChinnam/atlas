"""Measure validated MCP execution independently of router inference."""

import asyncio, json, re, os
from pathlib import Path
from time import perf_counter
from agent import engine, server
from agent.run import connect


def expected(row):
    fields = {"A": [row["topic"]], "B": ["rate"], "C": ["policy", "rate", "decision"]}[
        row["gold"]
    ]
    keys = {s + "." + f for s in row["services"] for f in fields}
    if len(row["services"]) == 2:
        keys.add("gap")
    return keys


class Draft:
    def draft(self, q, claims, feedback):
        if feedback:
            return feedback["retain"] + feedback["missing"]
        return list(claims)[:3]


async def main():
    assert not os.getenv("ATLAS_PULSE_DB")
    rows = json.loads(Path("results/routing-study.json").read_text())
    async with connect() as session:
        schemas = {t.name: t.inputSchema for t in (await session.list_tools()).tools}
        for i, r in enumerate(rows):
            q = r["q"]
            if r["gold"] == "A":
                query = " OR ".join(sorted(set(re.findall("[a-z]+", q.lower()))))
                hits = [
                    x[0]
                    for x in server.db.execute(
                        "SELECT source FROM docs WHERE docs MATCH ? ORDER BY rank,source",
                        (query,),
                    )
                ]
                gold = (
                    r["services"][0] + ".md#" + ("1" if r["topic"] == "policy" else "2")
                )
                r["rank"] = hits.index(gold) + 1 if gold in hits else 0
            modes = ["direct", "serial", "workers", "reflect", "uncapped"]
            for mode in modes[i % 5 :] + modes[: i % 5]:
                start = perf_counter()
                bus = engine.Tools(session, schemas)
                choice = r["causal"]["choice"]
                prompt = q
                if mode == "direct":
                    prompt = (
                        q.split()[0]
                        + " "
                        + next(w for w in q.split() if w in ("search", "checkout"))
                        + " "
                        + dict(A="policy", B="metrics", C="health")[choice]
                    )
                tasks = engine.decompose(
                    prompt,
                    ["checkout", "search"],
                    [],
                    dict(A="docs", B="metrics", C="both")[choice],
                )[0]
                if mode in ("direct", "serial"):
                    results = {}
                    for task in tasks:
                        results[task.id] = await bus.call(
                            task, engine.bind(task, results)
                        )
                else:
                    results = await engine.execute(q, tasks, bus, lambda *_: 0)
                claims = engine.facts(tasks, results)
                if mode == "reflect":
                    _, rounds = await engine.reflect(q, claims, Draft())
                    keys = rounds[-1]["draft"]
                elif mode == "uncapped":
                    keys = list(claims)
                else:
                    keys = Draft().draft(q, claims, None)
                r[mode] = dict(
                    ms=round(1000 * (perf_counter() - start), 3),
                    calls=bus.calls,
                    keys=keys,
                    exact=set(keys) == expected(r),
                )
    Path("results/strategies.json").write_text(json.dumps(rows, indent=1) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
