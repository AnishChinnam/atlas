import unittest
from target import escalate


class EscalateTests(unittest.TestCase):
    def test_below_limit(self):
        self.assertFalse(escalate(4, 100, 5))

    def test_exactly_at_limit_does_not_escalate(self):
        self.assertFalse(escalate(5, 100, 5))

    def test_above_limit(self):
        self.assertTrue(escalate(6, 100, 5))


if __name__ == "__main__":
    unittest.main()
