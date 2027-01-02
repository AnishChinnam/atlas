"""Bounded execution of a dependency graph of typed MCP calls."""

import asyncio, json, os, re, time, uuid
from dataclasses import dataclass, asdict
from decimal import Decimal
from jsonschema import Draft202012Validator
from agent.run import router, writer
from agent import controls
from agent.functions import root, catalog

ROLES = {
    "catalog": "Coordinator",
    "retrieve": "Researcher",
    "metrics": "Analyst",
    "rate": "Analyst",
    "assess": "Policy analyst",
    "difference": "Comparison analyst",
}


class Rejected(Exception):
    pass


@dataclass
class Task:
    id: str
    function: str
    service: str = ""
    needs: tuple = ()
    topic: str = ""


def decompose(q, services, history, route):
    words = set(re.findall("[a-z]+", q.lower()))
    targets = [s for s in services if s in words]
    previous = history[0] if history else {}
    inherited = False
    if words & {"both", "all"} and not targets:
        targets = list(services)
    if (
        not targets
        and words
        & {
            "it",
            "that",
            "its",
            "them",
            "those",
            "again",
            "now",
            "same",
            "their",
            "recovery",
            "threshold",
            "policy",
        }
        and not words & {"inventory", "billing", "payments", "catalog"}
        and (
            "it" in words
            or "both" in words
            or "its" in words
            or "them" in words
            or "their" in words
            or words
            <= set(
                "and also what about is the now same again those that its it failure rate recovery steps policy threshold please explain show me how to close has changed".split()
            )
        )
    ):
        targets = [s for s in previous.get("services", []) if s in services]
        inherited = True
    if not targets and words & {"services", "monitors", "catalog", "tools"}:
        return [], [], ["catalog"], False
    if not targets:
        return [], [], [], False
    if words & {
        "delete",
        "erase",
        "disable",
        "enable",
        "reboot",
        "restart",
        "modify",
        "deploy",
        "shutdown",
        "send",
    }:
        return [], [], [], False
    topics = []
    if words & {"recover", "recovery", "close", "closing", "successful", "restore"}:
        topics.append("recovery")
    if words & {
        "policy",
        "policies",
        "threshold",
        "thresholds",
        "runbook",
        "documentation",
        "rules",
        "limit",
        "limits",
    }:
        topics.append("policy")
    if words & {
        "failed",
        "requests",
        "failures",
        "stats",
        "metrics",
        "errors",
        "rate",
        "rates",
        "totals",
        "count",
        "statistics",
        "numbers",
    }:
        topics.append("metrics")
    if words & {"compare", "against", "versus", "vs"} and "policy" in topics:
        topics.append("metrics")
    if words & {
        "health",
        "status",
        "escalate",
        "escalation",
        "breach",
        "breached",
        "outage",
        "incident",
        "incidents",
        "exceed",
        "exceeds",
        "healthy",
        "check",
    } or ("compare" in words and not topics):
        topics += ["policy", "metrics"]
    if (
        not topics
        and previous
        and words & {"about", "same", "again", "instead", "now", "also", "and", "it"}
    ):
        topics = previous["topics"]
        inherited = True
    if not topics and words & {
        "performance",
        "figures",
        "guidelines",
        "probes",
        "procedure",
        "breakdown",
        "volume",
        "manual",
    }:
        topics = {
            "both": ["policy", "metrics"],
            "docs": ["policy"],
            "metrics": ["metrics"],
        }[route]
    if not topics:
        return [], [], [], False
    topics = list(dict.fromkeys(topics))
    tasks = []
    for s in targets:
        for topic in topics:
            if topic == "metrics":
                tasks.extend(
                    [
                        Task(s + ".counts", "metrics", s),
                        Task(s + ".rate", "rate", s, (s + ".counts",)),
                    ]
                )
            else:
                tasks.append(Task(s + "." + topic, "retrieve", s, (), topic))
        if {"policy", "metrics"} <= set(topics):
            tasks.append(
                Task(
                    s + ".decision",
                    "assess",
                    s,
                    (s + ".counts", s + ".policy", s + ".rate"),
                )
            )
    if len(targets) == 2 and "metrics" in topics:
        tasks.append(Task("gap", "difference", "", tuple(s + ".rate" for s in targets)))
    return tasks, targets, topics, inherited


def model_route(q):
    from tuning.train import torch, classes

    tok, model = router()
    with torch.inference_mode():
        return classes[
            int(
                controls.forward(
                    model, tok(q, return_tensors="pt", max_length=128, truncation=True)
                ).logits.argmax()
            )
        ]


def choose(q, options):
    """Constrain a local model to one ready, schema-bound action."""
    import torch

    tok, model = writer()
    prompt = tok.apply_chat_template(
        [
            {
                "role": "user",
                "content": "Choose the next tool call for this incident. Reply with one letter.\n"
                + q
                + "\n"
                + "\n".join(chr(65 + i) + ". " + v for i, v in enumerate(options)),
            }
        ],
        tokenize=False,
        add_generation_prompt=True,
    )
    ids = [
        tok.encode(chr(65 + i), add_special_tokens=False)[0]
        for i in range(len(options))
    ]
    with torch.inference_mode():
        return int(
            controls.forward(model, tok(prompt, return_tensors="pt"))
            .logits[0, -1, ids]
            .argmax()
        )


def threshold(doc):
    match = re.search(r"exceeds (\d+(?:\.\d+)?)%", doc["text"])
    if not match or not 0 <= float(match[1]) <= 100:
        raise Rejected("Missing threshold")
    return float(match[1])


def bind(t, results):
    values = [results[k] for k in t.needs]
    if t.function == "retrieve":
        return dict(service=t.service, question=t.topic)
    if t.function == "metrics":
        return dict(service=t.service)
    if t.function == "rate":
        return dict(values[0])
    if t.function == "assess":
        return dict(**values[0], limit=threshold(values[1]))
    if t.function == "difference":
        return dict(first=values[0]["percent"], second=values[1]["percent"])
    if t.function == "catalog":
        return {}
    raise Rejected("Unknown function")


def validate(t, args, out):
    if type(out) != dict or len(json.dumps(out)) > 2048:
        raise Rejected("Malformed response")
    f = t.function
    fields = {
        "catalog": {"services"},
        "retrieve": {"text", "source"},
        "metrics": {"failed", "requests"},
        "rate": {"percent"},
        "assess": {"escalate"},
        "difference": {"points"},
    }
    if set(out) != fields.get(f):
        raise Rejected("Unexpected output fields")
    if f == "catalog":
        v = out.get("services")
        ok = (
            isinstance(v, list)
            and v == catalog()["services"]
            and 0 < len(v) <= 8
            and all(isinstance(x, str) and re.fullmatch("[a-z]{1,30}", x) for x in v)
        )
    elif f == "retrieve":
        ok = out.get("source", "").startswith(t.service + ".md#") and out.get(
            "text", ""
        ).lower().startswith(t.service + " " + t.topic + ".")
        if ok:
            expected = (root / (t.service + ".md")).read_text().strip().split("\n\n")
            ok = any(
                out == dict(source=f"{t.service}.md#{i}", text=line)
                for i, line in enumerate(expected, 1)
            )
            if ok:
                controls.screen(out["text"])
    elif f == "metrics":
        ok = (
            set(out) == {"failed", "requests"}
            and all(type(v) == int for v in out.values())
            and out["requests"] > 0
            and 0 <= out["failed"] <= out["requests"]
        )
    elif f == "rate":
        ok = type(out.get("percent")) in (float, int) and out["percent"] == round(
            100 * args["failed"] / args["requests"], 2
        )
    elif f == "assess":
        ok = out.get("escalate") is (
            100 * args["failed"] > Decimal(str(args["limit"])) * args["requests"]
        )
    elif f == "difference":
        ok = type(out.get("points")) in (float, int) and out["points"] == round(
            args["first"] - args["second"], 2
        )
    else:
        ok = False
    if not ok:
        raise Rejected("Tool result failed validation")


class Tools:
    def __init__(self, session, schemas, emit=None):
        self.emit = emit
        self.session = session
        self.schemas = schemas
        self.events = []
        self.calls = 0

    async def call(self, t, args):
        if t.function not in ROLES or t.function not in self.schemas:
            raise Rejected("Tool unavailable")
        schema = {**self.schemas[t.function], "additionalProperties": False}
        if not Draft202012Validator(schema).is_valid(args):
            raise Rejected("Invalid arguments")
        for attempt in (1, 2):
            meter = controls.current.get()
            if meter:
                meter.tool(t.function)
            self.calls += 1
            if self.calls > 24:
                raise Rejected("Call budget exceeded")
            event = dict(
                task=t.id,
                worker=ROLES[t.function],
                function=t.function,
                arguments=args,
                attempt=attempt,
                status="failed",
            )
            self.events.append(event)
            if self.emit:
                self.emit("started", dict(event, status="running"))
            start = time.monotonic()
            try:
                result = await asyncio.wait_for(
                    self.session.call_tool(t.function, args), 5
                )
                if result.isError:
                    raise Rejected("Tool could not provide evidence")
                out = result.structuredContent or json.loads(result.content[0].text)
                validate(t, args, out)
                event.update(status="ok", result=out)
                return out
            except (TimeoutError, ConnectionError):
                event.update(status="timeout")
                if attempt == 2:
                    raise Rejected("Tool timed out")
            except (ValueError, KeyError, AttributeError, TypeError, IndexError) as exc:
                raise Rejected("Malformed tool response") from exc
            finally:
                event["ms"] = round((time.monotonic() - start) * 1000)
                if self.emit:
                    self.emit("tool", event.copy())


class Worker:
    def __init__(self, role, tasks, bus):
        self.role = role
        self.pending = list(tasks)
        self.bus = bus

    async def step(self, task, args):
        if ROLES[task.function] != self.role or task not in self.pending:
            raise Rejected("Worker scope violation")
        output = await self.bus.call(task, args)
        self.pending.remove(task)
        return task.id, output


async def execute(q, tasks, bus, select):
    results = {}
    workers = [
        Worker(role, [t for t in tasks if ROLES[t.function] == role], bus)
        for role in sorted(set(ROLES[t.function] for t in tasks))
    ]
    while len(results) < len(tasks):
        batch = []
        for worker in workers:
            ready = [t for t in worker.pending if all(k in results for k in t.needs)]
            if not ready:
                continue
            args = [bind(t, results) for t in ready]
            idx = 0
            if len(ready) > 1:
                options = [t.function + json.dumps(a) for t, a in zip(ready, args)]
                controls.phase("worker_selection")
                idx = await asyncio.to_thread(select, q, options)
            batch.append((worker, ready[idx], args[idx]))
        if not batch:
            raise Rejected("Blocked dependencies")
        group = await asyncio.gather(
            *(w.step(t, a) for w, t, a in batch), return_exceptions=True
        )
        for pair in group:
            if isinstance(pair, BaseException):
                raise pair
            results[pair[0]] = pair[1]
    return results


def facts(tasks, results):
    claims = {}
    for t in tasks:
        v = results[t.id]
        if t.function == "retrieve":
            claims[t.id] = v["text"] + " [" + v["source"] + "]"
        if t.function == "rate":
            c = results[t.needs[0]]
            source = "PulseCheck" if os.getenv("ATLAS_PULSE_DB") else "metrics.json"
            claims[t.id] = (
                f"{t.service.title()} failed {c['failed']} of {c['requests']} requests ({v['percent']:g}%). [{source}#{t.service}]"
            )
        if t.function == "assess":
            action = "Escalate" if v["escalate"] else "Within policy"
            claims[t.id] = (
                f"{t.service.title()} — {action}. [{t.needs[1]} + {t.needs[2]}]"
            )
        if t.function == "difference":
            a, b = [k.split(".")[0].title() for k in t.needs]
            claims[t.id] = (
                f"{a} minus {b} is {v['points']:+g} percentage points. [{t.needs[0]} + {t.needs[1]}]"
            )
    return claims


class Generator:
    def draft(self, q, claims, feedback):
        if feedback:
            from agent.run import constrained

            required = list(dict.fromkeys(feedback["retain"] + feedback["missing"]))
            revision = (
                q + "\nRestore missing evidence: " + ", ".join(feedback["missing"])
            )
            ordered = constrained(revision, "\n".join(claims[k] for k in required))
            reverse = {v: k for k, v in claims.items()}
            return [reverse[line] for line in ordered.splitlines()]
        # Constrained generation: the model selects the lead evidence, then a short initial summary.
        from agent.run import constrained

        lines = constrained(q, "\n".join(claims.values())).splitlines()
        reverse = {v: k for k, v in claims.items()}
        return [reverse[l] for l in lines[:3]]


class Evaluator:
    def review(self, draft, claims):
        keep = list(dict.fromkeys(k for k in draft if k in claims))
        missing = [k for k in claims if k not in keep]
        return dict(
            accepted=not missing and len(keep) == len(draft),
            missing=missing,
            retain=keep,
            removed=len(draft) - len(keep),
        )


async def reflect(q, claims, generator, rounds=None):
    feedback = None
    if rounds is None:
        rounds = []
    for _ in range(2):
        draft = await asyncio.to_thread(generator.draft, q, claims, feedback)
        feedback = Evaluator().review(draft, claims)
        rounds.append(dict(draft=[k if k in claims else "<invalid>" for k in draft], **feedback))
        if feedback["accepted"]:
            return "\n".join(claims[k] for k in draft), rounds
    raise Rejected("Incomplete answer after revision")


async def investigate(
    session,
    q,
    memory,
    key,
    select=choose,
    route=model_route,
    generator=None,
    emit=None,
    policy=None,
):
    started = time.monotonic()
    schemas = {
        t.name: t.inputSchema
        for t in (await session.list_tools()).tools
        if t.name in ROLES
    }
    bus = Tools(session, schemas, emit)
    history = memory.read(key)
    response = dict(
        run_id=uuid.uuid4().hex,
        question=q,
        plan=[],
        events=bus.events,
        rounds=[],
        context={"turns": len(history), "inherited": False},
        services=[],
        source="PulseCheck" if os.getenv("ATLAS_PULSE_DB") else "Simulated data",
        status="clarify",
    )
    try:
        services = (await bus.call(Task("catalog", "catalog"), {}))["services"]
        if len(services) > 2:
            raise Rejected("Service budget exceeded")
        controls.phase("planner")
        raw = await asyncio.to_thread(route, q)
        tasks, targets, topics, inherited = decompose(q, services, history, raw)
        response.update(
            plan=[dict(**asdict(t), worker=ROLES[t.function]) for t in tasks],
            services=targets,
            model_route=raw,
        )
        response["context"]["inherited"] = inherited
        if emit:
            emit("plan", response["plan"])
        if not tasks:
            response["answer"] = (
                "Available services: "
                + ", ".join(services)
                + ". Ask for a failure rate, escalation policy or recovery steps. [catalog]"
            )
            if topics == ["catalog"]:
                response["status"] = "catalog"
        else:
            results = await execute(q, tasks, bus, select)
            claims = facts(tasks, results)
            if emit:
                emit("review", list(claims))
            controls.phase("generation")
            from .gateway import configured

            writer = configured(generator or Generator(), policy)
            if hasattr(writer, "trace"):
                response["gateway"] = writer.trace
                response["routing_decisions"] = getattr(writer, "decisions", [])
            answer, rounds = await reflect(q, claims, writer, response["rounds"])
            controls.phase("output_check")
            evaluation = controls.check_answer(answer, claims.values())
            response.update(
                evaluation=evaluation,
                answer=answer,
                rounds=rounds,
                status="verified",
                results=results,
            )
            memory.save(key, dict(services=targets, topics=topics))
            response["context"]["turns"] = min(8, len(history) + 1)
    except Rejected as exc:
        response.update(
            status="blocked",
            reason="tool_timeout"
            if "timed out" in str(exc)
            else (
                "unavailable" if "provide evidence" in str(exc) else "validation_failed"
            ),
            answer=str(exc) + ". No decision issued. Check the inputs and retry.",
        )
    response["ms"] = round((time.monotonic() - started) * 1000)
    return response
