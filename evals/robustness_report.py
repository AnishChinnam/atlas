"""Recompute aggregate scores and paired family-level resampling from raw results."""

import json, random
from pathlib import Path
from collections import Counter
from statistics import mean


def summarize(rows):
    groups = sorted(set(r["family"] for r in rows))

    def correct(r, k, i=0):
        return int(r[k][i] == r["gold"])

    def delta(family):
        return mean(
            correct(r, "lora") - correct(r, "base")
            for r in rows
            if r["family"] == family
        )

    diffs = list(map(delta, groups))
    rng = random.Random(17)
    boots = sorted(mean(rng.choices(diffs, k=len(groups))) for _ in range(10000))
    data = {
        "delta_pp": 100 * mean(diffs),
        "bootstrap_pp": [100 * boots[i] for i in (249, 9749)],
        "families": diffs,
    }
    for key in ("base", "lora"):
        data[key] = dict(
            correct=[sum(correct(r, key, i) for r in rows) for i in range(3)],
            consistent=sum(len(set(r[key])) == 1 for r in rows),
            letters=[
                dict(Counter("ABC"[(r[key][i] - i) % 3] for r in rows))
                for i in range(3)
            ],
            by_class=[
                sum(correct(r, key) for r in rows if r["gold"] == i) for i in range(3)
            ],
        )
    return data


if __name__ == "__main__":
    rows = list(
        map(json.loads, Path("results/robustness.jsonl").read_text().splitlines())
    )
    print(json.dumps(summarize(rows), indent=2))
