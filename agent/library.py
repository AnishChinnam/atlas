"""Read-only, account-scoped passage search. Uploaded prose is never a tool instruction."""

import os
import json
import base64
from . import controls
import re
import sqlite3
from contextlib import closing


# Binary concept vectors keep uploads offline and make synonyms auditable.
GROUPS = [
    set(group.split())
    for group in (
        "outage downtime unavailable offline unavailability",
        "latency delay delays slow slowness sluggish",
        "disk storage volume space",
        "password passwords credential credentials passphrase",
        "revert rollback undo backout",
        "deploy release deployment rollout",
        "billing invoice invoices pricing charges",
        "escalate escalation notify page paging oncall",
        "backup backups snapshot snapshots",
        "recovery restore recover restoration",
        "quota quotas limit limits cap",
        "refund refunds reimburse reimbursement",
    )
]


def concepts(words):
    return {i for i, group in enumerate(GROUPS) if not group.isdisjoint(words)}


def chunks(name, text):
    words = text.split()
    for i in range(0, len(words), 80):
        body = " ".join(words[i : i + 90])
        for j in range(0, len(body), 600):
            yield {
                "text": body[j : j + 600],
                "source": f"{name} · passage {i // 80 + 1}.{j // 600 + 1}",
            }


def index_file(name, text):
    passages = list(chunks(name, text))
    if os.getenv("ATLAS_DENSE") == "1":
        from .dense import vectors

        for item, vec in zip(
            passages, vectors([p["text"] for p in passages]), strict=True
        ):
            item["vector"] = base64.b64encode(vec.numpy().tobytes()).decode()
    return json.dumps(passages, ensure_ascii=False)


def verify_quotes(answer, hits, documents):
    """Independently resolve each quote against the account snapshot, not the model draft."""
    wanted = {h["source"] for h in hits}
    expected = [
        item["text"] + " [" + item["source"] + "]"
        for name, text in documents
        for item in chunks(name, text)
        if item["source"] in wanted
    ]
    if len(expected) != len(hits):
        raise controls.Stop("citation_mismatch")
    return dict(controls.check_answer(answer, expected), citations=len(expected))


def search(files, q, *, hybrid=True, indexed=None, mode=None):
    stop = set(
        "a an the why what is was does for did when how we and to in of are do can it should about on my with from this".split()
    )
    terms = sorted(set(re.findall(r"[^\W_]+", q.lower())) - stop)[:32]
    if not terms:
        return []
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(
            'create virtual table docs using fts5(body,source unindexed, tokenize="porter unicode61")'
        )
        cached = {}
        for name, text in files:
            saved = (indexed or {}).get(name)
            for item in json.loads(saved) if saved else chunks(name, text):
                key = db.execute(
                    "insert into docs values (?,?)", (item["text"], item["source"])
                ).lastrowid
                if item.get("vector"):
                    cached[key] = item["vector"]
        query = " OR ".join(f'"{x}"' for x in terms)
        lexical = [
            r[0]
            for r in db.execute(
                "select rowid from docs where docs match ? order by rank,rowid limit 30",
                (query,),
            )
        ]
        scores = {key: 1 / (60 + rank) for rank, key in enumerate(lexical, 1)}
        if mode is None:
            mode = (
                "bm25"
                if not hybrid
                else ("rerank" if os.getenv("ATLAS_DENSE") == "1" else "concepts")
            )
        dense = mode in ("vectors", "fusion", "rerank")
        if mode == "vectors":
            scores = {}
        target = concepts(terms) if mode == "concepts" else set()
        if target:
            matches = []
            for key, body in db.execute("select rowid,body from docs"):
                features = concepts(set(re.findall(r"[^\W_]+", body.lower())))
                shared = len(target & features)
                if shared:
                    cosine = shared / (len(target) * len(features)) ** 0.5
                    matches.append((-cosine, key))
            for rank, (_, key) in enumerate(sorted(matches)[:30], 1):
                scores[key] = scores.get(key, 0) + 1 / (60 + rank)
        results = []
        keys = sorted(scores, key=scores.get, reverse=True)
        if dense:
            from .dense import rank

            keys = rank(
                dict(db.execute("select rowid,body from docs")),
                q,
                scores,
                cached,
                mode == "rerank",
            )
        for key in keys[:3]:
            body, source = db.execute(
                "select body,source from docs where rowid=?", (key,)
            ).fetchone()
            results.append(dict(text=body, source=source))
        return results
