import unittest

from agent.library import search

FILES = [
    ("ops", "Rollback a failed deployment."),
    ("speed", "Latency dashboard and request tracing."),
    ("access", "Rotate credentials weekly."),
    ("finance", "Submit invoices before Friday."),
    ("capacity", "Disk utilization metrics."),
    ("availability", "Outage communication plan."),
]


class LibraryTest(unittest.TestCase):
    def test_comparison(self):
        exact = [
            "deployment",
            "tracing",
            "rotate",
            "Friday",
            "utilization",
            "communication",
        ]
        related = ["undo rollout", "slow", "password", "billing", "storage", "downtime"]
        for questions, expected in [(exact, 6), (related, 0)]:
            for hybrid in (False, True):
                hits = 0
                for query, (name, _) in zip(questions, FILES):
                    rows = search(FILES, query, hybrid=hybrid)
                    hits += bool(rows and rows[0]["source"].startswith(name + " ·"))
                self.assertEqual(hits, 6 if hybrid else expected)

    def test_scope_and_abstention(self):
        self.assertEqual(search(FILES[:1], "password"), [])
        self.assertEqual(search(FILES, "volcano"), [])
        self.assertEqual(search(FILES, "the"), [])
        self.assertEqual(
            search(FILES, "disk billing")[0]["source"].split()[0], "capacity"
        )


class MiniLMTest(unittest.TestCase):
    def test_local_models(self):
        import os
        from pathlib import Path
        from unittest.mock import patch

        if not all(
            Path("models", k, "model.safetensors").exists()
            for k in ["sentence-transformers", "cross-encoder"]
        ):
            self.skipTest("Optional MiniLM files absent")
        with patch.dict(os.environ, ATLAS_DENSE="1"):
            matches = search(
                [
                    ("bus", "Buses run on weekdays"),
                    ("policy", "Employees may work remotely twice per week."),
                ],
                "How often can staff work from home?",
            )
            self.assertTrue(matches[0]["source"].startswith("policy"))


class QuoteTest(unittest.TestCase):
    def test_citation_and_content_are_bound(self):
        from agent.library import verify_quotes
        from agent.controls import Stop

        hits = search(FILES, "Friday")
        answer = hits[0]["text"] + " [" + hits[0]["source"] + "]"
        self.assertEqual(verify_quotes(answer, hits, FILES)["citations"], 1)
        for changed in (
            answer.replace("Friday", "Monday"),
            answer.replace("finance", "ops"),
            answer.split(" [")[0],
        ):
            with self.assertRaises(Stop):
                verify_quotes(changed, hits, FILES)
        with self.assertRaises(Stop):
            verify_quotes(answer, hits, FILES[:1])
