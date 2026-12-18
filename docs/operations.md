# Investigating an Atlas run

Sign in to the [local workspace](http://127.0.0.1:8770/atlas/workspace/), ask about checkout health and open **Operations**. Filter for blocked or failed runs and expand a row to see the trace ID, stopping point, timing and suggested next step. To reproduce a blocked run, set the tool limit to one, repeat the question, then reset the limits.

![Synthetic Atlas traces](operations.png)

The [public replay](https://anishchinnam.github.io/atlas/workspace/) uses five recorded synthetic runs. It never queries your services. Regenerate that snapshot with `.venv/bin/python -m scripts.record_operations` from the repository root using the local models and default settings.

## What passes

Atlas validates tool responses, checks runbook passages against local sources and compares the final answer line by line with the expected evidence. Extra, missing or repeated lines block release. A pass means the answer matches the evidence. A wrong runbook or an inaccurate monitor can still produce a wrong answer.

The agent has read-only tools. It cannot restart a service. Pattern checks also flag common credential formats, hidden control characters and attempts to override instructions. These checks can miss obfuscated secrets or block legitimate questions. Keep secrets out of prompts and files.

## Per-run limits

The sliders button beside the composer can lower server ceilings. Configure the server before startup.

| Variable | Default | Unit |
| --- | ---: | --- |
| ATLAS_MAX_SECONDS | 90 | Elapsed seconds |
| ATLAS_MAX_CALLS | 16 | Tool attempts including retries |
| ATLAS_MAX_TOKENS | 4096 | Input tokens across model passes |
| ATLAS_MAX_MICRO_USD | 50000 | Millionths of a dollar ($0.05) |
| ATLAS_USD_PER_MILLION | 0 | Estimated dollars per million input tokens |

Local inference incurs no provider charge. Set a rate to model spending. For example, at $2 per million inputs, 1,000 tokens cost an estimated $0.002. The estimate excludes infrastructure, output charges and external billing. A timed-out native model call can finish in the background. Atlas discards its result.

## Read-only PulseCheck monitoring

1. Follow [local setup](workspace.md). On a trusted, private instance with the feed unset, create and verify the operator account. Stop the server.
2. Give the process read access to a PulseCheck SQLite database with one enabled monitor each for checkout and search. Names are case-insensitive and may end in “ service”.
3. Replace the example values below and start the workspace.

```sh
export ATLAS_OPERATORS=operator
export ATLAS_PULSE_DB=/absolute/path/to/pulsecheck.db
.venv/bin/python workspace.py
```

Use commas without spaces for multiple usernames. With the feed set, registration and the legacy lab's unauthenticated investigations are disabled. Keep Atlas private. Saved conversations and files remain plaintext. Restrict access to the database and its backups.

Operations refreshes every 30 seconds while open. It compares failed checks over ten minutes with the checkout and search runbook thresholds. These are probe failures, not customer request counts. Missing, ambiguous or stale readings appear as unavailable. The newest check must be within three minutes. Atlas does not substitute sample values for a broken feed.

## Unattended monitoring

Set ATLAS_SCRAPE_USER to an authorized account and inject ATLAS_SCRAPE_TOKEN from a secret manager before startup. Use a random token of at least 32 characters. Put the same token in a restricted file at /etc/prometheus/atlas.token on the scraper. Merge [the scrape job](../ops/prometheus.yml) into a same-host Prometheus configuration and copy [the rules](../ops/atlas.rules.yml) alongside it. Validate with promtool and configure Alertmanager for notifications. The rules flag scrape failures, missing live data including fixture mode, and sustained policy breaches.

GET /api/metrics requires the bearer token and exports aggregate gauges. GET /api/operations uses the signed-in session. Both summarize the latest 100 runs for one account, including blocked and failed attempts in p95 latency. Atlas retains up to 200 trace records per account. Trace metadata excludes prompt text, tool payloads and raw exceptions. Conversation history is stored separately.
