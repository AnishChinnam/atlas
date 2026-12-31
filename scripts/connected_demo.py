"""Start an isolated, free loopback lab from three existing checkouts."""

import os
import secrets
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

atlas = Path(__file__).resolve().parents[1]
row = Path(os.getenv("ROWFORGE_DIR", str(atlas.parent / "rowforge"))).resolve()
pulse = Path(os.getenv("PULSECHECK_DIR", str(atlas.parent / "pulsecheck"))).resolve()


def main():
    children = []
    redis = os.getenv("REDIS_SERVER") or shutil.which("redis-server")
    if not redis:
        raise SystemExit("Install redis-server or set REDIS_SERVER.")
    for repo in (atlas, row, pulse):
        if not (repo / ".venv/bin/python").exists():
            raise SystemExit(f"Missing environment for {repo}")
    if not (atlas / "web/out/workspace/index.html").exists():
        raise SystemExit("Build the Atlas UI first.")
    for port in [16389, 18770, 18081, 18082]:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", port))
    with tempfile.TemporaryDirectory(prefix="connected-lab-") as temp:
        base = Path(temp)

        def launch(repo, *args, **settings):
            env = {
                k: os.environ[k]
                for k in ("PATH", "HOME", "LANG", "TMPDIR")
                if k in os.environ
            }
            children.append(subprocess.Popen(args, cwd=repo, env={**env, **settings}))

        def ready(url):
            for _ in range(90):
                if any(p.poll() is not None for p in children):
                    raise RuntimeError("Service stopped")
                try:
                    with urllib.request.urlopen(url, timeout=1) as response:
                        if response.status == 200:
                            return
                except OSError:
                    time.sleep(0.25)
            raise RuntimeError("Startup timeout " + url)

        try:
            secret = secrets.token_hex(24)
            conf = base / "redis.conf"
            conf.write_text(
                f'bind 127.0.0.1\nport 16389\nsave ""\nrequirepass {secret}\n'
            )
            launch(base, redis, str(conf))
            read = secrets.token_hex(18)
            data = dict(PULSE_INGEST_KEY=secrets.token_hex(24))
            launch(
                pulse,
                ".venv/bin/python",
                "-m",
                "uvicorn",
                "pulsecheck.api:create_app",
                "--factory",
                "--port",
                "18081",
                **data,
                PULSECHECK_DB=str(base / "pulse.db"),
                PULSE_READ_KEY=read,
            )
            ready("http://127.0.0.1:18081/health")
            data.update(
                PULSE_TRACES_URL="http://127.0.0.1:18081/v1/traces",
                REDIS_URL=f"redis://:{secret}@127.0.0.1:16389/0",
            )
            dense = all(
                (atlas / "models" / model / "model.safetensors").exists()
                for model in ("sentence-transformers", "cross-encoder")
            )
            launch(
                atlas,
                ".venv/bin/python",
                "-m",
                "uvicorn",
                "workspace:create",
                "--factory",
                "--port",
                "18770",
                **data,
                ATLAS_DENSE="1" if dense else "0",
                DATABASE_URL="sqlite:///" + str(base / "atlas.db"),
            )
            settings = dict(
                **data,
                DATA_DIR=str(base / "files"),
                DATABASE_URL="sqlite:///" + str(base / "rows.db"),
            )
            launch(
                row,
                ".venv/bin/python",
                "-m",
                "rowforge",
                "serve",
                "--port",
                "18082",
                **settings,
            )
            ready("http://127.0.0.1:18082/")
            for _ in range(2):
                launch(row, ".venv/bin/python", "-m", "rowforge", "worker", **settings)
            ready("http://127.0.0.1:18770/healthz")
            print(
                "Atlas http://127.0.0.1:18770/atlas/workspace/\nRowForge http://127.0.0.1:18082/\nPulseCheck http://127.0.0.1:18081/static/activity.html"
            )
            print("Temporary read key", read, flush=True)
            print(
                "Use test data only. Ctrl+C stops all services and clears the temporary databases.",
                flush=True,
            )
            while all(p.poll() is None for p in children):
                time.sleep(1)
            raise RuntimeError("A service stopped.")
        finally:
            for child in reversed(children):
                if child.poll() is None:
                    child.terminate()
            for child in children:
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except KeyboardInterrupt:
        pass
