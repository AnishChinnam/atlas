"""Read-only, account-scoped passage search. Uploaded prose is never a tool instruction."""

import re
import sqlite3
from contextlib import closing


def search(files, q):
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
        return [
            dict(text=a, source=b)
            for a, b in db.execute(
                "select body,source from docs where docs match ? order by rank,rowid limit 3",
                (query,),
            )
        ]
