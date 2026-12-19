# Does a second pass improve incident reports?

[New study · Testing answer-order sensitivity on 1,440 questions](routing-robustness.md)

We tested 240 synthetic questions across two services. When a draft was limited to three facts, revision recovered 40 incomplete comparisons. An uncapped first pass tied revision. The simpler fix here is to remove the limit.

## Routing

Each local model scored the same three next-token choices for documents, metrics or both. Mean token counts include the prompt and one selection. Latency measures one CPU forward pass including choice selection, excluding loading and tokenization. The first call is included.

| Model | Correct / 240 | Accuracy | Mean tokens | p95 ms |
|---|---:|---:|---:|---:|
| Pythia-70M | 80 | 33.3% | 28.2 | 18.16 |
| Pythia-70M + LoRA | 87 | 36.2% | 28.2 | 21.72 |
| Qwen2.5-0.5B-Instruct | 80 | 33.3% | 26.2 | 234.50 |

Chance accuracy is 33.3%. The earlier 18-prompt holdout gain did not carry over at the same magnitude. This is a forced-choice test without chat formatting. It cannot establish general model quality.

## Execution

| Strategy | Exact evidence sets / 240 | MCP calls | p95 ms |
|---|---:|---:|---:|
| Single service route | 45 | 543 | 9.55 |
| Serial plan | 200 | 880 | 21.16 |
| Parallel workers | 200 | 880 | 18.42 |
| Workers and revision | 240 | 880 | 19.00 |
| Workers without draft cap | 240 | 880 | 17.88 |

The baseline uses the cached LoRA choice, first service and a fixed policy lookup for document requests. Other modes parse the full question with Atlas rules, which cover all six templates. They have more information, so the gain cannot be attributed to parallelism. Each mode runs separately through one local MCP stdio server in rotating order. Timings exclude router inference. Workers choose the first ready task. A deterministic generator takes the first three facts and restores IDs requested by the production evaluator. No further model tokens are consumed. Exact match compares evidence IDs against template labels after tool validation. It does not judge prose or factual correctness.

## Retrieval

Raw BM25 over four paragraphs, with one relevant source per document query, achieved Recall@1 of 90.0%, Recall@3 of 100.0% and MRR of 0.950 across 80 queries. This isolates ranking before service filtering and query expansion.

## Reproduce

With the README models and trained adapter installed, unset ATLAS_PULSE_DB and run these commands from the repository root.

```sh
python -m evals.routes
python -m evals.strategies
python -m evals.report
```

[Per-case observations](../results/strategies.json) include 5 prefixes × 4 verbs × 2 service orders × 6 requests. The repeated wording makes these correlated checks. Timing is one local run under variable load. Future validation needs unseen services, ambiguous queries and independent human labels.

