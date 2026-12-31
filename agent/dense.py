"""Local account-scoped MiniLM retrieval. Reuse account-scoped upload embeddings."""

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


def rank(rows, q, scores, cached=None, rerank=True):
    import torch

    if not rows:
        return []
    import base64

    cached = cached or {}
    missing = [k for k in rows if k not in cached]
    fresh = dict(zip(missing, vectors([rows[k] for k in missing]), strict=True))
    query = next(vectors([q]))

    def lookup(k):
        if k in fresh:
            return fresh[k]
        return torch.frombuffer(
            bytearray(base64.b64decode(cached[k])), dtype=torch.float32
        )

    sim = torch.stack([lookup(k) for k in rows]) @ query
    similarity = dict(zip(rows, sim.tolist()))
    for rank, (k, s) in enumerate(
        sorted(zip(rows, sim.tolist()), key=lambda v: -v[1])[:30], 1
    ):
        if s >= 0.25:
            scores[k] = scores.get(k, 0) + 1 / (60 + rank)
    keys = sorted(scores, key=scores.get, reverse=True)[:12]
    if not keys or not rerank:
        return keys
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
    ranked = [k for k, s in sorted(zip(keys, logits), key=lambda v: -v[1]) if s > -8]
    # Recover only a confident semantic leader when the reranker rejects every candidate.
    leader = max(keys, key=similarity.get)
    return ranked or ([leader] if similarity[leader] >= 0.35 else [])
