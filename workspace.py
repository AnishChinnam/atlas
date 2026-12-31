"""Single-origin Atlas workspace. Run one server process per model instance."""

import asyncio
import hashlib
import json
import logging
import os
import re
import secrets
import time
from contextlib import suppress
from dataclasses import asdict
from pathlib import Path
from urllib.parse import unquote

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent import controls, operations, diagnosis
from agent.engine import investigate
from agent.library import search, index_file, verify_quotes
from agent.run import connect, constrained
from studio import app as lab
from studio import gate, index

passwords = PasswordHasher()


def uid():
    return secrets.token_hex(24)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def fail(code, message):
    raise HTTPException(code, message)


def query(db, sql, **args):
    return (
        [dict(r) for r in db.execute(text(sql), args).mappings()]
        if sql.lstrip().lower().startswith("select")
        else db.execute(text(sql), args)
    )


class History:
    def __init__(self, turns):
        self.turns = turns
        self.state = None

    def read(self, key):
        return [r["memory"] for r in self.turns if r.get("memory")][-8:][::-1]

    def save(self, key, state):
        self.state = state


class Extract:
    def draft(self, q, claims, feedback):
        return list(claims) if feedback else list(claims)[:3]


def create(url=None, *, use_models=None):
    ceiling = controls.Limits.server()
    rate = controls.price()
    engine = create_engine(
        url or os.getenv("DATABASE_URL", "sqlite:///.state/workspace.db"),
        pool_pre_ping=True,
    )
    with engine.begin() as db:
        for table, columns in {
            "accounts": "name text primary key, hash text not null",
            "sessions": "token text primary key, owner text, expires bigint",
            "threads": "id text primary key, owner text, title text, updated bigint",
            "runs": "id text primary key, thread text references threads(id), created bigint, payload text",
            "passages": "file_id text primary key, payload text not null",
            "files": "id text primary key, owner text, name text, body text, unique(owner,name)",
            "telemetry": "id text primary key, owner text, created bigint, data text",
            "attempts": "ip text, stamp bigint",
        }.items():
            query(db, f"create table if not exists {table} ({columns})")
        for table, col in [
            ("runs", "thread"),
            ("threads", "owner"),
            ("sessions", "expires"),
        ]:
            query(db, f"create index if not exists {table}_{col} on {table}({col})")
        query(
            db,
            "create index if not exists trace_owner_time on telemetry(owner,created)",
        )
    cache = None
    if os.getenv("REDIS_URL"):
        import redis

        cache = redis.Redis.from_url(os.environ["REDIS_URL"], socket_timeout=2)
    models = (
        all(Path("models", x, "config.json").exists() for x in ("pythia", "writer"))
        and Path("models/router/adapter_config.json").exists()
    )
    if use_models is not None:
        models = use_models
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.engine = engine
    hosts = ["localhost", "127.0.0.1", "testserver"]
    render_demo = os.getenv("ATLAS_RENDER_DEMO") == "1"
    public_host = (
        os.environ["RENDER_EXTERNAL_HOSTNAME"]
        if render_demo
        else os.getenv("ATLAS_PUBLIC_HOST")
    )
    if public_host:
        if not re.fullmatch(r"[a-z0-9.-]+", public_host):
            raise ValueError("Set a single hostname")
        hosts.append(public_host)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.get("/healthz")
    async def healthz():
        return {"status": "ready"}

    @app.middleware("http")
    async def guard(req: Request, call_next):
        # Render terminates TLS before forwarding requests to the private container.
        if render_demo and req.headers.get("host") == public_host:
            if (
                req.headers.get("x-forwarded-proto", "").split(",")[0].strip()
                != "https"
                and req.scope["path"] != "/healthz"
            ):
                return JSONResponse({"detail": "HTTPS required"}, 403)
            req.scope["scheme"] = "https"
        if (
            public_host
            and req.url.hostname == public_host
            and req.url.scheme != "https"
        ):
            return JSONResponse({"detail": "HTTPS required"}, 403)
        if req.url.path.startswith("/api/") and req.method != "GET":
            if req.headers.get("x-atlas") != "1" or req.headers.get(
                "origin", str(req.base_url).rstrip("/")
            ) != str(req.base_url).rstrip("/"):
                return JSONResponse({"detail": "Origin mismatch"}, 403)
            size = req.headers.get(
                "content-length", "0" if req.method == "DELETE" else ""
            )
            if not size.isdigit() or int(size) > 270000:
                return JSONResponse({"detail": "Request too large"}, 413)
        res = await call_next(req)
        if req.url.path.startswith("/api/"):
            res.headers["Cache-Control"] = "no-store"
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["X-Frame-Options"] = "DENY"
        return res

    def owner(req, db, required=True):
        rows = query(
            db,
            "select owner from sessions where token=:t and expires>:n",
            t=digest(req.cookies.get("atlas_sid", "")),
            n=int(time.time()),
        )
        if rows:
            return rows[0]["owner"]
        if required:
            fail(401, "Sign in to continue.")

    @app.get("/api/state")
    def state(req: Request):
        with engine.begin() as db:
            user = owner(req, db, False)
            return dict(
                user=user,
                limits=asdict(ceiling),
                rate=float(rate),
                models=models,
                source="PulseCheck"
                if os.getenv("ATLAS_PULSE_DB")
                else "Simulated metrics",
                threads=query(
                    db,
                    "select id,title from threads where owner=:u order by updated desc",
                    u=user,
                )
                if user
                else [],
                files=query(
                    db, "select id,name from files where owner=:u order by name", u=user
                )
                if user
                else [],
            )

    def record(db, user, trace):
        trace["created"] = int(time.time())
        query(
            db,
            "insert into telemetry values (:id,:u,:n,:d)",
            id=trace["id"],
            u=user,
            n=time.time_ns(),
            d=json.dumps(trace),
        )
        query(
            db,
            "delete from telemetry where owner=:u and id not in (select id from telemetry where owner=:u order by created desc limit 200)",
            u=user,
        )

    def require_feed_access(user):
        if os.getenv("ATLAS_PULSE_DB") and user not in os.getenv(
            "ATLAS_OPERATORS", ""
        ).split(","):
            fail(403, "Live monitoring requires an authorized operator.")

    def read_report(user):
        with engine.begin() as db:
            data = query(
                db,
                "select data from telemetry where owner=:u order by created desc limit 100",
                u=user,
            )
        report = operations.snapshot([json.loads(r["data"]) for r in data])
        report.update(limits=asdict(ceiling), rate=float(rate))
        return report

    @app.get("/api/operations")
    def operations_view(req: Request):
        with engine.begin() as db:
            user = owner(req, db)
        require_feed_access(user)
        return read_report(user)

    @app.get("/api/metrics")
    def metrics(req: Request):
        key = os.getenv("ATLAS_SCRAPE_TOKEN", "")
        account = os.getenv("ATLAS_SCRAPE_USER", "")
        if (
            len(key) < 32
            or not account
            or not secrets.compare_digest(
                req.headers.get("authorization", "").encode(),
                ("Bearer " + key).encode(),
            )
        ):
            fail(403, "Scraper access disabled or unauthorized.")
        require_feed_access(account)
        return PlainTextResponse(
            operations.prometheus(read_report(account)),
            media_type="text/plain; version=0.0.4",
        )

    @app.post("/api/auth/{action}")
    async def auth(action: str, req: Request, data: dict):
        token = uid()
        now = int(time.time())
        if action == "logout":
            with engine.begin() as db:
                query(
                    db,
                    "delete from sessions where token=:t",
                    t=digest(req.cookies.get("atlas_sid", "")),
                )
            res = JSONResponse({})
            res.delete_cookie("atlas_sid")
            return res
        name = str(data.get("name", "")).lower().strip()
        pw = data.get("password")
        if (
            action not in ("login", "register")
            or not re.fullmatch("[a-z0-9_.-]{3,40}", name)
            or not isinstance(pw, str)
            or not 10 <= len(pw) <= 128
        ):
            fail(400, "Use a 3–40 character username and a 10–128 character password.")
        ip = req.client.host
        if cache:
            key = f"atlas:login:{ip}:{now // 60}"
            count, _ = await asyncio.to_thread(
                cache.pipeline().incr(key).expire(key, 120).execute
            )
        else:
            with engine.begin() as db:
                query(db, "delete from attempts where stamp<:t", t=now - 60)
                query(db, "insert into attempts values (:ip,:t)", ip=ip, t=now)
                count = query(
                    db, "select count(*) as n from attempts where ip=:ip", ip=ip
                )[0]["n"]
        if count > 12:
            fail(429, "Too many attempts. Wait one minute.")
        if action == "register" and (
            os.getenv("ATLAS_PULSE_DB") or diagnosis.enabled()
        ):
            fail(
                403,
                "New registrations are disabled when live monitoring is configured.",
            )
        if action == "register":
            hashed = await asyncio.to_thread(passwords.hash, pw)
            try:
                with engine.begin() as db:
                    query(db, "insert into accounts values (:u,:h)", u=name, h=hashed)
            except IntegrityError:
                fail(409, "Username unavailable.")
        else:
            with engine.begin() as db:
                rows = query(db, "select hash from accounts where name=:u", u=name)
            try:
                if not rows or not await asyncio.to_thread(
                    passwords.verify, rows[0]["hash"], pw
                ):
                    fail(401, "Invalid credentials.")
            except VerifyMismatchError:
                fail(401, "Invalid credentials.")
        with engine.begin() as db:
            query(
                db,
                "delete from sessions where expires<=:n or token=:t",
                n=now,
                t=digest(req.cookies.get("atlas_sid", "")),
            )
            query(
                db,
                "insert into sessions values (:t,:u,:n)",
                t=digest(token),
                u=name,
                n=now + 604800,
            )
        res = JSONResponse({"user": name})
        res.set_cookie(
            "atlas_sid",
            token,
            max_age=604800,
            httponly=True,
            samesite="strict",
            secure=req.url.scheme == "https",
        )
        return res

    @app.post("/api/files")
    async def upload(req: Request):
        name = unquote(req.headers.get("x-filename", ""))
        if not re.fullmatch(r"[\w .()-]{1,94}\.(txt|md)", name, re.I):
            fail(400, "Use a plain .txt or .md filename.")
        try:
            body = (await req.body()).decode("utf-8-sig").strip()
        except UnicodeError:
            fail(400, "Expected UTF-8 text.")
        if not body or "\x00" in body or len(body.encode()) > 262144:
            fail(400, "Choose a text file up to 256 KB.")
        try:
            controls.screen(name)
            controls.screen(body)
        except controls.Stop:
            fail(
                422,
                "File blocked. Remove credentials, hidden control characters or instruction overrides.",
            )
        with engine.begin() as db:
            owner(req, db)
        async with gate:
            payload = await asyncio.to_thread(index_file, name, body)
        try:
            with engine.begin() as db:
                user = owner(req, db)
                if (
                    query(db, "select count(*) as n from files where owner=:u", u=user)[
                        0
                    ]["n"]
                    >= 20
                ):
                    fail(409, "Library limit reached (20 files).")
                file_id = uid()
                query(
                    db,
                    "insert into passages values (:id,:payload)",
                    id=file_id,
                    payload=payload,
                )
                query(
                    db,
                    "insert into files values (:id,:u,:n,:b)",
                    id=file_id,
                    u=user,
                    n=name,
                    b=body,
                )
        except IntegrityError:
            fail(409, "A file with that name already exists.")
        return {}

    def history(db, user, tid):
        if not query(
            db, "select id from threads where id=:id and owner=:u", id=tid, u=user
        ):
            fail(404, "Conversation unavailable.")
        return [
            json.loads(r["payload"])
            for r in query(
                db, "select payload from runs where thread=:id order by created", id=tid
            )
        ]

    @app.get("/api/threads/{tid}")
    def get_thread(tid: str, req: Request):
        with engine.begin() as db:
            return history(db, owner(req, db), tid)

    @app.delete("/api/{kind}/{item}")
    def remove(kind: str, item: str, req: Request):
        with engine.begin() as db:
            user = owner(req, db)
            if kind == "threads":
                history(db, user, item)
                query(db, "delete from runs where thread=:id", id=item)
            elif kind == "files":
                query(
                    db,
                    "delete from passages where file_id in (select id from files where id=:id and owner=:u)",
                    id=item,
                    u=user,
                )
            else:
                fail(404, "Unknown item.")
            query(db, f"delete from {kind} where id=:id and owner=:u", id=item, u=user)
        return {}

    @app.post("/api/run")
    async def run(req: Request, data: dict):
        q = data.get("q", "")
        if not isinstance(q, str) or not 0 < len(q.strip()) <= 400:
            fail(400, "Enter a question up to 400 characters.")
        q = q.strip()
        try:
            limits = ceiling.tighten(data.get("limits", {}))
        except ValueError:
            fail(400, "Choose limits within the server ceilings.")
        tid = data.get("thread") or uid()
        if not isinstance(tid, str) or not re.fullmatch("[a-f0-9]{48}", tid):
            fail(400, "Invalid thread.")
        library = data.get("library") is True
        deployment = not library and diagnosis.requested(q)
        with engine.begin() as db:
            user = owner(req, db)
            if deployment:
                if not diagnosis.allowed(user):
                    fail(403, "Deployment diagnostics require an authorized operator.")
            elif not library:
                require_feed_access(user)
            memory = History(history(db, user, tid) if data.get("thread") else [])
            files = (
                query(
                    db,
                    "select name,body,payload from files left join passages on files.id=passages.file_id where owner=:u order by name",
                    u=user,
                )
                if library
                else []
            )
        if library and not files:
            fail(400, "Upload a document first.")

        policy = None
        if cache is not None:
            from agent.policy import Policy

            policy = Policy(cache, user)
            try:
                allowed = await asyncio.to_thread(policy.admit)
            except redis.RedisError:
                fail(503, "Admission service temporarily unavailable.")
            if not allowed:
                fail(429, "Account request limit reached.")

        async def stream():
            queue = asyncio.Queue()
            meter = controls.Meter(limits, rate)
            attempts = []
            spans = []
            started_ns = time.time_ns()

            def trace(status, reason=None):
                report = meter.report(status, reason)
                report["attempts"] = attempts
                report["source"] = (
                    "library"
                    if library
                    else ("pulsecheck" if os.getenv("ATLAS_PULSE_DB") else "fixture")
                )
                if deployment:
                    report["source"] = (
                        "deployment" if diagnosis.enabled() else "fixture"
                    )
                return report

            def emit(kind, value):
                if kind == "tool":
                    spans.append(
                        (
                            value["function"],
                            time.time_ns(),
                            value["ms"],
                            value["status"],
                        )
                    )
                    attempts.append(
                        {k: value[k] for k in ("task", "attempt", "status", "ms")}
                    )
                queue.put_nowait(dict(kind=kind, value=value))

            async def work():
                completed = False
                token = controls.current.set(meter)
                try:
                    meter.stage("input_check")
                    controls.screen(q, question=True)
                    if not library and not re.search(r"[a-zA-Z]", q):
                        raise controls.Stop("unsupported_input")
                    meter.stage("queue")
                    async with asyncio.timeout(limits.seconds), gate:
                        meter.check()
                        meter.stage("retrieval" if library else "mcp_connect")
                        emit(
                            "phase",
                            "Searching private documents"
                            if library
                            else "Connecting to MCP",
                        )
                        if deployment:
                            async with connect(deployment=True) as session:
                                result = await diagnosis.diagnose(session, q, emit)
                        elif library:
                            documents = [(f["name"], f["body"]) for f in files]
                            hits = await asyncio.to_thread(
                                search,
                                documents,
                                q,
                                indexed={f["name"]: f["payload"] for f in files},
                            )
                            for h in hits:
                                controls.screen(h["text"])
                                controls.screen(h["source"])
                            meter.stage("ranking")
                            emit("review", [h["source"] for h in hits])
                            answer = "\n".join(
                                h["text"] + " [" + h["source"] + "]" for h in hits
                            )
                            if models and len(hits) > 1:
                                answer = await asyncio.to_thread(constrained, q, answer)
                            meter.stage("output_check")
                            result = dict(
                                evaluation=verify_quotes(answer, hits, documents)
                                if hits
                                else {"verdict": "abstain"},
                                question=q,
                                answer=answer
                                or "No matching passages. Try a term from your file.",
                                source="Private library",
                                status="excerpts" if hits else "no match",
                                events=[],
                                plan=[],
                                rounds=[],
                            )
                        else:
                            opts = (
                                {}
                                if models
                                else dict(
                                    route=lambda _: "both",
                                    select=lambda *_: 0,
                                    generator=Extract(),
                                )
                            )
                            async with connect() as session:
                                result = await investigate(
                                    session,
                                    q,
                                    memory,
                                    tid,
                                    emit=emit,
                                    policy=policy,
                                    **opts,
                                )
                        meter.check()
                        if result["status"] == "blocked":
                            raise controls.Stop(
                                result.get("reason", "validation_failed")
                            )
                        if (
                            result["status"] in ("verified", "excerpts")
                            and result.get("evaluation", {}).get("verdict") != "pass"
                        ):
                            raise controls.Stop("evidence_mismatch")
                        result["memory"] = memory.state
                        result.setdefault("evaluation", {"verdict": "abstain"})
                        report = trace(
                            "passed"
                            if result["evaluation"]["verdict"] == "pass"
                            else "abstained"
                        )
                        result["trace"] = report
                        result["ms"] = report["ms"]
                        with engine.begin() as db:
                            if owner(req, db) != user:
                                fail(403, "Session expired.")
                            record(db, user, report)
                            now = time.time_ns()
                            if not data.get("thread"):
                                query(
                                    db,
                                    "insert into threads values (:id,:u,:q,:n)",
                                    id=tid,
                                    u=user,
                                    q=q[:64],
                                    n=now,
                                )
                            else:
                                query(
                                    db,
                                    "update threads set updated=:n where id=:id and owner=:u",
                                    id=tid,
                                    u=user,
                                    n=now,
                                )
                            query(
                                db,
                                "insert into runs values (:id,:tid,:n,:p)",
                                id=uid(),
                                tid=tid,
                                n=now,
                                p=json.dumps(result),
                            )
                        completed = True
                        emit("done", dict(thread=tid, result=result))
                except (Exception, asyncio.CancelledError) as exc:
                    reason = controls.failure(exc)
                    status = (
                        "failed"
                        if reason
                        in (
                            "deadline",
                            "runtime_error",
                            "tool_timeout",
                            "unavailable",
                            "cancelled",
                            "validation_failed",
                        )
                        else "blocked"
                    )
                    report = trace(status, reason)
                    try:
                        with engine.begin() as db:
                            record(db, user, report)
                    except Exception:
                        logging.error("Trace storage unavailable for %s", meter.id)
                    if isinstance(exc, asyncio.CancelledError):
                        raise
                    emit("failure", report)
                    emit(
                        "error",
                        f"Run {status} at {report['stage']}: {reason.replace('_', ' ')}. Trace {meter.id[:10]}.",
                    )
                finally:
                    from agent.telemetry import emit as publish

                    parent = publish("investigate", started_ns, completed, meter.id)
                    if parent:
                        for name, end, ms, outcome in spans:
                            publish(
                                name,
                                max(started_ns, end - int(ms * 1e6)),
                                outcome == "ok",
                                meter.id,
                                parent,
                                end,
                            )
                    controls.current.reset(token)
                    queue.put_nowait(None)

            task = asyncio.create_task(work())
            try:
                yield (
                    json.dumps({"kind": "phase", "value": "Queued · " + meter.id[:10]})
                    + "\n"
                )
                while (message := await queue.get()) is not None:
                    yield json.dumps(message) + "\n"
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

        return StreamingResponse(
            stream(),
            media_type="application/x-ndjson",
            headers={"X-Accel-Buffering": "no"},
        )

    @app.get("/")
    def home():
        return RedirectResponse("/atlas/workspace/")

    if models:
        app.add_route("/lab", index)
    else:

        @app.get("/lab")
        async def evaluation_lab():
            if not Path("site/index.html").exists():
                return await index(None)
            content = Path("site/index.html").read_text()
            return HTMLResponse(
                content.replace('href="./workspace/"', 'href="/atlas/workspace/"')
            )

    if Path("web/out").is_dir():
        app.mount("/atlas", StaticFiles(directory="web/out", html=True))
    if models or not Path("site/index.html").exists():
        app.mount("/", lab)
    return app


if __name__ == "__main__":
    import uvicorn

    if not Path("web/out/workspace/index.html").is_file():
        raise SystemExit("Build the workspace with make build before starting Atlas.")
    uvicorn.run(create(), host="127.0.0.1", port=int(os.getenv("ATLAS_PORT", "8770")))
