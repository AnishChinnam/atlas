"""Ablation runner: fixtures x harness strategies, with solve rate, failure labels, latency and tokens.

python -m harness.ablate --policy scripted     # pipeline check, no model
python -m harness.ablate --policy anthropic --repeats 3   # needs ANTHROPIC_API_KEY
"""

import argparse, json, os, statistics
from collections import Counter
from pathlib import Path
from harness.loop import FIXTURES, STRATEGIES, Task, run_task
from harness.policies import AnthropicPolicy, ScriptedPolicy, fixed_fix

OUT = Path(__file__).resolve().parents[1] / "results" / "harness"


def make_policy(kind, task):
    if kind == "scripted":
        return ScriptedPolicy(fixed_fix(task.name))
    return AnthropicPolicy()


def summarize(rows):
    total = len(rows)
    solved = sum(r["solved"] for r in rows)
    tokens = sum(r["tokens"]["input_tokens"] + r["tokens"]["output_tokens"] for r in rows)
    return dict(
        runs=total,
        solved=solved,
        solve_rate=round(solved / total, 3) if total else 0,
        labels=dict(Counter(r["label"] for r in rows if r["label"])),
        median_ms=round(statistics.median(r["ms"] for r in rows)) if rows else 0,
        tokens=tokens,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", choices=["scripted", "anthropic"], default="scripted")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--strategies", nargs="*", default=list(STRATEGIES))
    args = ap.parse_args()
    if args.policy == "anthropic" and not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY, or run with --policy scripted.")
    tasks =[Task(p.name) for p in sorted(FIXTURES.iterdir()) if p.is_dir()]
    report, detail = {}, []
    for strategy in args.strategies:
        rows = []
        for task in tasks:
            for _ in range(args.repeats):
                row = run_task(task, make_policy(args.policy, task), strategy)
                rows.append(row)
                detail.append({k: v for k, v in row.items() if k != "trace"})
        report[strategy] = summarize(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"ablation-{args.policy}.json"
    out.write_text(json.dumps(dict(policy=args.policy, summary=report, runs=detail), indent=2))
    print(f"{'strategy':<14}{'solved':>10}{'rate':>7}{'median ms':>11}{'tokens':>9}  labels")
    for name, s in report.items():
        print(
            f"{name:<14}{s['solved']:>4}/{s['runs']:<5}{s['solve_rate']:>7}"
            f"{s['median_ms']:>11}{s['tokens']:>9}  {s['labels'] or '-'}"
        )
    print("wrote", out)


if __name__ == "__main__":
    main()
