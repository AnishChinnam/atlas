# Atlas

[![Portfolio regression](https://github.com/AnishChinnam/atlas/actions/workflows/verify.yml/badge.svg)](https://github.com/AnishChinnam/atlas/actions/workflows/verify.yml) [![Model quality](https://github.com/AnishChinnam/atlas/actions/workflows/evaluate.yml/badge.svg)](https://github.com/AnishChinnam/atlas/actions/workflows/evaluate.yml)

**Atlas investigates production incidents with a multi-agent system.** A planner routes each question to workers that search runbooks with BM25, compute service metrics and check policy. Answers cite the evidence they used. Nine MCP tools sit behind a Next.js and FastAPI interface with voice follow-ups. A GitHub Actions evaluation checks each change for accuracy, latency and cost regressions. A fine-tuned router improved on its initial holdout but did not hold up on 1,440 new prompts; see the [routing-robustness study](docs/routing-robustness.md).

[Open live Atlas](https://atlas-bhanuac.onrender.com/atlas/workspace/) · [Deploy your own temporary demo on Render](https://render.com/deploy?repo=https://github.com/AnishChinnam/atlas) · Choose the Free instance only. Simulated metrics and deterministic evidence selection run without a model API. The demo keeps its SQLite database on ephemeral disk. Use sample data only.

[Watch the short walkthrough](docs/walkthrough.mp4)

```mermaid
flowchart LR
    Question --> Planner --> MCP --> Evidence --> Evaluator --> Answer
```

[New study · Testing answer-order sensitivity on 1,440 questions](docs/routing-robustness.md)

[Open the interactive workspace demo](https://anishchinnam.github.io/atlas/workspace/) · [Setup and architecture](docs/workspace.md)

[Operations and safety](docs/operations.md) · Inspect failed runs, check answers against evidence, set per-run limits and monitor PulseCheck services.

Investigate a service incident, inspect every MCP tool call and revisit the evidence in a saved conversation. The local app combines a Next.js and TypeScript frontend with a FastAPI server, account-scoped document search and streamed agent activity.

![Atlas investigation workspace](docs/investigate.png)

[240-prompt study](docs/study.md) · [Watch the demo](docs/demo.gif)

<details>
<summary>Architecture and recorded walkthrough</summary>

```mermaid
flowchart LR
Question --> Planner --> Workers --> MCP
MCP --> BM25
MCP --> Metrics
BM25 --> Evidence
Metrics --> Evidence
Evidence --> Draft --> Evaluator
Evaluator -->|Revise| Draft
Evaluator -->|Accept| Answer
```

![Sample workflow](docs/demo.gif)

</details>

**[Explore the evaluation demo](https://anishchinnam.github.io/atlas/)**

Replay 12 saved cases from the three-tool baseline and compare the base and fine-tuned models on 18 prompts. The six-tool agent runs locally. Build the static preview with `python3 scripts/build_demo.py` and serve `site/`.

Local AI engineering studio for investigating service incidents with local models and read-only tools. Compare tool-backed answers, train a language model to route requests, and inspect failure cases in a browser.

![Atlas workspace](docs/workspace.png)

## Start

On the configured Mac, double-click Atlas.command or run `make serve`. Visit http://127.0.0.1:8770 to create a local account. The [workspace guide](docs/workspace.md) covers a lightweight installation and the optional PostgreSQL and Redis stack.

For the original standalone evaluation lab, run the following from this directory.

    .venv/bin/python studio.py

Open http://127.0.0.1:8765 and click **Run analysis**. Choose **Search recovery** for a single-source example. Try **Compare checkout metrics with policy** for parallel retrieval and computation. The saved examples use artificial ten-minute windows. Model requests run one at a time. Pages and reports load independently.

For a new installation, use uv and Python 3.11. Tested on Intel macOS. The download script retrieves pinned Hugging Face model revisions. The source archive excludes weights, adapters and the virtual environment.

    uv venv --python 3.11
    uv pip install --python .venv/bin/python -r requirements.txt
    bash fetch.sh
    .venv/bin/python -m tuning.train
    .venv/bin/python -m tuning.generative
    make build
    make serve

## 01 · Incident agent

    .venv/bin/python -m agent "Compare checkout and search against policy and include recovery"
    .venv/bin/python -m agent "What about search?"
    .venv/bin/python -m agent "How does it recover?"
    .venv/bin/python -m agent --forget
    .venv/bin/python -m unittest discover -s tests

Pass --thread NAME to separate command-line conversations. Browser sessions use a random HttpOnly, SameSite cookie. The context drawer can clear the current browser memory. SQLite retains up to eight compact service and topic records per thread, with a 1,600-character read budget and seven-day expiry checked on access. Raw prompts, responses and measurements are excluded. Follow-ups resolve the most recent scope and fetch fresh evidence.

### Execution

1. The MCP client discovers functions over stdio. A coordinator requests the service catalog. Explicit rules and a Pythia routing fallback decompose the request into a dependency graph. Atlas supports checkout and search.
2. A researcher retrieves Markdown runbook sections using SQLite FTS5 and BM25. A metrics analyst gathers counts and computes rates. Policy and comparison workers depend on the earlier results. Independent workers run concurrently in each round.
3. When several calls are eligible for one worker, Qwen selects the next action from a bounded list. The executor binds arguments from validated results, checks tool schemas and role permissions, and verifies numeric outputs. Calls are limited to 24 attempts per run with five seconds per attempt and one retry for connection errors or timeouts.
4. The generator uses Qwen to prioritize cited claims in an initial three-item brief. A deterministic evaluator checks missing, duplicate and unknown claim IDs. If needed, the generator rebuilds the answer with the evaluator feedback. Two failed attempts block the answer. This verifies coverage and provenance, not the truth of the source material.
5. Expand Run details to inspect dependencies, tool inputs, outputs, timings and review rounds. The live workspace and the saved three-tool baseline in Evaluations use separate paths. Run the historical benchmark with python -m evals.bench under the original fixture configuration.

### Read-only PulseCheck integration

    ATLAS_PULSE_DB=/absolute/path/to/pulsecheck.db ATLAS_PORT=8777 .venv/bin/python studio.py

Use an existing PulseCheck SQLite database with monitors named Checkout and Search, optionally suffixed with “ service”. Only the last ten minutes of checks are counted. Missing or ambiguous monitors and empty windows block the decision. The local Markdown policies still apply. Leave ATLAS_PULSE_DB unset for bundled data.

### Scope

The server is restricted to loopback. A single model lane returns HTTP 429 when occupied. The 90-second async deadline does not kill native inference threads. There is no public authentication, distributed queue, deployment service or automatic remediation. Use a private machine. The tool allowlist is deliberately narrow. Ambiguous phrasing can be misrouted. Confirm policies and evidence before acting.

## 02 · [LoRA experiments](docs/training.png)

The two training commands above produce separate adapters. Both use 72 synthetic prompts and 18 held-out prompts with reserved service names and question templates.

| Experiment | Baseline | Adapted | Trainable parameters |
|---|---:|---:|---:|
| Classification head and LoRA | 6/18 | 14/18 | 99,840 |
| Causal LM with A/B/C decoding | 6/18 | 14/18 | 98,304 |
| Same causal LM with unrestricted next token | 0/18 | 14/18 | 98,304 |

The classification baseline has a random head. The causal experiment uses Pythia-70M and optimizes next-token cross-entropy for the answer letter. Rank-8 LoRA updates query, key and value projections. Final epoch loss increased relative to epoch four. A larger study should add a validation split for checkpoint selection. These results describe a narrow task.

## 03 · [Regression and generation evaluation](docs/evaluation.png)

    .venv/bin/python -m evals.bench
    .venv/bin/python -m evals.bench --free
    .venv/bin/python -m evals.bench --generate

The first command checks routing, tool calls and expected answer substrings. The other commands also record free-form and constrained drafts respectively. See results/free.json and results/benchmark.json for paired results. Refresh the dashboard after rerunning. Saved evaluation latency includes initial model loading on first use and excludes MCP startup.

All 12 fixed regression cases passed the three deterministic checks. Two abstained. Of the ten remaining cases, zero free-form drafts and all ten constrained drafts matched every source line. Exact matching rejects paraphrases and is guaranteed by construction for the constrained writer. It does not measure semantic truth. The small fixture overlaps training vocabulary.

## 04 · Coding-agent harness

`harness/` lets an agent read, edit and test a small Python project inside a workspace.

- **Tools:** `read_file`, `write_file`, `list_files`, `run_tests`, `finish`. Every call is checked against a JSON schema before it runs.
- **Sandbox:** paths are confined to the workspace, commands are allowlisted (`python -m unittest` only), and each run has a 10-second timeout, a CPU limit and a file-size limit. On macOS the memory limit is not enforced. This is process isolation, not a container.
- **Grading:** `finish` only counts if the locked tests pass. The agent cannot change them.
- **Failure labels:** `harness` (a bug in this code), `model` (invalid action or a premature finish), `runtime` (API failure or step budget), `product` (sandbox limit hit on a legitimate call).
- **Traces:** each run writes one JSON line per step to `results/harness/`.
- **Ablations:** `python -m harness.ablate` runs each fixture under four strategies (tool set and step budget) and reports solve rate, labels, median latency and tokens.

```sh
.venv/bin/python -m harness.ablate --policy scripted     # checks the pipeline, no model
ANTHROPIC_API_KEY=... .venv/bin/python -m harness.ablate --policy anthropic --repeats 3
```

The scripted policy replays a known fix, so its results show that the pipeline works. They say nothing about model quality. Model results need the Anthropic run. Three fixtures are small, so treat solve-rate differences as a starting point, not a verdict.

## Python practice

Start with [the recall exercises](practice/README.md). The reference solutions have separate tests.

## Interactive interface

Open Operations, expand a run and choose **Explore execution map**. React Flow shows recorded stages around the selection. The initial selection is the longest stage. Use the slider or arrow buttons to inspect the others. The diagram shows observed stage order, not a dependency graph.

The opening scene uses finite Web Animations and native scrolling with no continuous JavaScript render loop. Reduced motion skips the entrance effects. Rebuild the checked-in browser bundles from the repository root with `cd web && npm ci && npm run build:effects`. Source files live in `web/effects/`. [Library notices](web/public/frontend-notices.txt)

### Hybrid search for private files

In the local workspace, upload a document, select the private library and ask a question. For example, “undo rollout” can retrieve “rollback a failed deployment.” SQLite FTS5 ranks passages with BM25. A second ranking uses cosine similarity over 12 hand-written synonym groups. Reciprocal rank fusion (k=60, up to 30 candidates per ranking) returns three passages with source labels. The index is rebuilt in memory from the current account's files. No model download or external embedding service is required. The public replay has no private uploads.

Run `python -m unittest discover -s tests -p test_library.py`. On six short documents, both methods ranked the right document first for six literal queries. On six hand-picked synonym queries BM25 found none and hybrid search found all six. These examples exercise known vocabulary and do not estimate performance on unseen language. The separate runbook evaluation still measures lexical retrieval.

### Voice in the workspace

Choose **Ask by voice** in a supported browser and grant microphone access. In the public replay, say “checkout”, “recovery” or “compare”. Sign in locally for free-form questions and follow-ups through the existing investigation pipeline.

The browser may send audio to its speech service. Atlas receives the final transcript as a normal question and applies normal history retention. Avoid sensitive spoken input. Recognition runs one English turn at a time. Interrupt & ask starts another turn. Stop voice cancels recording or playback and leaves submitted investigations running. Spoken previews omit citation markers and cover up to 600 characters. Check the full answer and evidence on screen. Timing starts at final transcript and ends when playback starts.

For a simulated smoke test with Playwright and Chrome installed, run
`REPLAY_URL=https://anishchinnam.github.io/atlas/workspace/ node web/tests/voice.cjs`.
This tests UI state transitions without microphone hardware.

### Retrieval and incident response

Run `scripts/dense_models.sh` after installing requirements.txt, then `ATLAS_DENSE=1 make serve`. This opt-in path fuses BM25 with local MiniLM vectors, then jointly scores up to 12 query-passage pairs with a cross-encoder. The default still works without model downloads. Embeddings are recomputed per search and kept out of shared storage. The CPU regression checks a paraphrase and account isolation separately. Measure performance on your corpus before enabling this for large libraries.

Set ATLAS_PULSE_DB to a PulseCheck SQLite file and schedule `python -m agent.incidents` with one scheduler. Open Checkout and Search incidents get a read-only investigation under .state/incidents. The scan skips completed report IDs. No alert is sent and no remediation runs.

### Model selection

The existing two-pass evidence evaluator also supports an ordered JSON array in ATLAS_GATEWAY. Each entry has url (full HTTPS chat-completions endpoint), model, key_env (environment variable name) and max_microusd (operator-supplied per-request ceiling). Set ATLAS_RUN_MICROUSD to the per-investigation allowance. Attempts reserve their maximum even on failure. These are estimated reservations, not invoices. The default has no external endpoint. Enabling this explicitly sends questions and incident evidence to the configured providers. Missing keys, exhausted retries or budget fall back to local evidence. Responses only select evidence IDs. The trace shows reported tokens, reservations and elapsed milliseconds.

For an operator-managed Docker host, set ATLAS_DB_PASSWORD and ATLAS_PUBLIC_HOST and use `docker compose -f compose.yaml -f compose.https.yaml up -d --build`. Point the hostname at that host before starting Caddy. The edge subnet must be free. The lightweight image uses the deterministic investigation path. Keep private monitoring data off public instances.

### Distributed admission and connected demo

With REDIS_URL set, each authenticated /api/run request consumes one account token before the investigation starts. An atomic Lua script uses the Redis clock across replicas. ATLAS_BURST defaults to 10, ATLAS_RPS to 1 and ATLAS_DAILY_RUNS to 500 per UTC day. An exhausted bucket returns 429. If configured Redis is unreachable, admission returns 503. Without REDIS_URL these distributed controls are disabled.

The optional provider gateway still enforces ATLAS_RUN_MICROUSD. With Redis, each attempt also reserves the operator's maximum charge against ATLAS_DAILY_MICROUSD (default zero). Failed attempts consume reservations. These are internal limits, not provider billing data. Three failures within a minute open a shared 30-second breaker per endpoint and model. The gateway moves to the next provider or local evidence. A 120-second ranking cache normalizes three synonym pairs and keys by user, evidence, provider configuration and feedback. It stores only complete key orders. It is intentionally narrower than embedding similarity. Redis eviction or a reset can lose counters, so use a dedicated persistent instance for enforcement.

Run `ATLAS_TEST_REDIS=redis://127.0.0.1:6379/4 python -m unittest discover -s tests -p test_admission.py` on a disposable Redis. Four policy instances share one account across 1,000 calls from 16 threads. The test sets a 20-run cap and verifies exactly 20 admissions. A separate test simulates a provider timeout, failover and isolated cache hits without API spend.

For an isolated local demo, place atlas, pulsecheck and rowforge beside each other with each Python environment in .venv. Build the Atlas web UI first. Install redis-server on PATH or set REDIS_SERVER. Set ROWFORGE_DIR and PULSECHECK_DIR for alternate locations. Run `python scripts/connected_demo.py`. Open the three printed links and enter the temporary read key in Service activity. Register disposable local accounts, ask Atlas for the checkout failure rate and upload a sample CSV to RowForge. Two workers share the queue. Ctrl+C removes the lab databases. This launcher does not enable external model APIs.

Standalone servers can set PULSE_TRACES_URL to the private PulseCheck /v1/traces endpoint and PULSE_INGEST_KEY to its writer credential. Best-effort OTLP JSON spans identify investigations and their MCP calls without exporting questions or evidence.

### Deployment diagnostics

Open the [recorded workspace](https://anishchinnam.github.io/atlas/workspace/) and choose “Why did the latest deployment fail?” to inspect three simulated MCP calls. The live workspace uses the same sample when neither source is configured.

For live data, start with a private, trusted local installation and create the operator account before enabling the tools. Verify account ownership first. Set ATLAS_OPERATORS to that account name. Enabling either source disables new registrations and restricts diagnostics to those operators. Run Atlas again after configuration.

- ATLAS_ACTIONS_REPO selects one owner/repository. For private metadata or authenticated downloads, ATLAS_ACTIONS_TOKEN accepts a dedicated read-only credential scoped to Actions, contents and pull requests. An optional local alternative for public repositories is ATLAS_USE_GH_CLI=1 with an authenticated GitHub CLI supporting --allow-escape-sequences. The CLI handles log downloads only. Raw log text stays in the subprocess pipe.
- ATLAS_DOCKER_CONTAINER selects one container name on a trusted local Docker host. The fixed command reads up to 200 recent log lines from the last 30 minutes. Run on a machine with the Docker CLI configured. Do not mount a Docker socket into a public app.
- The MCP methods workflow_failure, related_changes and container_signals read the latest failed run, up to three failed jobs, associated pull requests, first page of changed files and selected container signals. An older failed run may already be fixed. Container logs use a separate time window. The report shows associations and suggested checks, not proof of causation. There are no restart, merge or deploy tools. Never expose the stdio process to untrusted clients.

### Prompt regression checks

[Model quality](https://github.com/AnishChinnam/atlas/actions/workflows/evaluate.yml) runs on pull requests, main pushes and manual dispatches. It downloads pinned CPU model checkpoints, trains the router, warms the models and exercises eight synthetic cases over MCP. With the models installed, run `ATLAS_USD_PER_MILLION=1 python -m evals.gate`. Review evaluation.md and evaluation.json or the workflow summary and artifact.

The reference is evals/baseline.json from the target revision when available. Missing cases, failed answer or citation checks, latency above 30 seconds or above both 2.5 seconds and four times reference, and input token or estimated cost growth above 20% plus a small allowance fail the check. The allowance is 16 tokens or USD 0.000016. The estimate prices measured model input tokens at a hypothetical USD 1 per million, excluding training, downloads, retrieval and hosting. This is a local, constrained selection benchmark. A failing workflow blocks merging only when configured as a required check.

### Private document retrieval

Uploads now store passage boundaries and optional vectors alongside the file in one transaction. Deleting the file removes that index. Historical answers may retain cited excerpts. Older unindexed files can still be queried. Atlas builds a temporary account-scoped FTS5 index for each search. The connected lab enables vector search when both checkpoints are installed. The lightweight web container uses lexical and synonym search.

Run `sh scripts/dense_models.sh` with the full Python dependencies, then `python -m evals.retrieval_compare`. [Recorded measurements](results/retrieval-comparison.json) compare lexical, vector, reciprocal rank fusion and cross-encoder reranking on 16 queries plus eight unrelated prompts. Fusion ranks up to 12 candidates. If every reranker score falls below the cutoff, a semantic leader with cosine similarity of at least 0.35 can be retained. These small hand-written examples informed tuning. They cannot estimate general accuracy.

Each excerpt is independently reconstructed from the account's source document before release. Changed text, missing citations and incorrect passage labels fail verification. This enforces extractive grounding, not factual correctness of uploaded documents. When no passage qualifies, Atlas abstains.
