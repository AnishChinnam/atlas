import os, unittest, uuid, concurrent.futures
from unittest.mock import patch
import httpx, redis
from agent.gateway import Gateway
from agent.policy import Policy


@unittest.skipUnless(os.getenv("ATLAS_TEST_REDIS"), "Requires isolated test Redis")
class Admission(unittest.TestCase):
    def setUp(self):
        self.db = redis.Redis.from_url(os.environ["ATLAS_TEST_REDIS"])
        self.name = uuid.uuid4().hex
        self.policy = Policy(self.db, self.name)

    @patch.dict(
        os.environ,
        ATLAS_BURST="20",
        ATLAS_DAILY_RUNS="20",
        ATLAS_RPS="0",
        ATLAS_DAILY_MICROUSD="8",
    )
    def test_concurrent(self):
        replicas = [Policy(self.db, self.name) for _ in range(4)]
        with concurrent.futures.ThreadPoolExecutor(16) as pool:
            self.assertEqual(
                sum(pool.map(lambda i: replicas[i % 4].admit(), range(1000))), 20
            )
            self.assertEqual(
                sum(pool.map(lambda _: self.policy.reserve(2), range(100))), 4
            )
        self.assertTrue(Policy(self.db, self.name + "2").admit())

    @patch.dict(os.environ, ATLAS_DAILY_MICROUSD="20", TEST_KEY="fake")
    def test_fallback(self):
        providers = [
            dict(
                url="https://example.org",
                model=self.name + n,
                key_env="TEST_KEY",
                max_microusd=1,
            )
            for n in ("a", "b")
        ]
        calls = []

        def send(url, **kw):
            calls.append(kw["json"]["model"][-1])
            if calls[-1] == "a":
                raise httpx.ReadTimeout("offline")
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={"choices": [{"message": {"content": '["x"]'}}]},
            )

        g = Gateway(providers, 20, send, self.policy)
        for i in range(3):
            self.assertEqual(g.draft("checkout failures", {"x": str(i)}, None), ["x"])
        self.assertEqual(calls, list("aababb"))
        g.draft("checkout errors", {"x": "2"}, None)
        self.assertEqual(g.trace[-1]["status"], "hit")
        other = Gateway(providers, 20, send, Policy(self.db, self.name + "2"))
        other.draft("checkout errors", {"x": "2"}, None)
        self.assertEqual(other.trace[-1]["status"], "ok")
