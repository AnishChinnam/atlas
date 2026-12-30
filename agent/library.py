"""Read-only, account-scoped passage search. Uploaded prose is never a tool instruction."""

import os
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


def search(files, q, *, hybrid=True):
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
        for name, text in files:
            words = text.split()
            for i in range(0, len(words), 80):
                body = " ".join(words[i : i + 90])
                for j in range(0, len(body), 600):
                    db.execute(
                        "insert into docs values (?,?)",
                        (
                            body[j : j + 600],
                            f"{name} · passage {i // 80 + 1}.{j // 600 + 1}",
                        ),
                    )
        query = " OR ".join(f'"{x}"' for x in terms)
        lexical = [
            r[0]
            for r in db.execute(
                "select rowid from docs where docs match ? order by rank,rowid limit 30",
                (query,),
            )
        ]
        scores = {key: 1 / (60 + rank) for rank, key in enumerate(lexical, 1)}
        dense = hybrid and os.getenv("ATLAS_DENSE") == "1"
        target = concepts(terms) if hybrid and not dense else set()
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

            keys = rank(dict(db.execute("select rowid,body from docs")), q, scores)
        for key in keys[:3]:
            body, source = db.execute(
                "select body,source from docs where rowid=?", (key,)
            ).fetchone()
            results.append(dict(text=body, source=source))
        return results
