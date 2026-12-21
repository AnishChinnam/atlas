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
