import unittest
from evals.gate import checks


class Gate(unittest.TestCase):
    def test_regressions(self):
        ref = dict(question="probe", correct=True, ms=300, tokens=100, usd=0.0001)
        self.assertEqual(checks([ref], [ref]), [])
        for key, value in dict(correct=False, ms=3500, tokens=160, usd=0.0002).items():
            with self.subTest(key=key):
                self.assertTrue(checks([{**ref, key: value}], [ref]))
        self.assertTrue(checks([], [ref]))
