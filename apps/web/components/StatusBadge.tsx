import type { Tone } from "@/lib/status-colors";

const TONE_CLASSES: Record<Tone, string> = {
  cloud: "border-cloud/40 bg-cloud/10 text-cloud",
  local: "border-local/40 bg-local/10 text-local",
  canonical: "border-canonical/40 bg-canonical/10 text-canonical",
  warning: "border-warning/40 bg-warning/10 text-warning",
  conflict: "border-conflict/40 bg-conflict/10 text-conflict",
  verified: "border-verified/40 bg-verified/10 text-verified",
  muted: "border-graphite-600 bg-graphite-800 text-gray-400",
};

export function StatusBadge({
  label,
  tone,
  testId,
}: {
  label: string;
  tone: Tone;
  testId?: string;
}) {
  return (
    <span
      data-testid={testId}
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium uppercase tracking-wide ${TONE_CLASSES[tone]}`}
    >
      {label}
    </span>
  );
}
