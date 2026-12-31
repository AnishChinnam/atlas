"""Read-only diagnostics for one operator-configured repository and container."""

import logging
import os
import re
import subprocess
import httpx

RULES = {
    "missing-module": (
        r"ModuleNotFoundError|Cannot find module",
        "A dependency was missing. Check the dependency lockfile and image build stage.",
    ),
    "port-busy": (
        r"EADDRINUSE|address already in use",
        "A port was already in use. Check port bindings and duplicate processes.",
    ),
    "connection-refused": (
        r"ECONNREFUSED|connection refused",
        "A connection was refused. Check the service address and readiness probe.",
    ),
    "memory-limit": (
        r"out of memory|OOMKilled",
        "A memory limit was reached. Check memory usage and container limits.",
    ),
    "tests-failed": (
        r"AssertionError|[1-9][0-9]* failed,|FAILURES =+",
        "A test failed. Inspect the first failing assertion.",
    ),
    "timeout": (
        r"timed out|TimeoutError|deadline exceeded",
        "An operation timed out. Inspect dependencies and timeout settings.",
    ),
    "disk-full": (
        r"no space left on device",
        "Storage was exhausted. Check available disk space.",
    ),
}


def signals(text):
    text = re.sub(r"\x1b\[[0-9;]*[mK]", "", text)
    return [k for k, (pattern, _) in RULES.items() if re.search(pattern, text, re.I)]


def enabled():
    return bool(os.getenv("ATLAS_ACTIONS_REPO") or os.getenv("ATLAS_DOCKER_CONTAINER"))


def github(path, log=False):
    repo = os.environ["ATLAS_ACTIONS_REPO"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_][A-Za-z0-9_.-]*", repo):
        raise ValueError("Invalid repository")
    if log and os.getenv("ATLAS_USE_GH_CLI") == "1":
        if not re.fullmatch(r"actions/jobs/[0-9]+/logs", path):
            raise ValueError()
        try:
            proc = subprocess.run(
                [
                    "gh",
                    "api",
                    # Capture colored build logs in a pipe only. Never print their contents.
                    "--allow-escape-sequences",
                    "--hostname",
                    "github.com",
                    "--method",
                    "GET",
                    f"repos/{repo}/{path}",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=10,
            )
            return signals(proc.stdout[-2097152:].decode(errors="replace"))
        except (OSError, subprocess.SubprocessError):
            raise ValueError("Job log unavailable") from None
    headers = {"Accept": "application/vnd.github+json"}
    if token := os.getenv("ATLAS_ACTIONS_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    url = "https://api.github.com/repos/" + repo + "/" + path
    # The isolated MCP process must never log a signed Actions download URL.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    with httpx.Client(timeout=6, trust_env=False) as client:
        if not log:
            res = client.get(url, headers=headers)
            res.raise_for_status()
            return res.json()
        # GitHub signs a short-lived redirect. Never forward the bearer header.
        res = client.get(url, headers=headers)
        if res.status_code != 302:
            raise ValueError("Log redirect unavailable")
        dest = httpx.URL(res.headers["location"])
        if dest.scheme != "https" or not dest.host.endswith(
            (
                ".blob.core.windows.net",
                ".githubusercontent.com",
                ".actions.githubusercontent.com",
            )
        ):
            raise ValueError("Unexpected log host")
        with client.stream("GET", dest) as data:
            data.raise_for_status()
            buf = bytearray()
            for chunk in data.iter_bytes(32768):
                buf.extend(chunk)
                if len(buf) >= 2_097_152:
                    break
            return signals(buf.decode(errors="replace"))


def workflow_failure() -> dict:
    """Inspect the newest completed failed Actions run and up to three failed jobs."""
    if not enabled():
        return dict(
            state="sample",
            run=1842,
            sha="da13c84f" * 5,
            jobs=[{"id": 27, "step": 4, "signals": ["missing-module"]}],
        )
    if not os.getenv("ATLAS_ACTIONS_REPO"):
        return {"state": "disabled"}
    try:
        runs = github("actions/runs?status=failure&per_page=1")["workflow_runs"]
        if not runs:
            return {"state": "none"}
        run = runs[0]
        rid = int(run["id"])
        sha = run["head_sha"]
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError()
        jobs = []
        for job in github(f"actions/runs/{rid}/jobs?per_page=100")["jobs"]:
            if job["conclusion"] != "failure":
                continue
            jid = int(job["id"])
            step = next(
                (
                    int(s["number"])
                    for s in job.get("steps", [])
                    if s.get("conclusion") == "failure"
                ),
                None,
            )
            try:
                tags = github(f"actions/jobs/{jid}/logs", log=True)
            except (httpx.HTTPError, KeyError, ValueError):
                tags = None
            jobs.append(dict(id=jid, step=step, signals=tags))
            if len(jobs) == 3:
                break
        return dict(state="ok", run=rid, sha=sha, jobs=jobs)
    except (httpx.HTTPError, LookupError, ValueError, TypeError):
        return {"state": "unavailable"}


def related_changes(sha: str) -> dict:
    """Trace the run commit to associated PRs and count changed files by area."""
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Expected commit SHA")
    if not enabled():
        return {
            "state": "sample",
            "prs": [42],
            "areas": {"dependencies": 1, "source": 2},
        }
    if not os.getenv("ATLAS_ACTIONS_REPO"):
        return {"state": "disabled"}
    try:
        prs = github(f"commits/{sha}/pulls?per_page=5")
        commit = github(f"commits/{sha}")
        areas = {}
        for f in commit.get("files", []):
            path = f["filename"]
            kind = (
                "workflow"
                if path.startswith(".github/workflows/")
                else "container"
                if "Dockerfile" in path or "compose." in path
                else "dependencies"
                if re.search(
                    r"requirements|package(-lock)?\.json|pyproject|\.lock$", path
                )
                else "source"
            )
            areas[kind] = areas.get(kind, 0) + 1
        return dict(state="ok", prs=[int(p["number"]) for p in prs], areas=areas)
    except (httpx.HTTPError, LookupError, ValueError, TypeError):
        return {"state": "unavailable"}


def container_signals() -> dict:
    """Classify recent Docker logs locally without exposing the log text."""
    if not enabled():
        return {"state": "sample", "signals": ["missing-module"]}
    name = os.getenv("ATLAS_DOCKER_CONTAINER")
    if not name:
        return {"state": "disabled"}
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", name):
        return {"state": "unavailable"}
    try:
        proc = subprocess.run(
            ["docker", "logs", "--since", "30m", "--tail", "200", name],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=5,
            check=True,
        )
        return dict(
            state="ok", signals=signals(proc.stdout[-262144:].decode(errors="replace"))
        )
    except (OSError, subprocess.SubprocessError):
        return {"state": "unavailable"}
