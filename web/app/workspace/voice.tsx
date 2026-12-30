import { useState, useRef, useEffect } from "react";
import { Mic, Square, Volume2 } from "lucide-react";
import "./voice.css";

type Recognition = {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  start(): void;
  abort(): void;
  onresult: (e: {
    results: { 0: { 0: { transcript: string }; isFinal: boolean } };
  }) => void;
  onerror: (e: { error: string }) => void;
  onend: () => void;
};
type SpeechWindow = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
type Stage = "idle" | "listening" | "working" | "speaking";
export function useVoice(
  busy: boolean,
  run: (q: string) => void,
  questions: string[],
  last: string,
  context: string,
) {
  const mic = useRef<Recognition | null>(null),
    epoch = useRef(0),
    start = useRef(0),
    spoken = useRef(false);
  const [stage, set] = useState<Stage>("idle"),
    [note, display] = useState(""),
    [ms, time] = useState("");
  function stop() {
    start.current = 0;
    epoch.current++;
    const input = mic.current;
    mic.current = null;
    input?.abort();
    if (spoken.current) window.speechSynthesis?.cancel();
    spoken.current = false;
    set("idle");
    display("");
    time("");
  }
  useEffect(() => {
    stop();
    window.addEventListener("pagehide", stop);
    return () => {
      window.removeEventListener("pagehide", stop);
      stop();
    };
  }, [context]);
  function speak(answer: string) {
    if (!answer || !window.speechSynthesis) {
      set("idle");
      display("Text answer available below.");
      return;
    }
    const id = epoch.current;
    const text = answer
      .replace(/\[[^\]]+\]/g, "")
      .replace(/[*#`]/g, "")
      .slice(0, 600);
    const u = new SpeechSynthesisUtterance(text);
    u.lang = "en-US";
    u.onstart = () => {
      if (id === epoch.current && start.current)
        time(
          ((performance.now() - start.current) / 1000).toFixed(2) +
            " s to audio",
        );
    };
    u.onend = () => {
      if (id === epoch.current) {
        spoken.current = false;
        set("idle");
      }
    };
    u.onerror = () => {
      if (id === epoch.current) {
        spoken.current = false;
        set("idle");
        display("Playback unavailable. Read the answer below.");
      }
    };
    spoken.current = true;
    set("speaking");
    window.speechSynthesis.speak(u);
  }
  function listen() {
    stop();
    const w = window as SpeechWindow,
      Speech = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Speech) {
      display("Voice input unavailable. Try Chrome or use the controls below.");
      return;
    }
    const id = epoch.current;
    const rec = new Speech();
    mic.current = rec;
    rec.lang = "en-US";
    rec.interimResults = true;
    rec.continuous = false;
    set("listening");
    display(
      questions.length
        ? "Say “compare”, “checkout” or “recovery”."
        : "Listening…",
    );
    rec.onresult = (e) => {
      if (id !== epoch.current || mic.current !== rec) return;
      const q = e.results[0][0].transcript.trim();
      display(q);
      if (!e.results[0].isFinal) return;
      mic.current = null;
      rec.abort();
      const index = /\b(compare|both|one)\b|^1\b/i.test(q)
        ? 0
        : /\b(recovery|recover|three)\b|^3\b/i.test(q)
          ? 2
          : /\b(checkout|failure|two)\b|^2\b/i.test(q)
            ? 1
            : -1;
      const question = questions.length ? questions[index] : q;
      if (!question || question.length > 400) {
        set("idle");
        display(
          questions.length
            ? "Try “compare”, “checkout” or “recovery”."
            : "Try a shorter question.",
        );
        return;
      }
      start.current = performance.now();
      set("working");
      display(question);
      run(question);
    };
    rec.onerror = (e) => {
      if (mic.current === rec) {
        mic.current = null;
        set("idle");
        display(
          e.error === "not-allowed"
            ? "Microphone blocked. Allow access or type instead."
            : "No speech received. Retry or type instead.",
        );
      }
    };
    rec.onend = () => {
      if (mic.current === rec) {
        mic.current = null;
        set("idle");
        display("Listening ended. Try again.");
      }
    };
    try {
      rec.start();
    } catch {
      stop();
      display("Could not start microphone.");
    }
  }
  function finish(answer?: string) {
    if (stage !== "working" && !start.current) return;
    if (!answer) {
      set("idle");
      return;
    }
    speak(answer);
  }
  const ui = (
    <div className="voice-strip">
      <div>
        <button type="button" disabled={busy} onClick={listen}>
          <Mic size={16} />
          {stage === "speaking" ? "Interrupt & ask" : "Ask by voice"}
        </button>
        {stage !== "idle" ? (
          <button type="button" onClick={stop}>
            <Square size={13} />
            Stop voice
          </button>
        ) : (
          last && (
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                stop();
                start.current = 0;
                speak(last);
              }}
            >
              <Volume2 size={16} />
              Read aloud
            </button>
          )
        )}
        {(stage === "listening" || stage === "speaking") && (
          <span aria-hidden className="voice-level">
            {[0, 3, 1, 4, 2].map((i) => (
              <i key={i} style={{ animationDelay: -i * 0.17 + "s" }} />
            ))}
          </span>
        )}
        <small>{ms}</small>
      </div>
      <small role="status">
        {note ||
          "Your browser may process audio online. Voice questions run automatically."}
      </small>
    </div>
  );
  return { ui, stop, finish, epoch, stage };
}
