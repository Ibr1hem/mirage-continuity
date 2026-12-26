"use client";

import ReactFlow, { Background, Controls, MarkerType, Position, type Edge, type Node } from "reactflow";
import "reactflow/dist/style.css";
import type { LedgerEvent } from "@/lib/types";
import { eventTone, type Tone } from "@/lib/status-colors";

const TONE_HEX: Record<Tone, string> = {
  cloud: "#3b82f6",
  local: "#14b8a6",
  canonical: "#8b5cf6",
  warning: "#f59e0b",
  conflict: "#ef4444",
  verified: "#22c55e",
  muted: "#6b7280",
};

/**
 * Spec section 40.2's causal timeline, built with React Flow. Each ledger
 * event is a node; edges connect consecutive events in recorded sequence
 * order (the same order `mirage.storage.event_ledger.EventLedger.timeline`
 * returns, which is itself hash-chained — see `verify_chain`). Node color
 * reflects what happened (`lib/status-colors.eventTone`), not which
 * branch it happened on: no endpoint currently exposes branch *type* per
 * `branch_id` on a timeline event, only the id itself.
 */
export function ExecutionTimeline({ events }: { events: LedgerEvent[] }) {
  const ordered = [...events].sort((a, b) => a.sequence - b.sequence);

  if (ordered.length === 0) {
    return <p className="text-xs text-gray-500">No events recorded yet.</p>;
  }

  const nodes: Node[] = ordered.map((event, index) => {
    const tone = eventTone(event.event_type);
    return {
      id: event.id,
      position: { x: 0, y: index * 90 },
      data: {
        label: `${event.event_type}${event.branch_id ? `\n${event.branch_id.slice(0, 8)}…` : ""}`,
      },
      style: {
        background: "#111318",
        color: "#e5e7eb",
        border: `1px solid ${TONE_HEX[tone]}`,
        borderLeft: `4px solid ${TONE_HEX[tone]}`,
        fontSize: 11,
        width: 260,
        whiteSpace: "pre-line" as const,
        textAlign: "left" as const,
        padding: 8,
      },
      sourcePosition: Position.Bottom,
      targetPosition: Position.Top,
    };
  });

  const edges: Edge[] = ordered.slice(1).map((event, index) => ({
    id: `${ordered[index]!.id}->${event.id}`,
    source: ordered[index]!.id,
    target: event.id,
    markerEnd: { type: MarkerType.ArrowClosed, color: "#4b5563" },
    style: { stroke: "#4b5563" },
  }));

  return (
    <div
      style={{ height: Math.max(400, ordered.length * 90 + 100) }}
      className="border border-graphite-700 bg-graphite-950"
    >
      <ReactFlow nodes={nodes} edges={edges} fitView proOptions={{ hideAttribution: true }}>
        <Background color="#262a33" gap={16} />
        <Controls />
      </ReactFlow>
    </div>
  );
}
