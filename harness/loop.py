"""Coding-agent loop: validated tool calls, a step budget, traces and failure labels."""

import json, shutil, tempfile, time, uuid
from pathlib import Path
from jsonschema import Draft202012Validator
from harness.sandbox import ToolError, Workspace

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TRACES = Path(__file__).resolve().parents[1] / "results" / "harness"

TOOLS = {
    "read_file": (
        "Read a file in the workspace.",
        {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    ),
    "write_file": (
        "Overwrite a file in the workspace.",
        {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
        },
    ),
    "list_files": ("List files in the workspace.", {"type": "object", "properties": {}}),
    "run_tests": ("Run the unit tests and return their output.", {"type": "object", "properties": {}}),
    "finish": (
        "Declare the task done. Tests are re-run before the result counts.",
        {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]},
    ),
}

# Strategies are the ablation knobs: which tools exist and how many steps the agent gets.
STRATEGIES = {
    "full": dict(tools=["read_file", "write_file", "list_files", "run_tests"], max_steps=12),
    "no_list": dict(tools=["read_file", "write_file", "run_tests"], max_steps=12),
    "no_run_tests": dict(tools=["read_file", "write_file", "list_files"], max_steps=12),
    "budget_4": dict(tools=["read_file", "write_file", "list_files", "run_tests"], max_steps=4),
}


class PolicyError(Exception):
    """The model call itself failed (network, API error, no tool call)."""


class Task:
    def __init__(self, name):
        self.name = name
        self.dir = FIXTURES / name
        self.prompt = (self.dir / "task.txt").read_text().strip()


def tool_specs(names):
    return [{"name": n, "description": TOOLS[n][0], "input_schema": TOOLS[n][1]} for n in names]


def grade(ws, task):
    """Restore the locked tests, then run them. The model cannot change what counts."""
    shutil.copy(task.dir / "test_code.py", ws.root / "test_code.py")
    return ws.run(["python", "-m", "unittest", "test_code"], timeout=10)["exit_code"] == 0


def dispatch(ws, tool, args):
    if tool == "read_file":
        return {"content": ws.read_file(args["path"])}
    if tool == "write_file":
        return ws.write_file(args["path"], args["content"])
    if tool == "list_files":
        return {"files": ws.list_files()}
    if tool == "run_tests":
        return ws.run(["python", "-m", "unittest", "test_code"], timeout=10)
    raise AssertionError("unreachable: validated before dispatch")


def run_task(task, policy, strategy, record=True):
    """Run one attempt. Returns a dict with outcome, label, steps and tokens."""
    run_id = uuid.uuid4().hex
    started = time.monotonic()
    cfg = STRATEGIES[strategy]
    allowed = set(cfg["tools"]) | {"finish"}
    work = Path(tempfile.mkdtemp(prefix="atlas-"))
    try:
        shutil.copy(task.dir / "target.py", work / "target.py")
        shutil.copy(task.dir / "test_code.py", work / "test_code.py")
        ws = Workspace(work)
        steps, tokens = [], {"input_tokens": 0, "output_tokens": 0}
        outcome, label, reason, solved = None, None, "", False
        product_hits = 0
        for index in range(cfg["max_steps"]):
            try:
                action, usage = policy.next(task.prompt, tool_specs(sorted(allowed)), steps)
            except PolicyError as exc:
                outcome, label, reason = "failed", "runtime", str(exc)
                break
            for k in tokens:
                tokens[k] += usage.get(k, 0)
            tool, args = action.get("tool"), action.get("args", {})
            step = dict(index=index, tool=tool, args=args)
            if tool not in allowed:
                outcome, label, reason = "failed", "model", f"invalid_action: unavailable tool {tool!r}"
                steps.append(step)
                break
            schema = TOOLS[tool][1]
            if not Draft202012Validator(schema).is_valid(args):
                outcome, label, reason = "failed", "model", f"invalid_action: bad arguments for {tool}"
                steps.append(step)
                break
            if tool == "finish":
                solved = grade(ws, task)
                outcome = "solved" if solved else "failed"
                label = None if solved else "model"
                reason = "" if solved else "premature_finish: tests fail after finish"
                steps.append(dict(step, observation={"tests_pass": solved}))
                break
            try:
                observation = dispatch(ws, tool, args)
            except ToolError as exc:
                observation = {"error": str(exc)}
                if "timed out" in str(exc) or "not allowlisted" in str(exc):
                    product_hits += 1
            except Exception as exc:  # harness bug, not model behavior
                outcome, label, reason = "failed", "harness", f"{type(exc).__name__}: {exc}"
                steps.append(step)
                break
            steps.append(dict(step, observation=observation))
        else:
            outcome, label = "failed", "runtime"
            reason = "step budget exhausted without finish"
            if product_hits:
                label, reason = "product", "sandbox limits hit: " + reason
        result = dict(
            run_id=run_id,
            task=task.name,
            strategy=strategy,
            outcome=outcome or "failed",
            label=label,
            reason=reason,
            solved=solved,
            steps=len(steps),
            ms=round((time.monotonic() - started) * 1000),
            tokens=tokens,
            trace=steps,
        )
        if record:
            TRACES.mkdir(parents=True, exist_ok=True)
            with open(TRACES / f"{run_id}.jsonl", "w") as f:
                for s in steps:
                    f.write(json.dumps(s, default=str) + "\n")
        return result
    finally:
        shutil.rmtree(work, ignore_errors=True)
