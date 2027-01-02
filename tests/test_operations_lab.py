import unittest, httpx
import unittest.mock
from agent.gateway import Gateway
from agent.replay import replay, capture
from agent.support import investigate_issue


class Operations(unittest.TestCase):
    def test_quality(self):
        providers = [
            dict(
                model=m,
                url="https://example.org",
                key_env="PATH",
                quality=q,
                p95_ms=t,
                max_microusd=c,
            )
            for m, q, t, c in [
                ("weak", 0.5, 10, 1),
                ("slow", 0.99, 500, 2),
                ("fit", 0.9, 50, 4),
            ]
        ]

        def send(url, **kw):
            self.assertLessEqual(kw["timeout"], 0.2)
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={"choices": [{"message": {"content": '["x"]'}}]},
            )

        g = Gateway(providers, 8, send, optimize=True, min_quality=0.8, budget_ms=200)
        self.assertEqual(g.draft("q", {"x": "yes"}, None), ["x"])
        self.assertEqual(g.trace[-1]["model"], "fit")
        self.assertEqual(g.spent, 4)

    def test_support(self):
        r = investigate_issue(
            "ModuleNotFoundError: No module named 'httpx'",
            "import httpx",
            "httpx==0.28.1\n",
            "",
        )
        self.assertIn("+httpx==0.28.1", r["proposal"])
        self.assertFalse(investigate_issue("unknown", "", "", "")["proposal"])

    def test_replay(self):
        import asyncio

        with unittest.mock.patch.dict("os.environ", ATLAS_GATEWAY=""):
            record = asyncio.run(
                capture("Check checkout against policy and include recovery")
            )
            self.assertNotIn("question", record)
            self.assertEqual(replay(record)["status"], "verified")
            event = next(e for e in record["events"] if e["function"] == "rate")
            event["result"]["percent"] = -1
            self.assertEqual(replay(record)["status"], "diverged")

    def test_policies(self):
        from agent.routing_bench import run

        self.assertEqual(
            [r["selected"] for r in run()],
            ["economy", "balanced", "deep", "local evidence", "local evidence"],
        )

    def test_local_probe(self):
        from agent.support import reproduce

        self.assertTrue(reproduce("atlas_missing_fixture"))
        self.assertFalse(reproduce("json"))
        with self.assertRaises(ValueError):
            reproduce("x;bad")

    def test_replay_timeout(self):
        r = dict(
            plan=[],
            events=[
                dict(
                    task="catalog",
                    function="catalog",
                    arguments={},
                    status="timeout",
                    ms=20,
                )
            ],
            drafts=[],
            status="blocked",
            gateway=[],
        )
        self.assertEqual(replay(r)["missing"], ["catalog"])
