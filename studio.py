import asyncio, json, secrets, re, logging, os
from pathlib import Path
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.responses import JSONResponse, FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from agent.engine import investigate, ROLES
from agent.run import connect
from agent.memory import Memory
from agent import controls

memory = Memory()
gate = asyncio.Lock()


async def index(request):
    return FileResponse("ui/index.html", headers={"Cache-Control": "no-store"})


async def icon(request):
    return FileResponse("web/public/atlas.svg")


async def cover_asset(request):
    return FileResponse(Path("web/public") / request.url.path.rsplit("/", 1)[1])


async def relief(request):
    return FileResponse("web/public/relief.js", media_type="text/javascript")


async def appearance(request):
    return FileResponse("web/public/appearance.js", media_type="text/javascript")


async def reports(request):
    return JSONResponse(
        {
            k: json.loads(Path("results", k + ".json").read_text())
            for k in ("boundaries", "benchmark", "free", "training", "causal")
        }
    )


async def interact(request):
    origin = request.headers.get("origin")
    if origin and origin != "http://" + request.headers.get("host", ""):
        return JSONResponse({"error": "Origin mismatch"}, 403)
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        return JSONResponse({"error": "JSON required"}, 415)
    raw = b""
    async for block in request.stream():
        raw += block
        if len(raw) > 4096:
            return JSONResponse({"error": "Input too long"}, 413)
    key = request.cookies.get("atlas", "")
    if not re.fullmatch("[0-9a-f]{64}", key):
        key = secrets.token_hex(32)
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError
        q = payload.get("q", "")
        if not isinstance(q, str) or len(q) > 400:
            raise ValueError
        q = q.strip()
        if request.url.path == "/ask" and not q:
            raise ValueError
    except (ValueError, UnicodeError):
        return JSONResponse({"error": "Enter a question up to 400 characters."}, 400)
    if gate.locked():
        return JSONResponse(
            {"error": "Another analysis is running. Try again shortly."}, 429
        )
    async with gate:
        if request.url.path == "/forget":
            memory.clear(key)
            data = {"cleared": True}
        elif request.url.path == "/context":
            data = {
                "history": memory.read(key),
                "tools": ROLES,
                "source": "PulseCheck"
                if os.getenv("ATLAS_PULSE_DB")
                else "Simulated data",
            }
        else:
            if os.getenv("ATLAS_PULSE_DB"):
                return JSONResponse(
                    {"error": "Use the authenticated workspace for live data."}, 403
                )
            limits = controls.Limits.server()
            meter = controls.Meter(limits, controls.price())
            token = controls.current.set(meter)
            try:
                controls.screen(q, question=True)
                async with asyncio.timeout(limits.seconds):
                    async with connect() as session:
                        data = await investigate(session, q, memory, key)
            except Exception:
                logging.warning("Lab investigation blocked: %s", meter.id)
                return JSONResponse(
                    {
                        "error": "Analysis stopped. Check the local models and tool server."
                    },
                    503,
                )
            finally:
                meter.closed = True
                controls.current.reset(token)
    resp = JSONResponse(data, headers={"Cache-Control": "no-store"})
    resp.set_cookie("atlas", key, httponly=True, samesite="strict", max_age=604800)
    return resp


app = Starlette(
    routes=[
        Route("/", index),
        Route("/data", reports),
        Route("/atlas/appearance.js", appearance),
        Route("/atlas/relief.js", relief),
        *[Route("/atlas/" + f, cover_asset) for f in ("motion.js", "motion.css", "cover.js", "entrance.js", "display.ttf", "ridge.png", "ridge.webp")],
        Route("/atlas/atlas.svg", icon),
    ]
    + [
        Route("/" + path, interact, methods=["POST"])
        for path in ("ask", "forget", "context")
    ]
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=int(os.getenv("ATLAS_PORT", "8765")),
        limit_concurrency=24,
        timeout_keep_alive=5,
    )
