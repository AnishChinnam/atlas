"""Keep only compact task state. Never use old measurements as fresh evidence."""

from contextlib import contextmanager
import json, sqlite3, time
from pathlib import Path


class Memory:
    def __init__(self, path=".state/atlas.sqlite3"):
        self.path = Path(path)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS turns(id INTEGER PRIMARY KEY, thread TEXT NOT NULL, ts INTEGER NOT NULL, state TEXT NOT NULL)"
            )
            db.execute("CREATE INDEX IF NOT EXISTS by_thread ON turns(thread,id)")
        self.path.chmod(0o600)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=3)
        try:
            with db:
                db.execute("PRAGMA secure_delete=ON")
                yield db
        finally:
            db.close()

    def read(self, key):
        with self.connection() as db:
            db.execute("DELETE FROM turns WHERE ts<?", (int(time.time()) - 604800,))
            rows = db.execute(
                "SELECT state FROM turns WHERE thread=? ORDER BY id DESC LIMIT 8",
                (key,),
            ).fetchall()
        history = []
        for (state,) in rows:
            if sum(map(len, history)) + len(state) > 1600:
                break
            history.append(state)
        return [json.loads(row) for row in history]

    def save(self, key, state):
        with self.connection() as db:
            db.execute(
                "INSERT INTO turns(thread,ts,state) VALUES(?,?,?)",
                (key, int(time.time()), json.dumps(state)),
            )
            db.execute(
                "DELETE FROM turns WHERE thread=? AND id NOT IN (SELECT id FROM turns WHERE thread=? ORDER BY id DESC LIMIT 8)",
                (key, key),
            )
            db.execute(
                "DELETE FROM turns WHERE id <= (SELECT id FROM turns ORDER BY id DESC LIMIT 1 OFFSET 4096)"
            )

    def clear(self, key):
        with self.connection() as db:
            db.execute("DELETE FROM turns WHERE thread=?", (key,))
