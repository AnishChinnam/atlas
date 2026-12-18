import unittest
from collections import Counter
from evals.routes import cases
from evals.strategies import expected


class StudyTests(unittest.TestCase):
    def test_balance(self):
        rows = list(cases())
        self.assertEqual(len({r["q"] for r in rows}), 240)
        self.assertEqual(Counter(r["gold"] for r in rows), dict(A=80, B=80, C=80))

    def test_comparison_requires_both_decisions(self):
        keys = expected(list(cases())[5])
        self.assertEqual(len(keys), 7)
        self.assertTrue({"gap", "checkout.decision", "search.decision"} <= keys)
