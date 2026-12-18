"""LoRA causal language modeling. Only answer tokens contribute to loss."""

import json, random
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import get_peft_model, LoraConfig
from tuning.train import dataset, classes


def main():
    torch.manual_seed(42)
    torch.set_num_threads(4)
    rng = random.Random(42)
    tok = AutoTokenizer.from_pretrained("models/pythia")
    base = AutoModelForCausalLM.from_pretrained("models/pythia")
    model = get_peft_model(
        base,
        LoraConfig(
            task_type="CAUSAL_LM",
            target_modules=["query_key_value"],
            r=8,
            lora_alpha=16,
        ),
    )
    model.print_trainable_parameters()

    def prompt(q):
        return tok.encode(
            "Choose A for documentation, B for metrics, C for both.\nQuestion: "
            + q
            + "\nChoice:"
        )

    choices = [tok.encode(" " + s) for s in "ABC"]
    assert all(len(t) == 1 for t in choices)
    ids = [t[0] for t in choices]

    def batch(data):
        seq = [prompt(q) for q, _ in data]
        n = max(map(len, seq))
        x = torch.tensor([s + [tok.eos_token_id] * (n - len(s)) for s in seq])
        logits = model(x, use_cache=False).logits[
            range(len(seq)), [len(s) - 1 for s in seq]
        ]
        return logits, torch.tensor([ids[i] for _, i in data])

    @torch.no_grad()
    def measure():
        model.eval()
        data = dataset(True)
        logits, y = batch(data)
        return {
            "constrained_correct": int(
                (logits[:, ids].argmax(1) == torch.tensor([i for q, i in data])).sum()
            ),
            "free_correct": int((logits.argmax(1) == y).sum()),
            "mean_loss": torch.nn.functional.cross_entropy(logits, y).item(),
            "predictions": [
                dict(question=q, expected=classes[i], prediction=classes[j])
                for (q, i), j in zip(data, logits[:, ids].argmax(1).tolist())
            ],
        }

    report = {"before": measure(), "loss": [], "held_out": 18, "train": 72}
    opt = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=0.001
    )
    train = dataset()
    for epoch in range(5):
        model.train()
        rng.shuffle(train)
        losses = []
        for start in range(0, len(train), 8):
            logits, y = batch(train[start : start + 8])
            loss = torch.nn.functional.cross_entropy(logits, y)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1)
            opt.step()
            losses.append(loss.item())
        report["loss"].append(sum(losses) / len(losses))
        print(epoch, report["loss"][-1], flush=True)
    report["after"] = measure()
    model.save_pretrained("models/causal")
    Path("results/causal.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
