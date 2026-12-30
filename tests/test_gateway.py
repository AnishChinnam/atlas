import unittest, httpx, asyncio
from agent.gateway import Gateway
from agent.engine import reflect


class TestGateway(unittest.TestCase):
    def test_retry(self):
        providers = [
            dict(url="https://example.org", key_env="PATH", model=m, max_microusd=1)
            for m in ["a", "b"]
        ]

        def post(url, **kw):
            if kw["json"]["model"] == "a":
                raise httpx.ReadTimeout("timeout")
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={"choices": [{"message": {"content": '["first"]'}}]},
            )

        g = Gateway(providers, 3, post)
        answer, rounds = asyncio.run(reflect("q", {"first": "one", "second": "two"}, g))
        self.assertEqual((answer, len(rounds), g.spent), ("one\ntwo", 2, 3))
        self.assertEqual(
            [e["status"] for e in g.trace], ["failed", "failed", "ok", "fallback"]
        )


class HostTest(unittest.TestCase):
    def test_https(self):
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from workspace import create
        import os, tempfile

        with (
            tempfile.TemporaryDirectory() as d,
            patch.dict(os.environ, ATLAS_PUBLIC_HOST="atlas.example.org", REDIS_URL=""),
        ):
            with TestClient(create("sqlite:///" + d + "/db", use_models=False)) as c:
                self.assertEqual(c.get("http://atlas.example.org/").status_code, 403)
                self.assertNotEqual(
                    c.get("https://atlas.example.org/").status_code, 403
                )


class RenderDemo(unittest.TestCase):
    def test_origin_and_cookie(self):
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from workspace import create
        import os, tempfile

        host = "atlas-demo.onrender.com"
        with (
            tempfile.TemporaryDirectory() as d,
            patch.dict(
                os.environ,
                ATLAS_RENDER_DEMO="1",
                RENDER_EXTERNAL_HOSTNAME=host,
                REDIS_URL="",
            ),
        ):
            with TestClient(
                create("sqlite:///" + d + "/db", use_models=False),
                base_url="http://" + host,
            ) as c:
                self.assertEqual(c.get("/healthz").status_code, 200)
                self.assertEqual(c.get("/api/state").status_code, 403)
                headers = {
                    "Origin": "https://" + host,
                    "X-Atlas": "1",
                    "X-Forwarded-Proto": "https",
                }
                r = c.post(
                    "/api/auth/register",
                    headers=headers,
                    json={"name": "temporary", "password": "fake-test-only"},
                )
                self.assertEqual(r.status_code, 200)
                self.assertIn("Secure", r.headers["set-cookie"])
                headers["Origin"] = "https://wrong.example"
                self.assertEqual(
                    c.post("/api/auth/logout", headers=headers, json={}).status_code,
                    403,
                )
