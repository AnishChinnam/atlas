import sys, unittest

if "--solutions" in sys.argv:
    sys.argv.remove("--solutions")
    import solutions as work
else:
    import exercises as work

good = {"ok": True}
bad = {"ok": False}


class Day1(unittest.TestCase):
    def test_percentage(self):
        self.assertEqual(work.failure_rate(12, 150), 8)
        self.assertEqual(work.failure_rate(1, 3), 33.33)
        self.assertEqual(work.failure_rate(0, 1), 0)

    def test_invalid(self):
        for pair in [(0, 0), (-1, 2), (3, 2), (0, -2)]:
            with self.assertRaises(ValueError):
                work.failure_rate(*pair)


class Day2(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(work.summarize([bad, good, bad]), (2, 3))
        self.assertEqual(work.summarize([]), (0, 0))


class Day3(unittest.TestCase):
    def test_alerts(self):
        data = {"z": [bad], "x": [], "a": [bad, bad, good], "b": [bad, good]}
        self.assertEqual(work.alerts(data, 50), ["a", "z"])
        self.assertEqual(work.alerts(data, 100), [])


if __name__ == "__main__":
    unittest.main()
