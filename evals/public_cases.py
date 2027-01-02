"""Export every recorded route and execution result, including misses."""

import json
from pathlib import Path
from evals.strategies import expected
from evals.robustness import prompt

modes = ("direct", "serial", "workers", "reflect", "uncapped")
models = ("pythia", "causal", "writer")


def main():
    cases = json.loads(Path("results/strategies.json").read_text())
    assert len(cases) == 240
    routes = {m: 0 for m in models}
    execution = {m: 0 for m in modes}
    rows = []
    for case in cases:
        keys = sorted(expected(case))
        row = dict(
            prompt=prompt(case["q"], 0),
            expected_choice=case["gold"],
            expected_keys=keys,
            routes={},
            execution={},
        )
        for model in models:
            choice = case[model]["choice"]
            ok = choice == case["gold"]
            row["routes"][model] = dict(choice=choice, correct=ok)
            routes[model] += ok
        for mode in modes:
            actual = case[mode]["keys"]
            ok = set(actual) == set(keys)
            assert ok == case[mode]["exact"]
            row["execution"][mode] = dict(keys=actual, correct=ok)
            execution[mode] += ok
        rows.append(row)
    print(routes, execution)
    Path("results/public-cases.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows)
    )


if __name__ == "__main__":
    main()
