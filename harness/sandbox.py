"""Workspace-confined file and command tools for the coding agent.

Isolation here is process-level: paths are confined to one directory, commands
are allowlisted, and each command gets a wall-clock timeout plus CPU, memory and
file-size limits. It is not a container or VM. A process that escapes the
timeout (for example, a forked grandchild) is not killed by this layer.
"""

import os, resource, subprocess, sys
from pathlib import Path

OUTPUT_LIMIT = 2000
FILE_LIMIT = 20000
# shortcut: allowlist is exact argv prefixes, no shell, no network; upgrade to container isolation before running untrusted code.
ALLOWED = [("python", "-m", "unittest")]


class ToolError(Exception):
    """A tool call the sandbox refused or could not complete."""


def _limits():
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    try:
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    except ValueError:
        pass  # macOS does not enforce RLIMIT_AS; memory is then unbounded here.


class Workspace:
    def __init__(self, root):
        self.root = Path(root).resolve()

    def _path(self, rel):
        target = (self.root / rel).resolve()
        if target != self.root and self.root not in target.parents:
            raise ToolError("Path escapes workspace")
        return target

    def read_file(self, path):
        target = self._path(path)
        if not target.is_file():
            raise ToolError("No such file")
        return target.read_text()[:FILE_LIMIT]

    def write_file(self, path, content):
        if len(content) > FILE_LIMIT:
            raise ToolError("File too large")
        target = self._path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        return {"bytes": len(content.encode())}

    def list_files(self):
        return sorted(
            str(p.relative_to(self.root))
            for p in self.root.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        )

    def run(self, argv, timeout=10):
        """Run an allowlisted command inside the workspace and return its output."""
        if not any(tuple(argv[: len(p)]) == p for p in ALLOWED):
            raise ToolError("Command not allowlisted")
        argv = [sys.executable, *argv[1:]]
        for arg in argv[3:]:
            if arg.startswith("-") or Path(arg).is_absolute():
                raise ToolError("Argument not allowed")
            self._path(arg)  # argument must name a path inside the workspace
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            done = subprocess.run(
                argv,
                cwd=self.root,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                preexec_fn=_limits,
            )
        except subprocess.TimeoutExpired:
            raise ToolError("Command timed out")
        output = (done.stdout + done.stderr)[-OUTPUT_LIMIT:]
        return {"exit_code": done.returncode, "output": output}
