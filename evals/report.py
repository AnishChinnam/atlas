"""Generate a Markdown report from saved observations."""

import json, statistics
from pathlib import Path

rows = json.loads(Path("results/strategies.json").read_text())
print("""# Does a second pass improve incident reports?

We tested 240 synthetic questions across two services. When a draft was limited to three facts, revision recovered 40 incomplete comparisons. An uncapped first pass tied revision. The simpler fix here is to remove the limit.

## Routing

Each local model scored the same three next-token choices for documents, metrics or both. Mean token counts include the prompt and one selection. Latency measures one CPU forward pass including choice selection, excluding loading and tokenization. The first call is included.

| Model | Correct / 240 | Accuracy | Mean tokens | p95 ms |
|---|---:|---:|---:|---:|""")


def p95(key):
    return sorted(r[key]["ms"] for r in rows)[227]


for key, name in [
    ("pythia", "Pythia-70M"),
    ("causal", "Pythia-70M + LoRA"),
    ("writer", "Qwen2.5-0.5B-Instruct"),
]:
    n = sum(r[key]["choice"] == r["gold"] for r in rows)
    print(
        f"| {name} | {n} | {n / 240:.1%} | {statistics.mean(r[key]['tokens'] for r in rows):.1f} | {p95(key):.2f} |"
    )
print("""
Chance accuracy is 33.3%. The earlier 18-prompt holdout gain did not carry over at the same magnitude. This is a forced-choice test without chat formatting. It cannot establish general model quality.

## Execution

| Strategy | Exact evidence sets / 240 | MCP calls | p95 ms |
|---|---:|---:|---:|""")
for k, name in [
    ("direct", "Single service route"),
    ("serial", "Serial plan"),
    ("workers", "Parallel workers"),
    ("reflect", "Workers and revision"),
    ("uncapped", "Workers without draft cap"),
]:
    print(
        f"| {name} | {sum(r[k]['exact'] for r in rows)} | {sum(r[k]['calls'] for r in rows)} | {p95(k):.2f} |"
    )
ranks = [r["rank"] for r in rows if "rank" in r]
print(f"""
The baseline uses the cached LoRA choice, first service and a fixed policy lookup for document requests. Other modes parse the full question with Atlas rules, which cover all six templates. They have more information, so the gain cannot be attributed to parallelism. Each mode runs separately through one local MCP stdio server in rotating order. Timings exclude router inference. Workers choose the first ready task. A deterministic generator takes the first three facts and restores IDs requested by the production evaluator. No further model tokens are consumed. Exact match compares evidence IDs against template labels after tool validation. It does not judge prose or factual correctness.

## Retrieval

Raw BM25 over four paragraphs, with one relevant source per document query, achieved Recall@1 of {ranks.count(1) / len(ranks):.1%}, Recall@3 of {sum(0 < x <= 3 for x in ranks) / len(ranks):.1%} and MRR of {statistics.mean(1 / x if x else 0 for x in ranks):.3f} across {len(ranks)} queries. This isolates ranking before service filtering and query expansion.

## Reproduce

With the README models and trained adapter installed, unset ATLAS_PULSE_DB and run these commands from the repository root.

```sh
python -m evals.routes
python -m evals.strategies
python -m evals.report
```

[Per-case observations](../results/strategies.json) include 5 prefixes × 4 verbs × 2 service orders × 6 requests. The repeated wording makes these correlated checks. Timing is one local run under variable load. Future validation needs unseen services, ambiguous queries and independent human labels.
""")
