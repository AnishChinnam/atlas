from pathlib import Path
import json, re, sqlite3
from mcp.server.fastmcp import FastMCP

from agent.deployments import workflow_failure, related_changes, container_signals
from agent.functions import catalog, observations, assess, difference

mcp = FastMCP("Atlas")
for tool in (
    catalog,
    assess,
    difference,
    workflow_failure,
    related_changes,
    container_signals,
):
    mcp.tool()(tool)
root = Path(__file__).resolve().parents[1] / "knowledge"
db = sqlite3.connect(":memory:", check_same_thread=False)
db.execute("CREATE VIRTUAL TABLE docs USING fts5(source UNINDEXED,body)")
for path in sorted(root.glob("*.md")):
    for i, block in enumerate(path.read_text().strip().split("\n\n"), 1):
        db.execute("INSERT INTO docs VALUES (?,?)", (f"{path.name}#{i}", block))


@mcp.tool()
def retrieve(service: str, question: str) -> dict:
    """Rank runbook paragraphs with SQLite FTS5 BM25."""
    words = set(re.findall("[a-z]+", question.lower()))
    terms = (
        ["recovery", "successful", "closing"]
        if words & {"recovery", "recover", "close", "closing", "successful"}
        else ["policy", "escalate"]
    )
    query = " OR ".join(sorted(words.union(terms)))
    hit = db.execute(
        "SELECT source,body FROM docs WHERE docs MATCH ? AND source GLOB ? ORDER BY rank LIMIT 1",
        (query, service + ".md#*"),
    ).fetchone()
    return dict(source=hit[0], text=hit[1]) if hit else {}


@mcp.tool()
def metrics(service: str) -> dict:
    """Read failure and request counts for the configured ten-minute window."""
    return observations(service)


@mcp.tool()
def rate(failed: int, requests: int) -> dict:
    """Compute the percentage of failed requests."""
    if not 0 <= failed <= requests or requests <= 0:
        raise ValueError("Invalid counts")
    return {"percent": round(100 * failed / requests, 2)}


if __name__ == "__main__":
    mcp.run(transport="stdio")
