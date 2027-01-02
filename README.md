# Atlas

[![Portfolio regression](https://github.com/AnishChinnam/atlas/actions/workflows/verify.yml/badge.svg)](https://github.com/AnishChinnam/atlas/actions/workflows/verify.yml) [![Model quality](https://github.com/AnishChinnam/atlas/actions/workflows/evaluate.yml/badge.svg)](https://github.com/AnishChinnam/atlas/actions/workflows/evaluate.yml)

Investigate failed deployments and service incidents by voice or text. Follow the planner’s decisions, inspect the evidence behind each claim and see why an answer was revised.

[Replay a trace, benchmark the router or investigate a missing import](docs/operations-lab.md)

[Interactive replay](https://anishchinnam.github.io/atlas/workspace/) · [Live workspace](https://atlas-bhanuac.onrender.com/atlas/workspace/) · [Evaluation report](https://anishchinnam.github.io/atlas/)

[240 public cases](results/public-cases.jsonl) include the exact prompt, expected route, expected evidence keys and every recorded prediction. Rebuild with `python -m evals.public_cases` from the [saved measurements](results/strategies.json). These are synthetic checkout and search questions, not production incidents.

| Task | Correct out of 240 |
|---|---|
| Route selection | Pythia-70M 80, Pythia with LoRA 87, Qwen2.5-0.5B-Instruct 80 |
| Exact evidence set | Direct 45, serial 200, workers 200, reflection 240, uncapped 240 |

The five execution modes use the saved LoRA choice, not a full cross-product of models and modes. Reflection repairs omitted claims in a capped draft. Returning all claims matches it here. Neither result measures unrestricted answer quality.

[Recorded investigation](https://anishchinnam.github.io/atlas/workspace/) showing ten calls, including repeat uses of the nine available tools.

<img src="docs/call-trace.png" alt="Checkout and search trace from catalog lookup through comparison" width="650">

## Run locally with Docker

GitHub Actions verifies startup on Linux. Docker startup on macOS remains unverified.

From the repository root with Docker running, use `make local`. Open [localhost:8770](http://127.0.0.1:8770) and create a local account. The first run builds the frontend and Python image. No model key is required. `docker stop atlas-local` stops the server. The named Docker volume keeps the SQLite database.

## What runs

```mermaid
flowchart LR
    Request --> Planner --> Workers --> MCP
    MCP --> Evidence --> Draft --> Evaluator
    Evaluator -->|revise| Draft
    Evaluator -->|verified| Answer
```

The [MCP server](agent/server.py) registers **nine read-only tools**. Six handle the service catalog, retrieval, metrics, rates, policy checks and comparisons. Three inspect GitHub Actions failures, related PRs and Docker signals. Diagnostics use sample evidence until an operator enables a source. The historical evaluation replay preserves its original three-tool baseline.

## What the tests found

- [Routing study](docs/routing-robustness.md) — LoRA improved an 18-question holdout but scored 435/1,440 on a larger synthetic set, below the frozen model’s 480/1,440.
- [Incident study](docs/study.md) — compare routing strategies across 240 prompts. The rule-based planner knows the templates.
- [Evaluation code](evals/) — CI checks accuracy, latency and estimated token cost.

[Workspace setup](docs/workspace.md) · [Operations](docs/operations.md) · [Deployment diagnostics](docs/reference.md#deployment-diagnostics) · [Training and technical reference](docs/reference.md)

[Cost-aware routing and safety fixtures](docs/reference.md#cost-aware-routing) · [Search PDF manuals and screenshots locally](docs/reference.md#manual-and-screenshot-search)
