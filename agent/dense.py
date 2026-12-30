"""Local account-scoped MiniLM retrieval. Only model weights are cached."""

from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "models"


@lru_cache(maxsize=2)
def load(name):
    import torch
    from transformers import (
        AutoTokenizer,
        AutoModel,
        AutoModelForSequenceClassification,
    )

    torch.set_num_threads(3)
    cls = (
        AutoModel
        if name == "sentence-transformers"
        else AutoModelForSequenceClassification
    )
    return AutoTokenizer.from_pretrained(
        ROOT / name, local_files_only=True
    ), cls.from_pretrained(
        ROOT / name, local_files_only=True, use_safetensors=True
    ).eval()


def vectors(texts):
    import torch

    tok, net = load("sentence-transformers")
    with torch.inference_mode():
        for i in range(0, len(texts), 16):
            inputs = tok(
                texts[i : i + 16],
                padding=True,
                truncation=True,
                max_length=192,
                return_tensors="pt",
            )
            mask = inputs.attention_mask.unsqueeze(-1)
            yield from torch.nn.functional.normalize(
                (net(**inputs).last_hidden_state * mask).sum(1)
            )


def rank(rows, q, scores):
    import torch

    if not rows:
        return []
    embeddings = torch.stack(list(vectors([q, *rows.values()])))
    sim = embeddings[1:] @ embeddings[0]
    for rank, (k, s) in enumerate(
        sorted(zip(rows, sim.tolist()), key=lambda v: -v[1])[:30], 1
    ):
        if s >= 0.25:
            scores[k] = scores.get(k, 0) + 1 / (60 + rank)
    keys = sorted(scores, key=scores.get, reverse=True)[:12]
    if not keys:
        return []
    tok, net = load("cross-encoder")
    with torch.inference_mode():
        inputs = tok(
            [q] * len(keys),
            [rows[k] for k in keys],
            truncation=True,
            padding=True,
            max_length=256,
            return_tensors="pt",
        )
        logits = net(**inputs).logits.flatten().tolist()
    return [k for k, s in sorted(zip(keys, logits), key=lambda v: -v[1]) if s > -8]
