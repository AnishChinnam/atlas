from agent.verify import check
from agent.controls import forward
import os, asyncio, sys, json, re, time
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@asynccontextmanager
async def connect(*, deployment=False):
    keys = (
        (
            "ATLAS_ACTIONS_REPO",
            "ATLAS_ACTIONS_TOKEN",
            "ATLAS_DOCKER_CONTAINER",
            "ATLAS_USE_GH_CLI",
        )
        if deployment
        else ("ATLAS_PULSE_DB",)
    )
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agent.server"],
        env={k: os.environ[k] for k in keys if k in os.environ},
    )
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        tools = {t.name for t in (await session.list_tools()).tools}
        if not {"retrieve", "metrics", "rate"} <= tools:
            raise RuntimeError(tools)
        yield session


@lru_cache
def router():
    from tuning.train import torch, AutoTokenizer, AutoModelForSequenceClassification
    from peft import PeftModel

    tok = AutoTokenizer.from_pretrained("models/pythia")
    base = AutoModelForSequenceClassification.from_pretrained(
        "models/pythia", num_labels=3, pad_token_id=tok.eos_token_id
    )
    return tok, PeftModel.from_pretrained(base, "models/router").eval()


def planner(question):
    words = set(re.findall("[a-z]+", question.lower()))
    services = words.intersection(
        json.loads(Path("knowledge/metrics.json").read_text())
    )
    if len(services) != 1:
        return None, "abstain", None
    from tuning.train import torch, classes

    tok, model = router()
    with torch.no_grad():
        raw = classes[
            model(**tok(question, return_tensors="pt", truncation=True, max_length=128))
            .logits.argmax()
            .item()
        ]
    docs = words & set(
        "policy rules recovery close runbook threshold documentation escalate".split()
    )
    stats = words & set(
        "metrics statistics count totals numbers stats failed errors current requests".split()
    )
    route = (
        "both" if docs and stats else "docs" if docs else "metrics" if stats else raw
    )
    return services.pop(), route, raw


async def researcher(call, service, question):
    doc = await call("retrieve", service=service, question=question)
    return doc


async def analyst(call, service):
    data = await call("metrics", service=service)
    return {**data, **await call("rate", **data), "source": "metrics.json#" + service}


@lru_cache
def writer():
    from transformers import AutoTokenizer, AutoModelForCausalLM

    return AutoTokenizer.from_pretrained(
        "models/writer"
    ), AutoModelForCausalLM.from_pretrained("models/writer").eval()


def generate(question, evidence):
    tok, model = writer()
    prompt = tok.apply_chat_template(
        [
            {
                "role": "system",
                "content": "Copy the relevant evidence lines verbatim, including source references. Preserve line breaks. No commentary.",
            },
            {"role": "user", "content": question + "\nEvidence: " + evidence},
        ],
        tokenize=False,
        add_generation_prompt=True,
    )
    x = tok(prompt, return_tensors="pt")
    out = model.generate(
        **x, max_new_tokens=100, do_sample=False, pad_token_id=tok.eos_token_id
    )
    return tok.decode(out[0, x.input_ids.shape[1] :], skip_special_tokens=True).strip()


def constrained(q, answer):
    """Let the LM choose which evidence line leads. Preserve every source."""
    import torch

    lines = answer.splitlines()
    tok, model = writer()
    options = "\n".join(f"{chr(65 + i)}. {line}" for i, line in enumerate(lines))
    prompt = tok.apply_chat_template(
        [
            {
                "role": "user",
                "content": f"Question: {q}\nWhich line should lead the answer? Output only the letter.\n{options}",
            }
        ],
        tokenize=False,
        add_generation_prompt=True,
    )
    ids = [
        tok.encode(chr(65 + i), add_special_tokens=False)[0] for i in range(len(lines))
    ]
    with torch.no_grad():
        logits = forward(model, tok(prompt, return_tensors="pt")).logits[0, -1, ids]
    first = lines.pop(int(logits.argmax()))
    return "\n".join([first, *lines])


async def run(session, q, write=False):
    start = time.monotonic()
    service, plan, raw = planner(q)
    trace = []

    async def call(name, **args):
        result = await session.call_tool(name, args)
        if result.isError:
            raise RuntimeError(result.content)
        trace.append(name)
        return result.structuredContent or json.loads(result.content[0].text)

    jobs = []
    if plan in ("docs", "both"):
        jobs.append(researcher(call, service, q))
    if plan in ("metrics", "both"):
        jobs.append(analyst(call, service))
    evidence = await asyncio.gather(*jobs)
    lines = []
    for e in evidence:
        if not e:
            continue
        text = (
            e.get("text")
            or f"{service}: {e['failed']} of {e['requests']} requests failed ({e['percent']:g}%)."
        )
        lines.append(text + " [" + e["source"] + "]")
    if len(evidence) == 2 and evidence[0]:
        threshold = re.search(r"exceeds ([0-9.]+)%", evidence[0]["text"])
        if threshold:
            lines.append(
                "Escalate."
                if evidence[1]["percent"] > float(threshold[1])
                else "Below or at threshold."
            )
    answer = "\n".join(lines) or "Specify one supported service."
    draft = (
        (generate if write == "free" else constrained)(q, answer)
        if write and lines
        else None
    )
    return dict(
        question=q,
        plan=plan,
        model_route=raw,
        tools=trace,
        evidence=evidence,
        answer=answer,
        verification=check(draft, answer),
        generated_draft=draft,
        ms=round((time.monotonic() - start) * 1000),
    )


async def main():
    async with connect() as session:
        print(json.dumps(await run(session, " ".join(sys.argv[1:]), True), indent=2))


if __name__ == "__main__":
    asyncio.run(main())
