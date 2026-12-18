import asyncio, tempfile, unittest, sqlite3, os
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from agent.engine import Tools, Task, Rejected, reflect, investigate
from agent.functions import observations, assess
from agent.memory import Memory
from agent.run import connect


class Draft:
    def draft(self, q, claims, feedback):
        return list(claims) if feedback else ["invented"]


class Runtime(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mem = Memory(Path(self.tmp.name) / "db")

    def test_memory(self):
        for i in range(11):
            self.mem.save("one", {"n": i})
        self.assertEqual([r["n"] for r in self.mem.read("one")], list(range(10, 2, -1)))
        self.assertFalse(self.mem.read("two"))
        self.mem.clear("one")
        self.assertFalse(self.mem.read("one"))

    def test_boundary(self):
        self.assertFalse(assess(5, 100, 5)["escalate"])
        self.assertTrue(assess(5001, 100000, 5)["escalate"])

    async def test_feedback(self):
        answer, passes = await reflect("q", {"a": "verified"}, Draft())
        self.assertEqual(answer, "verified")
        self.assertEqual(passes[0]["removed"], 1)
        self.assertEqual(len(passes), 2)

    async def test_no_unsupported_answer(self):
        class Bad:
            def draft(self, *args):
                return ["fiction"]

        with self.assertRaises(Rejected):
            await reflect("q", {"a": "verified"}, Bad())

    async def test_retry_and_validation(self):
        class Stub:
            n = 0

            async def call_tool(self, name, args):
                self.n += 1
                if self.n == 1:
                    raise TimeoutError()
                return SimpleNamespace(
                    isError=False,
                    structuredContent={"percent": 8 if self.n == 2 else 7},
                )

        bus = Tools(
            Stub(),
            {"rate": {"type": "object", "properties": {"failed": {}, "requests": {}}}},
        )
        task = Task("rate", "rate")
        args = dict(failed=12, requests=150)
        self.assertEqual((await bus.call(task, args))["percent"], 8)
        self.assertEqual(len(bus.events), 2)
        with self.assertRaises(Rejected):
            await bus.call(task, args)
        with self.assertRaises(Rejected):
            await bus.call(task, dict(**args, extra=1))
        with self.assertRaises(Rejected):
            await bus.call(Task("x", "unknown"), {})

    async def test_integration(self):
        async with connect() as s:

            async def ask(q, k="a"):
                return await investigate(
                    s, q, self.mem, k, lambda q, o: 0, lambda q: "both", Draft()
                )

            r = await ask(
                "Compare checkout and search against policy and include recovery"
            )
            self.assertEqual(r["results"]["gap"]["points"], 7)
            self.assertIn("Checkout — Escalate", r["answer"])
            self.assertIn("Search — Within policy", r["answer"])
            self.assertEqual(len(r["events"]), 12)
            self.assertEqual((await ask("What about search?"))["services"], ["search"])
            self.assertIn(
                "three successful", (await ask("How does it recover?"))["answer"]
            )
            self.assertEqual(
                (await ask("How does it recover?", "b"))["status"], "clarify"
            )
            self.assertEqual((await ask("Check inventory"))["status"], "clarify")

    async def test_pulse(self):
        path = Path(self.tmp.name) / "pulse.db"
        db = sqlite3.connect(path)
        db.executescript("""CREATE TABLE monitors(id INTEGER,name TEXT);
        CREATE TABLE checks(monitor_id INTEGER,checked_at TEXT,ok INTEGER);
        INSERT INTO monitors VALUES(1,'Checkout');
        INSERT INTO checks VALUES(1,datetime('now'),1),(1,datetime('now'),0),(1,datetime('now','-20 minutes'),0);""")
        db.close()
        with patch.dict(os.environ, ATLAS_PULSE_DB=str(path)):
            self.assertEqual(observations("checkout"), dict(failed=1, requests=2))
            async with connect() as s:
                r = await investigate(
                    s,
                    "Checkout health",
                    self.mem,
                    "live",
                    None,
                    lambda q: "both",
                    Draft(),
                )
                self.assertEqual(r["results"]["checkout.rate"]["percent"], 50)
                self.assertEqual(r["source"], "PulseCheck")
