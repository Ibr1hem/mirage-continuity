"use client";

import { useEffect, useState } from "react";
import { JsonView } from "@/components/JsonView";
import { StatusBadge } from "@/components/StatusBadge";
import { useEffectDetail } from "@/lib/queries";
import { effectStateTone } from "@/lib/status-colors";
import type { CanonicalEffect } from "@/lib/types";

/** Spec section 40.4: everything about one canonical effect - what
 * distinguishes MIRAGE's effect identity mechanism is that
 * `duplicate_effect_ids` should always be empty across a real run
 * (invariant 10), so that field is surfaced prominently, not buried. */
export function EffectInspector({ taskId, effects }: { taskId: string; effects: CanonicalEffect[] }) {
  const [selectedId, setSelectedId] = useState<string | undefined>(effects[0]?.id);
  useEffect(() => {
    if (!selectedId && effects[0]) setSelectedId(effects[0].id);
  }, [effects, selectedId]);

  const detail = useEffectDetail(taskId, selectedId);

  if (effects.length === 0) {
    return <p className="text-xs text-gray-500">No effects proposed yet.</p>;
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2">
        {effects.map((effect) => (
          <button
            key={effect.id}
            onClick={() => setSelectedId(effect.id)}
            className={`border px-2 py-1 text-xs ${
              effect.id === selectedId
                ? "border-cloud bg-cloud/10 text-cloud"
                : "border-graphite-700 text-gray-400 hover:text-gray-200"
            }`}
          >
            {effect.effect_type} — {effect.logical_action_id}
          </button>
        ))}
      </div>

      {detail.data && (
        <div className="flex flex-col gap-4">
          <div className="flex items-center gap-2">
            <span className="text-xs text-gray-500">Final state</span>
            <StatusBadge
              label={detail.data.effect.state}
              tone={effectStateTone(detail.data.effect.state)}
              testId="effect-status"
            />
          </div>

          <div>
            <p className="mb-1 text-xs text-gray-500">Semantic fingerprint</p>
            <p className="break-all border border-graphite-700 bg-graphite-950 p-2 text-xs text-gray-300">
              {detail.data.effect.semantic_fingerprint}
            </p>
          </div>

          <div>
            <p className={`mb-1 text-xs ${detail.data.duplicate_effect_ids.length > 0 ? "text-conflict" : "text-verified"}`}>
              Duplicate matches ({detail.data.duplicate_effect_ids.length})
            </p>
            {detail.data.duplicate_effect_ids.length === 0 ? (
              <p className="text-xs text-gray-500">
                None — this fingerprint resolves to exactly one canonical effect (invariant 10).
              </p>
            ) : (
              <ul className="text-xs text-conflict">
                {detail.data.duplicate_effect_ids.map((id) => (
                  <li key={id}>{id}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div>
              <p className="mb-1 text-xs text-gray-500">Canonical target</p>
              <JsonView value={detail.data.effect.canonical_target} />
            </div>
            <div>
              <p className="mb-1 text-xs text-gray-500">Canonical payload</p>
              <JsonView value={detail.data.effect.canonical_payload} />
            </div>
          </div>

          <div>
            <p className="mb-1 text-xs text-gray-500">
              Attempts ({detail.data.attempts.length}) — raw proposal per attempt
            </p>
            <div className="flex flex-col gap-2">
              {detail.data.attempts.map((attempt) => (
                <div key={attempt.id} className="border border-graphite-700 p-2 text-xs">
                  <div className="mb-1 flex items-center justify-between">
                    <span className="text-gray-400">
                      attempt #{attempt.attempt_number} — {attempt.status}
                    </span>
                    {attempt.error_code && <span className="text-conflict">{attempt.error_code}</span>}
                  </div>
                  <JsonView value={attempt.request_payload} />
                </div>
              ))}
              {detail.data.attempts.length === 0 && (
                <p className="text-xs text-gray-500">No attempts recorded.</p>
              )}
            </div>
          </div>

          <div>
            <p className="mb-1 text-xs text-gray-500">Receipts ({detail.data.receipts.length})</p>
            <div className="flex flex-col gap-2">
              {detail.data.receipts.map((receipt) => (
                <div key={receipt.id} className="border border-graphite-700 p-2 text-xs">
                  <div className="mb-1 flex items-center justify-between">
                    <span className="text-gray-400">
                      provider ref: {receipt.provider_reference ?? "(none)"}
                    </span>
                    <span className={receipt.verified ? "text-verified" : "text-warning"}>
                      {receipt.verified ? "verified" : "unverified"}
                    </span>
                  </div>
                  <JsonView value={receipt.receipt_payload} />
                </div>
              ))}
              {detail.data.receipts.length === 0 && (
                <p className="text-xs text-gray-500">No receipts recorded.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
