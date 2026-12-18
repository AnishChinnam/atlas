"""Run a live, scoped Atlas investigation from the project root."""

import argparse, asyncio, json, hashlib
from agent.engine import investigate
from agent.memory import Memory
from agent.run import connect


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question", nargs="*")
    parser.add_argument("--thread", default="default")
    parser.add_argument("--forget", action="store_true")
    args = parser.parse_args()
    memory = Memory()
    key = "cli:" + hashlib.sha256(args.thread.encode()).hexdigest()
    if args.forget:
        memory.clear(key)
        return
    q = " ".join(args.question).strip()
    if not 0 < len(q) <= 400:
        parser.error("Enter a question of 1–400 characters.")
    async with asyncio.timeout(90):
        async with connect() as session:
            print(json.dumps(await investigate(session, q, memory, key), indent=2))


if __name__ == "__main__":
    asyncio.run(main())
