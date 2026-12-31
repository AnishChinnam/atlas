"use client";
import {useVoice} from "./voice";
import { createElement, useState, useEffect, useRef, FormEvent } from "react";
import {
  Mountain,
  Plus,
  Library,
  ChartNoAxesCombined,
  ChevronRight,
  Menu,
  X,
  ArrowUp,
  FileText,
  Trash2,
  Upload,
  LogOut,
  Network,
  Check,
  LoaderCircle,
  Activity,
  SlidersHorizontal,
  ArrowUpRight,
  Paperclip,
  History,
  ArrowLeft,
} from "lucide-react";
import {
  Budget,
  Operations,
  Usage,
  type Diagnostic,
  type Limits,
} from "./operations";
import saved from "./replays.json";

type Item = { id: string; name?: string; title?: string };
type State = {
  limits?: Limits;
  rate?: number;
  user: string | null;
  models: boolean;
  source: string;
  threads: Item[];
  files: Item[];
};
type Tool = {
  task: string;
  worker: string;
  function: string;
  status: string;
  ms?: number;
  result?: unknown;
  arguments?: unknown;
  attempt: number;
};
type Step = { id: string; worker: string; needs: string[] };
type Run = {
  trace?: Diagnostic;
  evaluation?: { matched?: number; verdict: string };
  question: string;
  answer: string;
  events: Tool[];
  plan: Step[];
  gateway?: {model:string;status:string;ms:number;tokens?:number;reserved_microusd?:number}[];
  rounds: unknown[];
  source: string;
  status: string;
  ms?: number;
};
const replay = process.env.NEXT_PUBLIC_REPLAY === "1";
const examples = saved as Run[];
const start: State = {
  user: null,
  models: false,
  source: "Simulated metrics",
  threads: [],
  files: [],
};
const repo = "https://github.com/AnishChinnam/atlas";
async function request(path: string, body?: object, method?: string) {
  const file = body instanceof File;
  const r = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: {
      "X-Atlas": "1",
      ...(file
        ? { "X-Filename": encodeURIComponent(body.name) }
        : { "Content-Type": "application/json" }),
    },
    body: file ? body : body ? JSON.stringify(body) : undefined,
  });
  if (r.status === 401 && !path.startsWith("auth/")) window.location.reload();
  if (!r.ok)
    throw Error(
      (await r.json().catch(() => null))?.detail || "Could not reach Atlas.",
    );
  return r;
}
const blank: Run = {
  question: "",
  answer: "",
  events: [],
  rounds: [],
  plan: [],
  source: "",
  status: "",
};
function Evidence({ run }: { run: Run }) {
  const measures = run.events
    .filter((e) => e.function === "assess" && e.status === "ok")
    .map((e) => {
      const { limit } = e.arguments as { limit: number };
      const service = e.task.split(".")[0];
      const rate = run.events.find(
        (a) => a.task === service + ".rate" && a.status === "ok",
      )?.result as { percent: number } | undefined;
      return {
        service,
        rate: rate?.percent ?? 0,
        limit,
        alert: (e.result as { escalate: boolean }).escalate,
      };
    });
  const range =
    Math.max(10, ...measures.flatMap((m) => [m.rate, m.limit])) * 1.1;
  return (
    <>
      {measures.length > 0 && (
        <div className="metrics">
          {measures.map((m) => (
            <div key={m.service} className={m.alert ? "breach" : ""}>
              <div>
                <strong>{m.service}</strong>
                <span>{m.alert ? "Escalate" : "Within policy"}</span>
              </div>
              <div className="bar">
                <i style={{ width: (m.rate / range) * 100 + "%" }} />
                <b style={{ left: (m.limit / range) * 100 + "%" }} />
              </div>
              <div>
                <span>{m.rate}% failed</span>
                <small>Limit {m.limit}%</small>
              </div>
            </div>
          ))}
        </div>
      )}
      {run.answer.split("\n").map((line, k) => {
        const match = line.match(/^(.*) \[([^\]]+)\]$/);
        return (
          <p key={k}>
            {match ? match[1] : line}
            {match && <small className="citation">{match[2]}</small>}
          </p>
        );
      })}
    </>
  );
}
function Trace({ run }: { run: Run }) {
  return (
    <section className="trace">
      <div className="flex items-center gap-2">
        <Network size={17} />
        <strong>Execution trace</strong>
        <small className="ml-auto">
          {run.events.length} {run.events.length === 1 ? "call" : "calls"}
        </small>
      </div>
      {run.gateway?.map((g,i)=><div key={i}><strong>{g.model}</strong> · {g.status} · {g.ms} ms · {g.tokens??"—"} tokens · ${((g.reserved_microusd||0)/1e6).toFixed(6)} reserved</div>)}
      {run.plan.length > 0 && (
        <details>
          <summary>Plan · {run.plan.length} tasks</summary>
          {run.plan.map((s) => (
            <p key={s.id}>
              {s.id} {s.needs.length ? "← " + s.needs.join(", ") : "· ready"}
            </p>
          ))}
        </details>
      )}
      {run.events.map((e, i) => (
        <details key={i}>
          <summary>
            <meter style={{width:"min(12vw,70px)"}} aria-label="Relative tool duration" value={e.ms||0} max={Math.max(1,...run.events.map(t=>t.ms||0))}/> {e.status === "running" ? (
              <LoaderCircle className="spin" />
            ) : e.status === "ok" ? (
              <Check />
            ) : (
              <X />
            )}
            <span>
              {e.worker}
              <small>{e.task}</small>
            </span>
            <small className="ml-auto">
              {e.ms === undefined ? e.status : e.ms + " ms"}
            </small>
          </summary>
          <pre>
            {JSON.stringify(
              { arguments: e.arguments, result: e.result },
              null,
              2,
            )}
          </pre>
        </details>
      ))}
      {run.rounds.length > 0 && (
        <details>
          <summary>
            Evidence review · {run.rounds.length} pass
            {run.rounds.length > 1 ? "es" : ""}
          </summary>
          <pre>{JSON.stringify(run.rounds, null, 2)}</pre>
        </details>
      )}
    </section>
  );
}
export default function Home() {
  const [state, set] = useState(start),
    [q, ask] = useState(""),
    [tid, select] = useState(""),
    [runs, show] = useState<Run[]>([]),
    [current, live] = useState<Run | null>(null),
    [menu, open] = useState(false),
    [modal, popup] = useState(""),
    [library, scope] = useState(false),
    [error, warn] = useState(""),
    [busy, lock] = useState(false),
    [phase, label] = useState(""),
    [ready, boot] = useState(replay);
  const entry = useRef<HTMLTextAreaElement>(null),
    bottom = useRef<HTMLDivElement>(null),
    dialog = useRef<HTMLDialogElement>(null);
  const [limits, setLimits] = useState<Limits>();
  const active = runs.length > 0 || !!current;
  const returnKey = "atlas:lab-return";
  function rememberWorkspace(e: React.MouseEvent<HTMLAnchorElement>) {
    if (e.metaKey || e.ctrlKey || e.altKey || e.shiftKey || e.button !== 0)
      return;
    open(false);
    try {
      sessionStorage.setItem(
        returnKey,
        JSON.stringify({
          user: state.user,
          tid,
          q,
          library,
          recording: replay ? examples.indexOf(runs[0]) : -1,
          expires: Date.now() + 3600000,
        }),
      );
    } catch {
      /* Back navigation still works with storage disabled. */
    }
  }
  async function refresh() {
    const data: State = await (await request("state")).json();
    set(data);
    boot(true);
    return data;
  }
  useEffect(() => {
    const clearReturn = () => {
      try {
        sessionStorage.removeItem(returnKey);
      } catch {}
    };
    const restored = (event: PageTransitionEvent) => {
      if (event.persisted) clearReturn();
    };
    window.addEventListener("pageshow", restored);
    let cancelled = false;
    async function restore() {
      const data = replay ? start : await refresh();
      if (cancelled) return;
      let saved;
      try {
        saved = JSON.parse(sessionStorage.getItem(returnKey) || "null");
      } catch {
        return;
      }
      clearReturn();
      if (!saved || saved.user !== data.user || saved.expires < Date.now())
        return;
      if (replay) {
        if (examples[saved.recording]) show([examples[saved.recording]]);
        return;
      }
      ask(saved.q);
      scope(saved.library && data.files.length > 0);
      if (data.threads.some((t) => t.id === saved.tid)) {
        lock(true);
        try {
          const list = await (await request("threads/" + saved.tid)).json();
          if (!cancelled) {
            select(saved.tid);
            show(list);
          }
        } catch {
          warn("Could not reopen the previous conversation.");
        } finally {
          lock(false);
        }
      }
    }
    restore().catch(() =>
      warn("Workspace unavailable. Restart the Atlas server."),
    );
    return () => {
      cancelled = true;
      window.removeEventListener("pageshow", restored);
    };
  }, []);
  useEffect(() => {
    if (modal) dialog.current?.showModal();
    else dialog.current?.close();
  }, [modal]);
  useEffect(() => {
    const last = bottom.current?.previousElementSibling;
    if (current) bottom.current?.scrollIntoView({ block: "nearest" });
    else last?.scrollIntoView({ block: "start" });
  }, [current?.events.length, runs.length, tid]);
  function clear() {
    voice.stop();
    select("");
    show([]);
    scope(false);
    ask("");
    open(false);
    warn("");
  }
  function panel(s: string) {
    warn("");
    open(false);
    popup(s);
  }
  async function handle(fn: () => Promise<void>) {
    if (busy) return;
    warn("");
    lock(true);
    try {
      await fn();
    } catch (e) {
      warn(e instanceof Error ? e.message : "Please try again.");
    } finally {
      lock(false);
    }
  }
  async function sign(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    await handle(async () => {
      await request("auth/" + modal, data);
      await refresh();
      popup("");
    });
  }
  const voice = useVoice(busy, q=>investigate(q,true), replay?examples.map(e=>e.question):[], runs.at(-1)?.answer||"", [state.user,library,modal].join("/"));
  function investigate(question: string, aloud=false) {
    if(!aloud)voice.stop();
    const voiceId=voice.epoch.current;
    let spokenAnswer="";
    if (!question.trim() || busy) return;
    if (!state.user && !replay) {
      ask(question);
      panel("register");
      return;
    }
    handle(async () => {
      open(false);
      label("Preparing investigation");
      let draft = { ...blank, question };
      live(draft);
      try {
        if (replay) {
          const result = examples.find((r) => r.question === question);
          if (!result) throw Error("Select a recorded question below.");
          show([]);
          label("Replaying saved tool calls");
          for (let i = 1; i <= result.events.length; i++) {
            await new Promise((r) => setTimeout(r, 180));
            live({
              ...draft,
              plan: result.plan,
              events: result.events.slice(0, i),
            });
          }
          spokenAnswer=result.answer;
          show([result]);
          return;
        }
        const response = await request("run", {
          q: question,
          thread: tid,
          limits,
          library,
        });
        const reader = response
          .body!.pipeThrough(new TextDecoderStream())
          .getReader();
        let buffer = "";
        for (;;) {
          const { value, done } = await reader.read();
          if (done)
            throw Error(
              "Connection interrupted. Reopen the conversation to check the result.",
            );
          buffer += value;
          const records = buffer.split("\n");
          buffer = records.pop()!;
          for (const record of records) {
            const { kind, value: v } = JSON.parse(record);
            if (kind === "phase") label(v);
            if (kind === "started" && v.task === "catalog")
              label("Discovering services");
            if (kind === "tool" && v.task === "catalog")
              label("Planning investigation");
            if (kind === "plan") {
              draft = { ...draft, plan: v };
              label("Executing plan");
            }
            if (kind === "started")
              draft = { ...draft, events: [...draft.events, v] };
            if (kind === "tool")
              draft = {
                ...draft,
                events: draft.events.map((e) =>
                  e.task === v.task && e.attempt === v.attempt ? v : e,
                ),
              };
            if (kind === "review")
              label(library ? "Ranking passages" : "Reviewing evidence");
            if (kind === "error") throw Error(v);
            if (kind === "done") {
              live(null);
              spokenAnswer=v.result.answer;
              select(v.thread);
              show((prev) => [...prev, v.result]);
              ask("");
              await refresh();
              return;
            }
            live(draft);
          }
        }
      } finally {
        live(null);
      }
     }).finally(()=>{
      if(aloud && voice.epoch.current===voiceId) voice.finish(spokenAnswer);
    });
  }
  async function remove(kind: string, id: string) {
    if (
      !confirm(
        kind === "files"
          ? "Delete this file? Saved answers retain any quoted passages."
          : "Delete this conversation and all of its answers?",
      )
    )
      return;
    await handle(async () => {
      await request(kind + "/" + id, undefined, "DELETE");
      if (tid === id) clear();
      if (kind === "files" && state.files.length === 1) scope(false);
      await refresh();
    });
  }
  const notice = error && (
    <div role="alert">
      {error}
      {error.includes("Trace ") && (
        <button onClick={() => panel("operations")}>
          Inspect failure <ArrowUpRight />
        </button>
      )}
    </div>
  );
  const prompts = (
    <div className="prompts">
      {examples.map((r, i) => (
        <button
          disabled={busy}
          key={i}
          onClick={() => {
            scope(false);
            investigate(r.question);
          }}
        >
          <span>{r.question}</span>
          <ArrowUpRight size={17} />
        </button>
      ))}
    </div>
  );
  const composer = replay ? (
    prompts
  ) : (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault();
        investigate(q);
      }}
    >
      <textarea
        ref={entry}
        maxLength={400}
        aria-label="Question"
        value={q}
        disabled={busy}
        placeholder={
          library
            ? "Search your uploaded documents…"
            : "Ask about checkout or search…"
        }
        onChange={(e) => ask(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            investigate(q);
          }
        }}
      />
      <div className="flex items-center gap-2">
        <button
          aria-label="Upload document"
          type="button"
          disabled={busy}
          onClick={() => panel(state.user ? "library" : "register")}
        >
          <Paperclip size={18} />
        </button>
        <select
          aria-label="Evidence source"
          disabled={busy}
          value={library ? "library" : "incident"}
          onChange={(e) => {
            if (e.target.value === "library" && !state.files.length)
              panel(state.user ? "library" : "register");
            else scope(e.target.value === "library");
          }}
        >
          <option value="incident">{state.source}</option>
          <option value="library">Private library</option>
        </select>
        <button
          className="limits ml-auto"
          type="button"
          aria-label="Run limits"
          disabled={!state.limits || busy}
          onClick={() => panel("limits")}
          title="Run limits"
        >
          <SlidersHorizontal />
          {limits ? <span>{limits.calls} calls</span> : <span>Limits</span>}
        </button>
        <button
          className="send"
          disabled={!q.trim() || busy || !ready}
          aria-label="Send question"
        >
          {busy ? <LoaderCircle className="spin" /> : <ArrowUp />}
        </button>
      </div>
    </form>
  );
  return (
    <>
    {createElement("project-cover", {workspace:"",target:".shell"})}
    <div className="shell">
      {menu && (
        <button
          className="veil"
          aria-label="Close menu"
          onClick={() => open(false)}
        />
      )}
      <aside className={menu ? "shown" : ""}>
        <div className="brand">
          <button className="atlas-home" data-atlas-home="" aria-label="Atlas title screen" onClick={() => open(false)}>
            <Mountain size={30} strokeWidth={1.6} />
            Atlas
          </button>
          <button className="mobile ml-auto" onClick={() => open(false)}>
            <X />
          </button>
        </div>
        <button className="primary" disabled={busy} onClick={clear}>
          <Plus />
          New investigation
        </button>
        {!replay && (
          <button
            disabled={busy}
            onClick={() => panel(state.user ? "library" : "register")}
          >
            <Library />
            Library <small className="ml-auto">{state.files.length}</small>
          </button>
        )}
        <button
          disabled={busy}
          onClick={() => panel(replay || state.user ? "operations" : "login")}
        >
          <Activity />
          Operations
        </button>
        <a onClick={rememberWorkspace} href={replay ? "/atlas/" : "/lab"}>
          <ChartNoAxesCombined />
          Evaluation lab <ArrowUpRight className="ml-auto" />
        </a>
        <a
          href={repo + "/blob/main/docs/study.md"}
          target="_blank"
          rel="noreferrer"
        >
          <FileText />
          Research report <ArrowUpRight className="ml-auto" />
        </a>
        <div className="history">
          <h3>
            <History size={15} />
            {replay ? "Recorded cases" : "Recent investigations"}
          </h3>
          {replay
            ? examples.map((r) => (
                <button
                  key={r.question}
                  disabled={busy}
                  onClick={() => investigate(r.question)}
                >
                  {r.question}
                </button>
              ))
            : state.threads.map((t) => (
                <div key={t.id} className={t.id === tid ? "selected" : ""}>
                  <button
                    disabled={busy}
                    onClick={() =>
                      handle(async () => {
                        const list = await (
                          await request("threads/" + t.id)
                        ).json();
                        show(list);
                        voice.stop();
                        select(t.id);
                        ask("");
                        scope(
                          list.at(-1)?.source === "Private library" &&
                            state.files.length > 0,
                        );
                        open(false);
                      })
                    }
                  >
                    <span className="truncate">{t.title}</span>
                  </button>
                  <button
                    disabled={busy}
                    aria-label={"Delete " + t.title}
                    onClick={() => remove("threads", t.id)}
                  >
                    <Trash2 />
                  </button>
                </div>
              ))}
          {!replay && !state.threads.length && (
            <small>
              {state.user
                ? "Your saved conversations will appear here."
                : "Sign in to save and revisit a conversation."}
            </small>
          )}
        </div>
        <footer>
          {replay ? (
            <a href="https://atlas-bhanuac.onrender.com/atlas/workspace/">
              Open live Atlas <ArrowUpRight />
            </a>
          ) : state.user ? (
            <>
              <span className="truncate">{state.user}</span>
              <button
                disabled={busy}
                aria-label="Sign out"
                onClick={() =>
                  handle(async () => {
                    await request("auth/logout", {});
                    clear();
                    set(start);
                  })
                }
              >
                <LogOut />
              </button>
            </>
          ) : (
            <button disabled={!ready} onClick={() => panel("login")}>
              Sign in <ChevronRight />
            </button>
          )}
        </footer>
      </aside>
      <main>
        <header>
          <button
            className="mobile"
            aria-label="Open menu"
            onClick={() => open(true)}
          >
            <Menu />
          </button>
          <span>Workspace</span>
          <ChevronRight size={15} />
          <strong className="truncate">
            {active ? "Investigation" : "Overview"}
          </strong>
          <div className="runtime ml-auto">
            {replay
              ? "Recorded demo"
              : !ready
                ? "Connecting"
                : state.models
                  ? "Local models"
                  : "Rules mode"}
          </div>
          {createElement("atlas-appearance")}
          {!replay && !state.user && (
            <button
              className="account"
              disabled={!ready}
              onClick={() => panel("register")}
            >
              Create account
            </button>
          )}
        </header>
        {!active ? (
          <div className="welcome">
            <div className="landscape">
              {createElement("atlas-relief", {"aria-hidden":true})}
              <div>
                <h1>Trace the incident.</h1>
                <p>
                  {replay
                    ? "Explore a recorded Atlas investigation, one tool call at a time."
                    : "Compare service health, check escalation rules or find recovery steps."}
                </p>
                <button className="descend" onClick={() => {
                  const first=document.querySelector<HTMLElement>(".starter textarea, .starter .prompts button, .starter button");
                  first?.focus({preventScroll:true});
                  first?.scrollIntoView({block:"center"});
                }}>{replay ? "Browse cases" : "Start investigating"} ↓</button>
              </div>
            </div>
            <div className="starter">
              {(replay||state.user)&&voice.ui}
              {!replay && composer}
              {!modal && notice}
              <h2>
                {replay
                  ? "Choose a recorded investigation"
                  : library
                    ? "Private library"
                    : "Start with a question"}
              </h2>
              {library ? (
                <p>
                  Atlas searches your uploaded passages and cites each match.{" "}
                  <button onClick={() => panel("library")}>Manage files</button>
                </p>
              ) : (
                prompts
              )}
              <p className="note">
                {replay
                  ? "Recorded with simulated metrics. Open live Atlas to ask your own questions using sample data."
                  : library
                    ? "Uploaded text stays on your Atlas server."
                    : "Expand the execution trace to inspect the MCP tools and evidence behind each answer."}
              </p>
            </div>
          </div>
        ) : (
          <div className="conversation">
            <section className="scroll">
              <div className="reading">
                <button disabled={busy} onClick={clear}>
                  <ArrowLeft /> Overview
                </button>
                {[...runs, ...(current ? [current] : [])].map((r, i) => (
                  <article key={i}>
                    <h2>{r.question}</h2>
                    {r.answer ? (
                      <>
                        <div className="meta">
                          <Mountain />
                          {r.source} · {r.status}
                          {r.ms != null
                            ? " · " + (r.ms / 1000).toFixed(1) + " s"
                            : ""}
                        </div>
                        {r.trace && (
                          <>
                            <Usage trace={r.trace} />
                            {r.evaluation?.verdict === "pass" && (
                              <small>
                                Evidence check passed · {r.evaluation.matched}{" "}
                                matched
                              </small>
                            )}
                          </>
                        )}
                        <Evidence run={r} />
                      </>
                    ) : (
                      <div className="meta" role="status">
                        <LoaderCircle className="spin" />
                        {phase}
                      </div>
                    )}
                    {r.events.length > 0 &&
                      (r.answer ? (
                        <details className="audit">
                          <summary>
                            <Network />
                            Inspect execution · {r.events.length} calls
                          </summary>
                          <Trace run={r} />
                        </details>
                      ) : (
                        <Trace run={r} />
                      ))}
                  </article>
                ))}
                <div ref={bottom} />
              </div>
            </section>
            <div className="dock">
              {voice.ui}
              {!modal && notice}
              {composer}
            </div>
          </div>
        )}
      </main>
      <dialog
        aria-label={modal || "Atlas"}
        className={modal === "operations" ? "operations-window" : ""}
        ref={dialog}
        onCancel={() => popup("")}
      >
        <button className="close" aria-label="Close" onClick={() => popup("")}>
          <X />
        </button>
        {modal === "operations" ? (
          <Operations replay={replay} />
        ) : modal === "limits" && state.limits ? (
          <Budget
            max={state.limits}
            limits={limits}
            rate={state.rate || 0}
            apply={(l) => {
              setLimits(l);
              popup("");
            }}
          />
        ) : modal === "library" ? (
          <>
            <h2>Private library</h2>
            <p>
              Upload UTF-8 text or Markdown. Up to 20 files, 256 KB each.
              Deleting a file leaves saved excerpts in your conversations.
            </p>
            <label className="upload">
              <Upload /> Choose a file
              <input
                type="file"
                disabled={busy}
                accept=".txt,.md"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (file)
                    handle(async () => {
                      await request("files", file);
                      await refresh();
                      scope(true);
                    });
                }}
              />
            </label>
            {state.files.map((f) => (
              <div className="file" key={f.id}>
                <FileText />
                <span className="truncate">{f.name}</span>
                <button
                  className="ml-auto"
                  disabled={busy}
                  aria-label={"Remove " + f.name}
                  onClick={() => remove("files", f.id)}
                >
                  <Trash2 />
                </button>
              </div>
            ))}
            <button
              className="primary"
              disabled={!state.files.length || busy}
              onClick={() => {
                scope(true);
                popup("");
                entry.current?.focus();
              }}
            >
              Search library <ChevronRight />
            </button>
          </>
        ) : (
          <form onSubmit={sign}>
            <h2>{modal === "login" ? "Welcome back" : "Create an account"}</h2>
            <p>Use a unique password. Demo accounts and files are temporary. Use sample data only.</p>
            <label>
              Username
              <input
                name="name"
                autoComplete="username"
                required
                pattern="[A-Za-z0-9_.\-]{3,40}"
                placeholder="Letters, numbers, dots, _ or -"
              />
            </label>
            <label>
              Password
              <input
                type="password"
                name="password"
                required
                minLength={10}
                maxLength={128}
                autoComplete={
                  modal === "login" ? "current-password" : "new-password"
                }
                placeholder="At least 10 characters"
              />
            </label>
            <button className="primary" disabled={busy}>
              {modal === "login" ? "Sign in" : "Create account"}
              <ArrowUpRight />
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => panel(modal === "login" ? "register" : "login")}
            >
              {modal === "login"
                ? "Create an account"
                : "Already registered? Sign in"}
            </button>
          </form>
        )}
        {modal && notice}
      </dialog>
    </div>
    </>
  );
}
