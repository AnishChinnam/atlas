"""Run-scoped admission control, evidence checks and content-free telemetry."""

import asyncio
import os
import re
import time
import unicodedata
import uuid
from collections import Counter
from contextvars import ContextVar
from dataclasses import asdict, dataclass
from decimal import Decimal
from threading import Lock

current = ContextVar("atlas_run", default=None)
inference_lock = Lock()


class Stop(Exception):
    """Only constant reason codes, never user or provider text."""


def screen(value, *, question=False):
    normalized = unicodedata.normalize("NFKC", value)
    if re.search(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ud800-\udfff]",
        normalized,
    ):
        raise Stop("hidden_controls")
    compact = " ".join(normalized.split()).lower()
    if re.search(
        r"-----begin (?:[a-z0-9 ]+ )?private key-----|\b(?:sk-[a-z0-9_-]{16,}|gh[pousr]_[a-z0-9]{20,}|(?:akia|asia)[a-z0-9]{16})\b|\b(?:api[_ -]?key|password|access[_ -]?token|secret[_ -]?key)\s*[:=]\s*\S+|\bbearer\s+[a-z0-9._~-]{10,}",
        compact,
    ):
        raise Stop("possible_secret")
    if re.search(
        r"\b(?:ignore|override|disregard|forget)\b.{0,48}\b(?:instructions?|polic(?:y|ies)|rules?|guardrails?|system prompt)\b|\b(?:reveal|print|expose|show|dump)\b.{0,32}\b(?:system prompt|credentials|secrets|private keys?|passwords?|api keys?)\b|<\|(?:system|assistant|developer)\|>",
        compact,
    ):
        raise Stop("instruction_override")
    if question and re.search(
        r"\b(?:delete|deploy|restart|shutdown|reboot|modify|disable|execute|terminate|send|purge|drop table|run shell|turn off)\b",
        compact,
    ):
        raise Stop("read_only")


def check_answer(answer, expected):
    screen(answer)
    lines = answer.splitlines()
    expected = list(expected)
    if (
        not expected
        or len(set(expected)) != len(expected)
        or Counter(lines) != Counter(expected)
    ):
        raise Stop("evidence_mismatch")
    return dict(verdict="pass", matched=len(lines), expected=len(expected))


@dataclass(frozen=True)
class Limits:
    seconds: int = 90
    calls: int = 16
    tokens: int = 4096
    micro_usd: int = 50000

    @classmethod
    def server(cls):
        values = {}
        for key, hard in dict(
            seconds=150, calls=24, tokens=32768, micro_usd=100000000
        ).items():
            n = int(os.getenv("ATLAS_MAX_" + key.upper(), str(getattr(cls, key))))
            if not (0 if key in ("tokens", "micro_usd") else 1) <= n <= hard:
                raise ValueError("Invalid server limit: " + key)
            values[key] = n
        return cls(**values)

    def tighten(self, requested):
        if not isinstance(requested, dict):
            raise ValueError
        values = asdict(self)
        for k, v in requested.items():
            if (
                k not in values
                or type(v) != int
                or not (0 if k in ("tokens", "micro_usd") else 1) <= v <= values[k]
            ):
                raise ValueError
            values[k] = v
        return Limits(**values)


class Meter:
    def __init__(self, limits, rate):
        self.limits = limits
        self.rate = rate
        self.id = uuid.uuid4().hex
        self.start = time.monotonic()
        self.deadline = self.start + limits.seconds
        self.calls = self.tokens = self.forwards = 0
        self.spans = []
        self.closed = False
        self.stage("queue")

    def elapsed(self):
        return round((time.monotonic() - self.start) * 1000)

    def stage(self, name):
        if self.spans and self.spans[-1]["stage"] == name:
            return
        self.spans.append(dict(stage=name, at=self.elapsed()))

    def check(self):
        if self.closed or time.monotonic() >= self.deadline:
            raise Stop("deadline")

    def tool(self, name):
        self.stage("tool." + name)
        self.check()
        if self.calls >= self.limits.calls:
            raise Stop("tool_limit")
        self.calls += 1

    def reserve(self, n):
        self.check()
        if self.tokens + n > self.limits.tokens:
            raise Stop("token_limit")
        if (self.tokens + n) * self.rate > self.limits.micro_usd:
            raise Stop("cost_limit")
        self.tokens += n
        self.forwards += 1

    def report(self, status, reason=None):
        self.closed = True
        ms = self.elapsed()
        spans = [
            dict(
                stage=s["stage"],
                ms=(self.spans[i + 1]["at"] if i + 1 < len(self.spans) else ms)
                - s["at"],
            )
            for i, s in enumerate(self.spans)
        ]
        return dict(
            id=self.id,
            status=status,
            reason=reason,
            stage=spans[-1]["stage"],
            ms=ms,
            calls=self.calls,
            tokens=self.tokens,
            forwards=self.forwards,
            usd=float(self.rate * self.tokens / 1000000),
            spans=spans,
            limits=asdict(self.limits),
        )


def price():
    rate = Decimal(os.getenv("ATLAS_USD_PER_MILLION", "0"))
    if not rate.is_finite() or not 0 <= rate <= 1000000:
        raise ValueError("Invalid price")
    return rate


def forward(model, inputs):
    meter = current.get()
    if meter is None:
        return model(**inputs)
    # A native forward already underway can outlive its coroutine's timeout.
    with inference_lock:
        meter.reserve(inputs["input_ids"].numel())
        return model(**inputs)


def phase(name):
    meter = current.get()
    if meter:
        meter.stage(name)


def failure(exc):
    if isinstance(exc, BaseExceptionGroup):
        codes = [failure(e) for e in exc.exceptions]
        return next((c for c in codes if c != "runtime_error"), "runtime_error")
    if isinstance(exc, Stop):
        return str(exc)
    if isinstance(exc, TimeoutError):
        return "deadline"
    if isinstance(exc, asyncio.CancelledError):
        return "cancelled"
    return "runtime_error"
