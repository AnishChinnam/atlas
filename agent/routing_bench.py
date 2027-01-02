"""Deterministic routing fixture. No actual model, spend or measured network latency."""

import json
import httpx
from unittest.mock import patch
from .gateway import Gateway


def run():
    providers = [
        dict(
            url="https://example.org",
            key_env="ATLAS_FIXTURE",
            model=m,
            max_microusd=c,
            quality=q,
            p95_ms=t,
        )
        for m, c, q, t in [
            ("economy", 1, 0.7, 30),
            ("deep", 7, 0.98, 600),
            ("balanced", 3, 0.91, 90),
        ]
    ]

    def reply(url, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": '["a"]'}}]},
        )

    cases = []
    with patch.dict("os.environ", ATLAS_FIXTURE="demo"):
        for quality, ms, cap in [
            (0, 1000, 10),
            (0.9, 200, 10),
            (0.95, 1000, 10),
            (0.95, 200, 10),
            (0.9, 200, 2),
        ]:
            g = Gateway(
                providers, cap, reply, optimize=True, min_quality=quality, budget_ms=ms
            )
            g.draft("fixture", {"a": "record"}, None)
            cases.append(
                dict(
                    floor=quality,
                    budget_ms=ms,
                    cap=cap,
                    selected=g.trace[-1]["model"],
                    reserved_microusd=g.spent,
                    skips=g.decisions,
                )
            )
    return cases


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
