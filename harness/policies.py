"""Model policies. Each returns one {"tool", "args"} action and token usage per step."""

import json, os, urllib.error, urllib.request
from harness.loop import FIXTURES, PolicyError


class ScriptedPolicy:
    """Replays a fixed action list. Used to check the pipeline, not to measure a model."""

    def __init__(self, actions):
        self.actions = list(actions)

    def next(self, prompt, tools, steps):
        if not self.actions:
            raise PolicyError("script exhausted")
        return self.actions.pop(0), {}


def fixed_fix(task_name):
    """The known-correct fix for a fixture, written as a scripted action list."""
    source = (FIXTURES / task_name / "solution.py").read_text()
    return [
        {"tool": "write_file", "args": {"path": "target.py", "content": source}},
        {"tool": "run_tests", "args": {}},
        {"tool": "finish", "args": {"summary": "Applied the fix and ran the tests."}},
    ]


class AnthropicPolicy:
    """Claude through the Messages API with native tool use. Needs ANTHROPIC_API_KEY."""

    URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, model=None, timeout=60):
        self.key = os.environ.get("ANTHROPIC_API_KEY")
        if not self.key:
            raise PolicyError("ANTHROPIC_API_KEY is not set")
        self.model = model or os.environ.get("ATLAS_MODEL", "claude-sonnet-5-5")
        self.timeout = timeout
        self.messages = []
        self.pending_id = None

    def next(self, prompt, tools, steps):
        if not self.messages:
            self.messages.append({"role": "user", "content": prompt})
        elif self.pending_id:
            last = steps[-1]
            self.messages.append({
                "role": "user",
                "content": [{
                    "type": "tool_result",
                    "tool_use_id": self.pending_id,
                    "content": json.dumps(last.get("observation", {}), default=str)[:4000],
                }],
            })
        body = json.dumps({
            "model": self.model,
            "max_tokens": 1024,
            "tools": tools,
            "tool_choice": {"type": "any"},
            "messages": self.messages,
        }).encode()
        req = urllib.request.Request(self.URL, data=body, headers={
            "content-type": "application/json",
            "x-api-key": self.key,
            "anthropic-version": "2023-06-01",
        })
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.load(resp)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise PolicyError(f"API call failed: {exc}") from exc
        self.messages.append({"role": "assistant", "content": data["content"]})
        block = next((b for b in data["content"] if b.get("type") == "tool_use"), None)
        if block is None:
            raise PolicyError("model returned no tool call")
        self.pending_id = block["id"]
        usage = data.get("usage", {})
        return (
            {"tool": block["name"], "args": block["input"]},
            {"input_tokens": usage.get("input_tokens", 0), "output_tokens": usage.get("output_tokens", 0)},
        )
