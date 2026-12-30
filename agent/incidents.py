"""Read active PulseCheck incidents, investigate once and save reports locally."""

import asyncio, os, sqlite3, json, hashlib, time
from pathlib import Path
from contextlib import closing
from .engine import investigate
from .memory import Memory
from .run import connect


class Evidence:
    def draft(self, q, claims, feedback):
        return list(claims) if feedback else list(claims)[:3]


async def scan(directory=Path(".state/incidents")):
    source = Path(os.environ["ATLAS_PULSE_DB"]).resolve(strict=True)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute(
            "select i.id,i.opened_at,lower(m.name) from incidents i join monitors m on m.id=i.monitor_id where i.resolved_at is null and m.enabled=1"
        ).fetchall()
    for ident, opened, name in rows:
        service = name.removesuffix(" service")
        if service not in ("checkout", "search"):
            continue
        key = hashlib.sha256(f"{source}-{ident}-{opened}".encode()).hexdigest()
        output = directory / (key + ".json")
        if output.exists():
            continue
        async with connect() as session:
            result = await investigate(
                session,
                f"Check {service} against policy and include recovery",
                Memory(directory / "history.db"),
                key,
                route=lambda _: "both",
                select=lambda *_: 0,
                generator=Evidence(),
            )
        if result["status"] in ["blocked", "clarify"]:
            continue
        temp = output.with_suffix(".tmp")
        temp.write_text(json.dumps(result, indent=2))
        temp.replace(output)
        print("Saved", output)


if __name__ == "__main__":
    asyncio.run(scan())
