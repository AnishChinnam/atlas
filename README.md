# Atlas

[![Portfolio regression](https://github.com/AnishChinnam/atlas/actions/workflows/verify.yml/badge.svg)](https://github.com/AnishChinnam/atlas/actions/workflows/verify.yml) [![Model quality](https://github.com/AnishChinnam/atlas/actions/workflows/evaluate.yml/badge.svg)](https://github.com/AnishChinnam/atlas/actions/workflows/evaluate.yml)

Investigate failed deployments and service incidents by voice or text. Follow the planner’s decisions, inspect the evidence behind each claim and see why an answer was revised.

[Interactive replay](https://anishchinnam.github.io/atlas/workspace/) · [Live workspace](https://atlas-bhanuac.onrender.com/atlas/workspace/) · [Evaluation report](https://anishchinnam.github.io/atlas/)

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
