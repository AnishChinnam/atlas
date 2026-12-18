"""CPU constrained-choice experiment. Run from the repository root."""

import json
from time import perf_counter
from pathlib import Path


def cases():
    for s, t in [("checkout", "search"), ("search", "checkout")]:
        for prefix in [
            "Please",
            "For triage,",
            "For my notes,",
            "For the team,",
            "Before handoff,",
        ]:
            for verb in ["show", "summarize", "report", "explain"]:
                for label, topic, dual in [
                    ("A", "policy", False),
                    ("A", "recovery", False),
                    ("B", "failure rate", False),
                    ("B", "metrics", True),
                    ("C", "health", False),
                    ("C", "health", True),
                ]:
                    target = s + " and " + t if dual else s
                    yield dict(
                        q=f"{prefix} {verb} {target} {topic}.",
                        gold=label,
                        topic=topic,
                        services=[s, t] if dual else [s],
                    )


def main():
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from peft import PeftModel

    torch.set_num_threads(3)
    rows = list(cases())
    with torch.inference_mode():
        for name in ["pythia", "causal", "writer"]:
            if name == "causal":
                model = PeftModel.from_pretrained(model, "models/causal").eval()
            else:
                tok = AutoTokenizer.from_pretrained("models/" + name)
                model = AutoModelForCausalLM.from_pretrained("models/" + name).eval()
            choices = [tok.encode(" " + x, add_special_tokens=False) for x in "ABC"]
            assert all(len(x) == 1 for x in choices)
            for row in rows:
                prompt = (
                    "Choose A for documentation, B for metrics, C for both.\nQuestion: "
                    + row["q"]
                    + "\nChoice:"
                )
                ids = tok(prompt, return_tensors="pt").input_ids
                start = perf_counter()
                logits = model(ids, use_cache=False).logits[
                    0, -1, [x[0] for x in choices]
                ]
                answer = "ABC"[logits.argmax().item()]
                row[name] = dict(
                    choice=answer,
                    ms=round(1000 * (perf_counter() - start), 3),
                    tokens=ids.shape[1] + 1,
                )
            print(name, sum(r[name]["choice"] == r["gold"] for r in rows), flush=True)
            Path("results/routing-study.json").write_text(
                json.dumps(rows, indent=2) + "\n"
            )


if __name__ == "__main__":
    main()
