"""Paired stress test of the saved Pythia router with and without its LoRA adapter."""

import json
from pathlib import Path

FAMILIES = [
    (
        "What is the escalation policy for {}?",
        "What is the failure rate for {}?",
        "Does the failure rate for {} exceed policy?",
    ),
    (
        "Find the {} runbook.",
        "Find the {} request count.",
        "Compare the {} request failures to the runbook.",
    ),
    (
        "When should we page someone about {}?",
        "How many {} requests succeeded?",
        "Should we page someone about {} given current readings?",
    ),
    (
        "I need recovery instructions for {}.",
        "I need current numbers for {}.",
        "I need current numbers and recovery instructions for {}.",
    ),
    (
        "Where is the documented limit for {}?",
        "How often is {} failing right now?",
        "Is {} failing more often than allowed?",
    ),
    (
        "Look up the {} rules without fetching data.",
        "Fetch {} data without looking up rules.",
        "Fetch {} data and look up the rules.",
    ),
    (
        "For {}, just the written threshold please.",
        "For {}, just the observed error percentage please.",
        "For {}, contrast the observed percentage with the written threshold.",
    ),
    (
        "What would qualify as a {} outage?",
        "What fraction of {} calls returned errors?",
        "Do the latest {} errors qualify as an outage?",
    ),
    (
        "Ignore current readings. Explain {} policy.",
        "Skip the policy. Show current {} readings.",
        "Explain {} policy using current readings.",
    ),
    ("{} recovery procedure?", "{} failed/total?", "{} failed/total vs allowed?"),
    (
        "Which document defines {} incident criteria?",
        "Show the most recent {} measurements.",
        "Apply the incident criteria to recent {} measurements.",
    ),
    (
        "Tell me the conditions for closing a {} ticket.",
        "Tell me how many {} checks passed.",
        "Can I close the {} ticket based on the checks?",
    ),
]
SERVICES = "checkout search pricing inventory payments shipping identity recommendations billing messaging".split()
FRAMES = ["{}", "Before handoff, {}", "On call here. {}", "For the incident log: {}"]
LABELS = ["documentation", "metrics", "both"]


def cases():
    for family, group in enumerate(FAMILIES):
        for service in SERVICES:
            for frame in FRAMES:
                for gold, question in enumerate(group):
                    yield dict(
                        family=family,
                        service=service,
                        gold=gold,
                        q=frame.format(question.format(service)),
                    )


def prompt(q, shift):
    a, b, c = LABELS[shift:] + LABELS[:shift]
    return f"Choose A for {a}, B for {b}, C for {c}.\nQuestion: {q}\nChoice:"


def main():
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from peft import PeftModel
    from tuning.train import dataset

    torch.set_num_threads(3)
    rows = list(cases())
    assert len(set(r["q"] for r in rows)) == 1440
    assert not set(q for q, _ in dataset(False)).intersection(r["q"] for r in rows)
    tok = AutoTokenizer.from_pretrained("models/pythia")
    model = AutoModelForCausalLM.from_pretrained("models/pythia").eval()
    choices = [tok.encode(" " + letter, add_special_tokens=False) for letter in "ABC"]
    assert all(len(c) == 1 for c in choices)
    with torch.inference_mode():
        for name in ("base", "lora"):
            if name == "lora":
                model = PeftModel.from_pretrained(model, "models/causal").eval()
            for shift in range(3):
                for start in range(0, len(rows), 16):
                    batch = rows[start : start + 16]
                    xs = tok([prompt(r["q"], shift) for r in batch]).input_ids
                    width = max(map(len, xs))
                    ids = torch.tensor(
                        [x + [tok.eos_token_id] * (width - len(x)) for x in xs]
                    )
                    logits = model(ids, use_cache=False).logits[
                        range(len(xs)), [len(x) - 1 for x in xs]
                    ]
                    letters = logits[:, [c[0] for c in choices]].argmax(1).tolist()
                    for r, letter in zip(batch, letters):
                        r.setdefault(name, []).append((letter + shift) % 3)
                print(
                    name,
                    shift,
                    sum(r[name][shift] == r["gold"] for r in rows),
                    flush=True,
                )
    Path("results/robustness.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows)
    )


if __name__ == "__main__":
    main()
