"""Read-only support triage for missing direct imports with an existing lock pin."""

import argparse, ast, difflib, json, re, subprocess, sys
from pathlib import Path
from .deployments import github, signals


def investigate_issue(issue, source, lock, requirements, logs=""):
    evidence = {"issue": signals(issue), "telemetry": signals(logs)}
    report = dict(evidence=evidence, proposal=None, status="needs_review")
    mods = set(
        re.findall(
            r"ModuleNotFoundError: No module named ['\"]([a-zA-Z_]\w*)['\"]",
            issue + "\n" + logs,
        )
    )
    if len(mods) != 1:
        return report
    name = mods.pop()
    if name in sys.stdlib_module_names or not name.isascii():
        return report
    imports = []
    for node in ast.parse(source).body:
        if isinstance(node, ast.Import):
            imports.extend((a.name, node.lineno) for a in node.names)
        if isinstance(node, ast.ImportFrom) and not node.level:
            imports.append((node.module, node.lineno))
    lines = [i for m, i in imports if m == name]
    pins = [
        (i, line)
        for i, line in enumerate(lock.splitlines(), 1)
        if re.fullmatch(re.escape(name) + r"==[0-9]+(?:\.[0-9]+){1,3}", line)
    ]
    if (
        not lines
        or len(pins) != 1
        or (requirements and not requirements.endswith("\n"))
        or re.search(r"(?im)^\s*" + re.escape(name) + r"(?=\W|$)", requirements)
    ):
        return report
    number, pin = pins[0]
    evidence.update(module=name, source_line=lines[0], lock_line=number, pin=pin)
    updated = (
        requirements
        + ("" if not requirements or requirements.endswith("\n") else "\n")
        + pin
        + "\n"
    )
    report.update(
        status="approval_required",
        proposal="".join(
            difflib.unified_diff(
                requirements.splitlines(True),
                updated.splitlines(True),
                fromfile="a/requirements.txt",
                tofile="b/requirements.txt",
            )
        ),
    )
    return report


def reproduce(module, docker=False):
    if not re.fullmatch("[A-Za-z_][A-Za-z0-9_]*", module):
        raise ValueError("Invalid module")
    # Probe only a fixed import in a clean interpreter. Never run issue text or repository code.
    args = (
        ["-I"]
        + ([] if docker else ["-S"])
        + [
            "-c",
            "import importlib.util,sys; sys.exit(42 if importlib.util.find_spec(sys.argv[1]) is None else 0)",
            module,
        ]
    )
    cmd = (
        [
            "docker",
            "run",
            "--rm",
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--pids-limit=32",
            "--memory=96m",
            "--user=65534:65534",
            "--pull=never",
            "atlas-demo",
            "python",
        ]
        if docker
        else [sys.executable]
    )
    proc = subprocess.run(cmd + args, capture_output=True, timeout=15)
    if proc.returncode not in (0, 42):
        raise RuntimeError("Probe could not run")
    return proc.returncode == 42


def main():
    p = argparse.ArgumentParser(description=__doc__)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--issue", type=Path)
    src.add_argument("--github", type=int)
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--lock", required=True, type=Path)
    p.add_argument("--logs", type=Path)
    p.add_argument("--docker", action="store_true")
    p.add_argument(
        "--approve-export",
        type=Path,
        help="Write a new patch only. Never modifies the checkout.",
    )
    a = p.parse_args()
    if a.github is not None:
        if a.github < 1:
            p.error("Expected a positive issue number")
        issue = github(f"issues/{a.github}").get("body") or ""
    else:
        issue = a.issue.read_text()
    req = Path("requirements.txt")
    if not req.is_file():
        p.error("Run from a checkout with requirements.txt")
    report = investigate_issue(
        issue,
        a.source.read_text(),
        a.lock.read_text(),
        req.read_text(),
        a.logs.read_text() if a.logs else "",
    )
    report["sources"] = dict(
        issue=str(a.issue or a.github), source=str(a.source), lock=str(a.lock)
    )
    if report["proposal"]:
        report["clean_interpreter_missing"] = reproduce(
            report["evidence"]["module"], a.docker
        )
        report["environment"] = "docker" if a.docker else "python -I -S"
        if not report["clean_interpreter_missing"]:
            report.update(status="inconclusive", proposal=None)
    if a.approve_export:
        if not report["proposal"]:
            p.error("No supported fix")
        with a.approve_export.open("x") as f:
            f.write(report["proposal"])
        report["status"] = "exported_for_review"
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
