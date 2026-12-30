"""Exercise a disposable local Docker container, including an MCP investigation."""

import json, secrets, urllib.request

headers = {
    "Host": "demo.onrender.com",
    "X-Forwarded-Proto": "https",
    "Origin": "https://demo.onrender.com",
    "Content-Type": "application/json",
    "X-Atlas": "1",
}


def call(path, data=None):
    req = urllib.request.Request(
        "http://127.0.0.1:8770" + path,
        headers=headers,
        data=json.dumps(data).encode() if data else None,
    )
    return urllib.request.urlopen(req, timeout=45)


with call("/atlas/workspace/") as r:
    assert b"html" in r.read()
with call(
    "/api/auth/register",
    dict(name="test-" + secrets.token_hex(4), password=secrets.token_hex(18)),
) as r:
    cookie = r.headers["Set-Cookie"]
    assert "Secure" in cookie
    headers["Cookie"] = cookie.split(";")[0]
with call("/api/run", dict(q="What is the checkout failure rate?")) as r:
    events = [json.loads(line) for line in r]
    assert events[-1]["kind"] == "done"
    assert any(e["kind"] == "tool" for e in events)
    assert "8%" in events[-1]["value"]["result"]["answer"]
print("Hosted demo smoke test passed")
