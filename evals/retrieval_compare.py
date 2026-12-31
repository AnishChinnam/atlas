"""Small, fixed retrieval diagnostics. No external calls."""

from agent.library import search, index_file
import json, os, time, statistics
from pathlib import Path

DATA = [
    (
        "releases.md",
        "Rollback the deployment to the last stable build.",
        "deployment",
        "undo rollout",
    ),
    (
        "payments.md",
        "Submit invoices to finance by Friday.",
        "invoices",
        "billing deadline",
    ),
    (
        "access.md",
        "Rotate credentials for employees every month.",
        "credentials",
        "password schedule",
    ),
    (
        "availability.md",
        "Communicate an outage on the status page.",
        "outage",
        "report downtime",
    ),
    (
        "storage.md",
        "Disk utilization above eighty percent requires cleanup.",
        "disk",
        "storage capacity",
    ),
    (
        "latency.md",
        "Investigate a latency spike using distributed traces.",
        "latency",
        "slow responses",
    ),
    (
        "travel.md",
        "Employees can work remotely twice per week.",
        "remotely",
        "how often can staff work from home",
    ),
    (
        "transit.md",
        "The shuttle bus leaves the station every hour.",
        "shuttle",
        "public transport departure frequency",
    ),
]
UNRELATED = [
    "How do I roast coffee?",
    "What is the CEO's birthday?",
    "Who owns a car?",
    "Where is the Eiffel tower?",
    "Where can I see the northern lights?",
    "how to bake bread",
    "how long is maternity leave",
    "When is the next solar eclipse?",
]


def main():
    os.environ["ATLAS_DENSE"] = "1"
    files = [(n, t) for n, t, *_ in DATA]
    cache = {n: index_file(n, t) for n, t in files}
    result = {}
    for mode in ("bm25", "vectors", "fusion", "rerank"):

        def ask(q):
            return search(files, q, indexed=cache, mode=mode)

        ask("deployment")
        ranks = []
        times = []
        for name, _, exact, related in DATA:
            for q in (exact, related):
                t = time.monotonic()
                hits = ask(q)
                times.append((time.monotonic() - t) * 1000)
                ranks.append(
                    next(
                        (
                            i
                            for i, r in enumerate(hits, 1)
                            if r["source"].startswith(name + " ·")
                        ),
                        0,
                    )
                )
        result[mode] = dict(
            unrelated=len(UNRELATED),
            abstentions=sum(not ask(q) for q in UNRELATED),
            queries=len(ranks),
            first=ranks.count(1),
            top3=sum(bool(r) for r in ranks),
            median_ms=round(statistics.median(times), 2),
            ranks=ranks,
        )
    print(result)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            print(
                "\n## Document retrieval\n\nMode | Top 1 | Top 3 | Unrelated queries declined | Median ms\n---|---:|---:|---:|---:",
                file=out,
            )
            for name, r in result.items():
                print(
                    f"{name} | {r['first']}/{r['queries']} | {r['top3']}/{r['queries']} | {r['abstentions']}/{r['unrelated']} | {r['median_ms']}",
                    file=out,
                )
    Path("results/retrieval-comparison.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )

    if result["rerank"]["first"] < 16 or result["rerank"]["abstentions"] < 8:
        raise SystemExit("Retrieval regression on fixed development cases")


if __name__ == "__main__":
    main()
