# Investigation workspace

See [Operations and safety](operations.md) for limits, trace retention and monitoring. Configuring a live PulseCheck feed disables registration and requires an operator allowlist.

Atlas runs locally at http://127.0.0.1:8770. The [public demonstration](https://anishchinnam.github.io/atlas/workspace/) replays three saved runs against synthetic data. It has no sign-in form or upload service for visitors.

## Appearance

Open **Appearance** in the header or the evaluation lab sidebar. On small screens use the sun, moon or monitor icon. Light and Dark stay fixed. System follows the device and is the default. The selection is saved in browser storage for this site and updates other tabs on the same origin.

## First investigation

1. Create a local account with a username and a password of at least ten characters. Use the same hostname when returning. There is no email recovery.
2. Choose **Compare checkout and search health**. During execution the browser shows each MCP call as it starts and finishes. Compare the two failure rates against their thresholds and expand **Inspect execution** to read the plan, tool arguments, outputs and evaluator decisions.
3. Ask **What is the checkout failure rate?** and then **What about its recovery?** Atlas takes the service name from recent turns and fetches fresh evidence.
4. Open **Library** and upload a UTF-8 Markdown or text file. Try a note containing “Escalate the gateway incident after five failed probes.” Choose **Search library** and ask “When do we escalate the gateway incident?” Select the metrics source to go back to the incident agent.
5. Sign out and sign back in to reopen the conversation. Deleting a file removes it from future searches. Delete the conversation separately to remove saved excerpts.

## Design

```mermaid
flowchart TD
  Browser[Next.js static export] -->|Same-origin requests| API[FastAPI]
  API --> SQL[(SQLite or PostgreSQL)]
  API --> Limiter[Redis or SQL login limiter]
  API --> Planner
  Planner --> Workers --> MCP[Read-only MCP server]
  MCP --> Evidence --> Generator --> Evaluator
  Evaluator -->|Revise| Generator
  Evaluator -->|Accepted| Stream[NDJSON stream]
  Workers -->|Tool events| Stream
  API -->|Private files only| FTS[FTS5 BM25]
  FTS -->|Quoted passages| Stream
  Stream --> Browser
```

A single process serializes model execution. The browser receives events for planning, tool starts and results, review and completion. Only a finished run is committed. Partial model text is never presented as verified. Evidence review checks completeness against claim IDs. It cannot establish that an upstream source is correct.

The default store is `.state/workspace.db`. Accounts use Argon2id hashes, hashed random session identifiers and HTTP-only SameSite cookies with a seven-day lifetime. Files and history are plaintext on the server. Keep the service on loopback and use sample data. The original lab is separate from account history. By default, account creation is open, and there is no tenant administration or hosted-service hardening.

Library queries build an in-memory SQLite FTS5 index from the signed-in user's files (20 files maximum, 256 KiB each). The top three passages are returned with filenames and passage IDs. When local weights are present, Qwen selects the lead passage. Uploaded text never changes tool permissions or incident thresholds. Rebuilding the index avoids stale data after deletion at the cost of query time. This is extractive search, with no semantic embeddings or unrestricted generation.

## Install

Use Python 3.11 with SQLite FTS5, Node.js 22 and npm. Run from the repository root.

```sh
uv venv --python 3.11
uv pip install -r requirements-web.txt
make build
make serve
```

This runs in rules mode without weights, using the same MCP tools and deterministic task ordering. For local inference install the full requirements and follow the model setup in the [README](../README.md). Restart after training. The first analysis can take longer while loading models. Run the workspace tests with `.venv/bin/python -m unittest discover -s tests -p test_workspace.py`. For the full suite install the complete requirements and run `make test`.

## Optional Compose stack

Set ATLAS_DB_PASSWORD to a random hex string and keep it stable for the lifetime of the database volume. Run `docker compose up --build`. The app binds to loopback port 8770. Stop any native server on that port first. The lightweight container uses rules mode, PostgreSQL for persistence and Redis for login throttling. PostgreSQL and Redis have no published ports. To use existing services set DATABASE_URL (postgresql+psycopg) and REDIS_URL. Use one server process.

## Public build

`make replay` builds in a temporary directory with NEXT_PUBLIC_REPLAY=1. Publish only the generated site directory. The three checked-in fixtures in web/app/workspace/replays.json are simulated MCP investigations. Never substitute a private account export or upload the local database.
