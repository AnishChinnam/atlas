"""Capture only synthetic runs in an isolated account for the static demonstration."""

import json
import os
import secrets
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from workspace import create


def main():
    if os.getenv("ATLAS_PULSE_DB") or os.getenv("REDIS_URL"):
        raise SystemExit("Run without external data or cache configuration.")
    with tempfile.TemporaryDirectory() as temp:
        app = create("sqlite:///" + temp + "/sample.db")
        with TestClient(app, headers={"X-Atlas": "1"}) as c:
            c.post(
                "/api/auth/register",
                json=dict(name="example", password=secrets.token_hex()),
            ).raise_for_status()
            for payload in [
                dict(q="What is the checkout failure rate?"),
                dict(q="Compare checkout and search health"),
                dict(q="Restart checkout"),
                dict(q="What is the search failure rate?", limits=dict(calls=1)),
                dict(q="How do I confirm search recovery?"),
            ]:
                response = c.post("/api/run", json=payload)
                response.raise_for_status()
                print(response.text.splitlines()[-1][:120], flush=True)
            report = c.get("/api/operations").json()
            assert (
                report["summary"]["passed"] == 3 and report["summary"]["blocked"] == 2
            ), report["summary"]
            Path("web/app/workspace/sample-ops.json").write_text(
                json.dumps(report, indent=2) + "\n"
            )


if __name__ == "__main__":
    main()
