# Replay, routing and support

Run from the repository root in the Python environment with `requirements-web.txt` installed.

## Rebuild an investigation

```sh
mkdir -p .state
python -m agent.replay .state/checkout.json --record 'Check checkout against policy and include recovery' --html .state/checkout.html
python -m agent.replay .state/search.json --record 'Check search against policy and include recovery'
python -m agent.replay .state/checkout.json --compare .state/search.json --html .state/compare.html
```

Create the directory first with `mkdir -p .state`. Output files must be new. Open the HTML locally and expand each step. The recorded run uses MCP, a fixed planner route, deterministic worker selection and local evidence ordering. Unset ATLAS_GATEWAY for local recording. Explicitly opting into a configured gateway with --allow-gateway may send evidence externally and incur charges.

Playback never calls a model or tool. It rebinds arguments, validates recorded results against the current runbooks and checks the recorded ordering against the evidence set. A changed rate should cause divergence. This checks consistency, not authenticity. Timings are measured per call and concurrent steps may overlap. Zero reported tokens may mean usage was unavailable. Reservations are upper bounds. Records omit raw questions and provider responses but contain operational metrics and runbook excerpts. Keep them private.

## Model selection

Run `python -m agent.routing_bench` for five synthetic policy decisions with mocked HTTP. The expected selections are economy, balanced, deep, local and local. These are policy checks, not measurements of model quality.

For a configured ATLAS_GATEWAY, set ATLAS_COST_ROUTING=1 to try the cheapest eligible provider first. Supply measured quality (0–1) and p95_ms per provider. ATLAS_MIN_QUALITY sets a score floor and ATLAS_ROUTE_MS sets the shared ranking time budget across retries and revisions. Missing scores count as zero. A time budget excludes providers without a positive estimate. Late rankings are discarded. HTTP timeouts apply per operation, so the budget is not a hard wall-clock deadline. Existing circuit breakers still require the Redis policy. Inspect routing_decisions for filtered models and gateway for calls and fallback.

## Triage a missing Python dependency

```sh
cd examples/support
PYTHONPATH=../.. python -m agent.support --issue issue.txt --source client.py --lock requirements.lock
```

Use --logs FILE for telemetry or replace --issue with --github NUMBER to read an issue from ATLAS_ACTIONS_REPO. Only an unambiguous module, direct import and matching exact numeric lock pin can produce a suggestion. Check the package identity and pin yourself. The local probe deliberately excludes site packages. It demonstrates missing lookup in a clean interpreter, not a reproduction of the customer's deployment. With the atlas-demo image built locally, --docker checks its installed packages in a read-only, network-disabled container. Neither probe runs the checkout.

After review, repeat with --approve-export fix.patch and inspect it with `git apply --check fix.patch`. Export never edits the manifest, installs packages or opens a PR. The diff includes nearby manifest lines, so keep it private.
