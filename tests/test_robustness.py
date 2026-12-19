import unittest, json
from pathlib import Path
from collections import Counter
from evals.robustness import cases, prompt
from evals.robustness_report import summarize


class RoutingStudy(unittest.TestCase):
    def test_balanced_and_reproducible(self):
        rows = list(
            map(json.loads, Path("results/robustness.jsonl").read_text().splitlines())
        )
        self.assertEqual(len({r["q"] for r in rows}), 1440)
        self.assertEqual(Counter(r["gold"] for r in rows), {0: 480, 1: 480, 2: 480})
        self.assertEqual(
            list(cases()),
            [{k: v for k, v in r.items() if k not in ("base", "lora")} for r in rows],
        )
        self.assertEqual(
            summarize(rows),
            json.loads(Path("results/robustness-summary.json").read_text()),
        )

    def test_rotations(self):
        for n, word in enumerate(("documentation", "metrics", "both")):
            self.assertTrue(prompt("test", n).startswith("Choose A for " + word))
