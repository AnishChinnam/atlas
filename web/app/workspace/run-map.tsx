"use client";
import { useEffect, useState } from "react";
import { ReactFlow, Position, Background } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { motion, useReducedMotion } from "motion/react";
import type { Diagnostic } from "./operations";

const label = (stage: string) =>
  stage
    .replace("tool.", "MCP · ")
    .replaceAll("_", " ")
    .replace(/^mcp /, "MCP ")
    .replace(/^./, (c) => c.toUpperCase());
export default function RunMap({ trace }: { trace: Diagnostic }) {
  const steps = trace.spans;
  const [compact, setCompact] = useState(
    () => matchMedia("(max-width: 680px)").matches,
  );
  useEffect(() => {
    const media = matchMedia("(max-width: 680px)");
    const update = () => setCompact(media.matches);
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);
  const [index, setIndex] = useState(() =>
    steps.reduce((n, s, i) => (s.ms > steps[n].ms ? i : n), 0),
  );
  const reduced = useReducedMotion();
  const start = Math.max(0, Math.min(index - 1, steps.length - 3));
  const nodes = steps.slice(start, start + 3).map((s, i) => {
    const k = i + start;
    const selected = k === index;
    return {
      id: String(k),
      position: compact ? { x: 0, y: i * 94 } : { x: i * 220, y: 0 },
      sourcePosition: compact ? Position.Bottom : Position.Right,
      targetPosition: compact ? Position.Top : Position.Left,
      data: {
        label: (
          <>
            <small>
              {String(k + 1).padStart(2, "0")} / {s.ms} ms
            </small>
            <b>{label(s.stage)}</b>
          </>
        ),
      },
      style: {
        width: compact ? 210 : 170,
        background: selected ? "#173451" : "var(--paper)",
        color: selected ? "#fff" : "var(--ink)",
        border: "1px solid " + (selected ? "#ef8541" : "#95a1af"),
        borderRadius: 8,
        padding: 12,
      },
      ariaLabel: label(s.stage) + ", " + s.ms + " milliseconds",
    };
  });
  const edges = nodes.slice(1).map((n, i) => ({
    id: n.id,
    source: nodes[i].id,
    target: n.id,
    animated: !reduced && n.id === String(index),
    style: { stroke: "#bf6637", strokeWidth: 2 },
  }));
  const s = steps[index];
  return (
    <motion.div
      className="run-map"
      initial={reduced ? false : { opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
    >
      <div className="map-window">
        <ReactFlow
          key={String(compact) + start}
          nodes={nodes}
          edges={edges}
          fitView
          fitViewOptions={{ padding: 0.08, maxZoom: 1.15 }}
          nodesDraggable={false}
          nodesConnectable={false}
          panOnDrag={false}
          zoomOnScroll={false}
          zoomOnDoubleClick={false}
          preventScrolling={false}
          onNodeClick={(_, n) => setIndex(Number(n.id))}
        >
          <Background gap={16} color="#8492a655" />
        </ReactFlow>
      </div>
      <div className="map-controls">
        <button
          type="button"
          disabled={!index}
          onClick={() => setIndex(index - 1)}
          aria-label="Previous stage"
        >
          ←
        </button>
        <output aria-live="polite">
          {index + 1}/{steps.length} · {label(s.stage)} · {s.ms} ms
        </output>
        <button
          type="button"
          disabled={index === steps.length - 1}
          onClick={() => setIndex(index + 1)}
          aria-label="Next stage"
        >
          →
        </button>
      </div>
      <input
        aria-label="Execution stage"
        type="range"
        min={0}
        max={steps.length - 1}
        value={index}
        onChange={(e) => setIndex(Number(e.target.value))}
      />
    </motion.div>
  );
}
