"""Fixed read-only plan. Log content never supplies arguments or instructions."""

import re, time, asyncio, os, json
from . import controls
from .deployments import RULES, enabled


def requested(q):
    return bool(
        re.search(
            r"\b(deployments?|docker|containers?|github actions|failed workflow|broken pr|pull request|failed build|build failure|ci failure)\b",
            q,
            re.I,
        )
    )


def allowed(user):
    return not enabled() or bool(
        user and user in os.getenv("ATLAS_OPERATORS", "").split(",")
    )


async def diagnose(session, q, emit):
    start = time.monotonic()
    events = []
    lines = []
    plan = []

    async def call(name, **args):
        meter = controls.current.get()
        if meter:
            meter.tool(name)
        plan.append(
            dict(
                id=name,
                worker="Deployment diagnostics",
                needs=["workflow_failure"] if args else [],
            )
        )
        emit("plan", list(plan))
        emit(
            "started",
            dict(
                task=name,
                function=name,
                arguments=args,
                worker="Deployment diagnostics",
                attempt=1,
                status="running",
            ),
        )
        t = time.monotonic()
        try:
            reply = await asyncio.wait_for(session.call_tool(name, args), 30)
            value = (
                (reply.structuredContent or json.loads(reply.content[0].text))
                if not reply.isError
                else None
            )
        except (TimeoutError, ValueError, IndexError):
            value = None
        value = value or {"state": "unavailable"}
        event = dict(
            task=name,
            function=name,
            arguments=args,
            result=value,
            worker="Deployment diagnostics",
            attempt=1,
            status="failed" if value["state"] == "unavailable" else "ok",
            ms=round(1000 * (time.monotonic() - t)),
        )
        events.append(event)
        emit("tool", event)
        return value

    run, docker = await asyncio.gather(
        call("workflow_failure"), call("container_signals")
    )
    sample = not enabled()
    label = "Sample" if sample else os.getenv("ATLAS_ACTIONS_REPO", "Actions")
    if "run" in run:
        sha = run["sha"]
        ref = f"{label} run {run['run']}"
        lines.append(f"Latest failed workflow ran on {sha[:10]}. [{ref}]")
        for job in run["jobs"]:
            desc = f"Step {job['step']} failed." if job["step"] else "Job failed."
            if job["signals"] is None:
                desc += " Logs unavailable."
            for tag in job["signals"] or []:
                desc += " " + RULES[tag][1]
            lines.append(f"{desc} [{ref} / job {job['id']}]")
        change = await call("related_changes", sha=sha)
        if "prs" in change:
            pr = ", ".join("#" + str(n) for n in change["prs"]) or "none found"
            areas = (
                ", ".join(f"{n} {k}" for k, n in change["areas"].items())
                or "unavailable"
            )
            lines.append(
                f"Associated PRs: {pr}. Changed files by category: {areas}. Association alone does not establish cause. [{label} commit {sha[:10]}]"
            )
        else:
            lines.append(f"Change history unavailable. [related_changes {sha[:10]}]")
    elif run["state"] == "none":
        lines.append("No failed workflow found. [GitHub Actions]")
    elif run["state"] != "disabled":
        lines.append("Workflow evidence unavailable. [workflow_failure]")
    if "signals" in docker:
        summary = (
            " ".join(RULES[k][1] for k in docker["signals"])
            or "No recognized failure signature in recent logs."
        )
        lines.append(
            f"{summary} [{'Sample Docker' if sample else 'Docker'} logs / last 30 min]"
        )
    elif docker["state"] != "disabled":
        lines.append("Container logs unavailable. [container_signals]")
    answer = "\n".join(lines)
    verified = any(
        "run" in item or "signals" in item or item["state"] == "none"
        for item in (run, docker)
    )
    return dict(
        question=q,
        answer=answer,
        plan=plan,
        events=events,
        rounds=[],
        ms=round((time.monotonic() - start) * 1000),
        source="Simulated deployment" if sample else "Deployment diagnostics",
        status="verified" if verified else "no evidence",
        evaluation=controls.check_answer(answer, lines)
        if verified
        else {"verdict": "abstain"},
    )
