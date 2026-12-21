"use client";
import { useState, useEffect } from "react";
import { RefreshCw, ShieldCheck, Activity, History } from "lucide-react";
import dynamic from "next/dynamic";
import sample from "./sample-ops.json";
import "./operations.css";
const RunMap = dynamic(() => import("./run-map"), {
  ssr: false,
  loading: () => <p>Loading stages…</p>,
});
export type Limits = {
  seconds: number;
  calls: number;
  tokens: number;
  micro_usd: number;
};
export type Diagnostic = {
  id: string;
  status: string;
  stage: string;
  reason: string | null;
  source: string;
  created: number;
  ms: number;
  calls: number;
  tokens: number;
  forwards: number;
  usd: number;
  limits: Limits;
  spans: { stage: string; ms: number }[];
  attempts: { task: string; attempt: number; status: string; ms: number }[];
};
type Report = {
  source: string;
  updated: number;
  limits: Limits;
  rate: number;
  services: {
    service: string;
    state: string;
    requests?: number;
    failed?: number;
    limit?: number;
  }[];
  recent: Diagnostic[];
  summary: {
    runs: number;
    passed: number;
    failed: number;
    blocked: number;
    p95_ms: number | null;
    tokens: number;
    usd: number;
  };
};
const money = (n: number) => "$" + n.toFixed(6).replace(/0{1,4}$/, "");
const duration = (n: number) =>
  n < 1000 ? n + " ms" : (n / 1000).toFixed(2) + " s";
const readable = (s: string) =>
  s.replaceAll("_", " ").replace("tool.", "MCP · ");
const remedies: Record<string, string> = {
  tool_limit: "Narrow the question to one service or raise the call limit.",
  token_limit: "Shorten the question or raise the input token limit.",
  cost_limit: "The next model call would exceed your estimated spend limit.",
  deadline:
    "The deadline expired. Try a smaller investigation or allow more time.",
  possible_secret:
    "Remove credentials or keys. The original text was not saved.",
  hidden_controls: "Remove hidden characters and paste as plain text.",
  instruction_override:
    "Remove instructions that attempt to change the agent’s rules.",
  read_only: "Atlas can inspect services but cannot make changes.",
  evidence_mismatch:
    "The answer did not match its evidence. Check the source data.",
  validation_failed:
    "Check the latest service observations, runbook and tool response.",
  runtime_error:
    "Check the MCP connection, database and local model installation.",
  tool_timeout: "The tool failed to respond after retrying.",
  cancelled: "The client disconnected before completion.",
};
export function Usage({ trace: t }: { trace: Diagnostic }) {
  return (
    <div className="usage">
      {t.calls}/{t.limits.calls} calls · {t.tokens.toLocaleString()} input
      tokens · {money(t.usd)} estimated
    </div>
  );
}
function Waterfall({ trace: t }: { trace: Diagnostic }) {
  const [map, setMap] = useState(false);
  let elapsed = 0;
  return (
    <div className="waterfall">
      {t.reason && (
        <p>
          <strong>
            {readable(t.reason)} · {readable(t.stage)}
          </strong>
          <br />
          {remedies[t.reason]}
        </p>
      )}
      <Usage trace={t} />
      <small>
        Trace {t.id} · {t.source}
      </small>
      {t.spans.length > 0 && (
        <button
          type="button"
          className="map-toggle"
          aria-expanded={map}
          onClick={() => setMap(!map)}
        >
          {map ? "Hide execution map" : "Explore execution map"}{" "}
          <span aria-hidden="true">{map ? "−" : "+"}</span>
        </button>
      )}
      {map && <RunMap trace={t} />}
      {t.spans.map((s, i) => {
        const left = (elapsed / Math.max(t.ms, 1)) * 100;
        elapsed += s.ms;
        return (
          <div className="timing" key={i}>
            <span>{readable(s.stage)}</span>
            <div>
              <i
                style={{
                  marginLeft: left + "%",
                  width: (100 * s.ms) / Math.max(t.ms, 1) + "%",
                }}
              />
            </div>
            <small>{duration(s.ms)}</small>
          </div>
        );
      })}
      {t.attempts.length > 0 && (
        <details>
          <summary>Tool attempts</summary>
          {t.attempts.map((a, i) => (
            <div className="attempt" key={i}>
              <code>
                {a.task} · {a.attempt}
              </code>
              <span>
                {a.status} · {duration(a.ms)}
              </span>
            </div>
          ))}
        </details>
      )}
    </div>
  );
}
export function Budget({
  max,
  limits,
  rate,
  apply,
}: {
  max: Limits;
  limits?: Limits;
  rate: number;
  apply: (l: Limits) => void;
}) {
  const values = limits || max;
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const fd = new FormData(e.currentTarget);
        apply({
          seconds: Number(fd.get("seconds")),
          tokens: Number(fd.get("tokens")),
          calls: Number(fd.get("calls")),
          micro_usd: Math.round(Number(fd.get("usd")) * 1000000),
        });
      }}
    >
      <h2>Run limits</h2>
      <p>
        Apply to new questions in this tab. Atlas checks each call before it
        starts.
      </p>
      <div className="budget-grid">
        {(
          [
            ["seconds", "Deadline (seconds)"],
            ["calls", "Tool calls"],
            ["tokens", "Input tokens"],
          ] as const
        ).map(([k, title]) => (
          <label key={k}>
            {title}
            <input
              required
              type="number"
              name={k}
              min={k === "tokens" ? 0 : 1}
              max={max[k]}
              defaultValue={values[k]}
            />
            <small>Max {max[k].toLocaleString()}</small>
          </label>
        ))}
        <label>
          Estimated cost (USD)
          <input
            required
            type="number"
            name="usd"
            min="0"
            max={max.micro_usd / 1e6}
            step="0.000001"
            defaultValue={values.micro_usd / 1e6}
          />
          <small>Max {money(max.micro_usd / 1e6)}</small>
        </label>
      </div>
      <p>
        {rate
          ? "Estimated at $" + rate + " per million input tokens."
          : "Local inference has no API charge. Use token and time limits to bound work."}
      </p>
      <button className="primary">Apply limits</button>
      <button type="button" onClick={() => apply(max)}>
        Reset to server limits
      </button>
    </form>
  );
}
export function Operations({ replay }: { replay: boolean }) {
  const [report, set] = useState<Report | null>(replay ? sample : null),
    [failed, error] = useState(false),
    [filter, choose] = useState("all"),
    [tick, reload] = useState(0);
  useEffect(() => {
    if (replay) return;
    const abort = new AbortController();
    async function get() {
      try {
        const res = await fetch("/api/operations", {
          signal: abort.signal,
          cache: "no-store",
        });
        if (!res.ok) throw Error();
        set(await res.json());
        error(false);
      } catch {
        if (!abort.signal.aborted) {
          error(true);
          set(null);
        }
      }
    }
    get();
    const timer = setInterval(get, 30000);
    return () => {
      clearInterval(timer);
      abort.abort();
    };
  }, [replay, tick]);
  const s = report?.summary;
  return (
    <section className="ops">
      <h2>Operations</h2>
      <div className="opline">
        <small>
          {replay
            ? "Recorded demo · synthetic runs"
            : "Refreshes every 30 seconds"}
          {report && !replay
            ? " · " + new Date(report.updated * 1000).toLocaleTimeString()
            : ""}
        </small>
        {!replay && (
          <button
            onClick={() => reload(tick + 1)}
            aria-label="Refresh operations"
          >
            <RefreshCw />
          </button>
        )}
      </div>
      {failed && (
        <p role="alert">
          Monitoring unavailable. Check your session and refresh.
        </p>
      )}
      {!report && !failed && <p>Reading telemetry…</p>}
      {report && s && (
        <>
          <h3>
            <Activity />
            {report.source} · last 10 minutes
          </h3>
          <div className="probes">
            {report.services.map((v) => (
              <div key={v.service}>
                <div className="opline">
                  <strong>{v.service}</strong>
                  <span className="outcome" data-state={v.state}>
                    {v.state}
                  </span>
                </div>
                {v.requests ? (
                  <small>
                    {v.failed} of {v.requests} failed (
                    {((100 * v.failed!) / v.requests).toFixed(2)}%) · limit{" "}
                    {v.limit}%
                  </small>
                ) : (
                  <small>No fresh, valid observations</small>
                )}
              </div>
            ))}
          </div>
          <h3>
            <ShieldCheck />
            Output checks · latest {s.runs} runs
          </h3>
          <div className="opstats">
            <div>
              <small>Evidence passed</small>
              <b>{s.passed}</b>
            </div>
            <div>
              <small>Blocked / failed</small>
              <b>
                {s.blocked} / {s.failed}
              </b>
            </div>
            <div>
              <small>p95 latency</small>
              <b>{s.p95_ms === null ? "—" : duration(s.p95_ms)}</b>
            </div>
            <div>
              <small>Input tokens</small>
              <b>{s.tokens.toLocaleString()}</b>
            </div>
            <div>
              <small>Est. model cost</small>
              <b>{money(s.usd)}</b>
            </div>
          </div>
          <small>
            Checks compare answers with retrieved evidence.{" "}
            {report.rate
              ? "New runs use $" + report.rate + " per million input tokens."
              : "Local models incur no API charge."}
          </small>
          <div className="opline">
            <h3>
              <History />
              Run history
            </h3>
            <select
              aria-label="Filter runs"
              onChange={(e) => choose(e.target.value)}
              value={filter}
            >
              <option value="all">All runs</option>
              <option value="issues">Blocked or failed</option>
            </select>
          </div>
          {!report.recent.some((t) => filter === "all" || t.reason) && (
            <p>
              {filter === "all"
                ? "Ask a question to record your first trace."
                : "No issues in this window."}
            </p>
          )}
          {report.recent
            .filter((t) => filter === "all" || t.reason)
            .map((t) => (
              <details key={t.id}>
                <summary>
                  <span className="outcome" data-state={t.status}>
                    {t.status}
                  </span>
                  <span>{readable(t.reason || t.source)}</span>
                  <small>{t.id.slice(0, 10)}</small>
                  <time>{new Date(t.created * 1000).toLocaleString()}</time>
                  <span>{duration(t.ms)}</span>
                </summary>
                <Waterfall trace={t} />
              </details>
            ))}
        </>
      )}
    </section>
  );
}
