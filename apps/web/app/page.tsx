"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Panel } from "@/components/Panel";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError } from "@/lib/api";
import { useCreateTask, useRunExperiments, useScenarios, useTasks } from "@/lib/queries";
import { taskStatusTone } from "@/lib/status-colors";
import type { FailureMode } from "@/lib/types";
import Link from "next/link";

const FAILURE_MODES: FailureMode[] = [
  "NONE",
  "FAIL_BEFORE_COMMIT",
  "COMMIT_THEN_TIMEOUT",
  "DELAY_ACKNOWLEDGEMENT",
  "CORRUPTED_RECEIPT",
  "DISCONNECT_BEFORE_TOOL",
  "DISCONNECT_DURING_TOOL",
  "DISCONNECT_AFTER_TOOL",
  "STALE_CAPSULE",
  "LEASE_EXPIRED",
  "LEASE_REVOKED",
  "LOCAL_MODEL_UNAVAILABLE",
];

export default function LauncherPage() {
  const router = useRouter();
  const [message, setMessage] = useState("Read the latest report, summarize it, save the summary, and send it to Ahmed.");
  const [toolFailureMode, setToolFailureMode] = useState<FailureMode>("COMMIT_THEN_TIMEOUT");
  const [networkFailureMode, setNetworkFailureMode] = useState<FailureMode>("NONE");
  const [localFallback, setLocalFallback] = useState(true);

  const createTask = useCreateTask();
  const tasks = useTasks();

  const scenarios = useScenarios();
  const [scenarioName, setScenarioName] = useState<string>("");
  const runExperiments = useRunExperiments();

  async function onRunTask() {
    const result = await createTask.mutateAsync({
      message,
      scenario: { tool_failure_mode: toolFailureMode, network_failure_mode: networkFailureMode },
      execution: { cloud_model: true, local_fallback: localFallback },
    });
    router.push(`/tasks/${result.task_id}`);
  }

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <Panel title="Experiment Launcher — Run a Task">
        <div className="flex flex-col gap-3">
          <label className="flex flex-col gap-1">
            <span className="text-xs text-gray-500">Freeform user task</span>
            <textarea
              className="min-h-24 border border-graphite-700 bg-graphite-950 p-2 text-sm text-gray-100"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
            />
          </label>

          <div className="grid grid-cols-2 gap-3">
            <label className="flex flex-col gap-1">
              <span className="text-xs text-gray-500">Tool failure mode</span>
              <select
                className="border border-graphite-700 bg-graphite-950 p-1.5 text-sm text-gray-100"
                value={toolFailureMode}
                onChange={(e) => setToolFailureMode(e.target.value as FailureMode)}
              >
                {FAILURE_MODES.map((mode) => (
                  <option key={mode} value={mode}>
                    {mode}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <span className="text-xs text-gray-500">Network failure mode</span>
              <select
                className="border border-graphite-700 bg-graphite-950 p-1.5 text-sm text-gray-100"
                value={networkFailureMode}
                onChange={(e) => setNetworkFailureMode(e.target.value as FailureMode)}
              >
                {FAILURE_MODES.map((mode) => (
                  <option key={mode} value={mode}>
                    {mode}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="flex flex-col gap-2">
            <label className="flex items-center gap-2 text-xs text-gray-500" title="Every task in this prototype begins on the cloud model — reserved for a future toggle.">
              <input type="checkbox" checked disabled className="accent-cloud" />
              Cloud model enabled (always on in this prototype)
            </label>
            <label className="flex items-center gap-2 text-xs text-gray-300">
              <input
                type="checkbox"
                checked={localFallback}
                onChange={(e) => setLocalFallback(e.target.checked)}
                className="accent-local"
              />
              Local fallback enabled
            </label>
          </div>

          <button
            onClick={onRunTask}
            disabled={createTask.isPending || message.trim().length === 0}
            className="self-start border border-cloud/50 bg-cloud/10 px-4 py-1.5 text-sm font-medium text-cloud hover:bg-cloud/20 disabled:opacity-40"
          >
            {createTask.isPending ? "Running..." : "Run MIRAGE"}
          </button>

          {createTask.isError && (
            <p className="text-xs text-conflict">
              {createTask.error instanceof ApiError
                ? `${createTask.error.envelope.error_code}: ${createTask.error.message}`
                : "Failed to create task."}
            </p>
          )}
        </div>
      </Panel>

      <Panel title="Recent Tasks">
        <ul className="flex flex-col divide-y divide-graphite-700">
          {(tasks.data ?? []).length === 0 && (
            <li className="py-2 text-xs text-gray-500">No tasks yet.</li>
          )}
          {(tasks.data ?? [])
            .slice()
            .reverse()
            .map((task) => (
              <li key={task.id} className="flex items-center justify-between gap-2 py-2">
                <Link href={`/tasks/${task.id}`} className="truncate text-xs text-gray-300 hover:text-gray-100">
                  {task.original_user_message}
                </Link>
                <StatusBadge label={task.status} tone={taskStatusTone(task.status)} />
              </li>
            ))}
        </ul>
      </Panel>

      <Panel title="Run Experiments">
        <div className="flex flex-col gap-3">
          <label className="flex flex-col gap-1">
            <span className="text-xs text-gray-500">Failure scenario</span>
            <select
              className="border border-graphite-700 bg-graphite-950 p-1.5 text-sm text-gray-100"
              value={scenarioName}
              onChange={(e) => setScenarioName(e.target.value)}
            >
              <option value="">(select a scenario)</option>
              {(scenarios.data ?? []).map((s) => (
                <option key={s.name} value={s.name}>
                  {s.name} — seed {s.seed}
                </option>
              ))}
            </select>
          </label>
          {scenarioName && (
            <p className="text-xs text-gray-500">
              {scenarios.data?.find((s) => s.name === scenarioName)?.description}
            </p>
          )}

          <div className="flex flex-wrap gap-2">
            <button
              onClick={() =>
                runExperiments.mutate({ mode: "scenario", scenario_name: scenarioName })
              }
              disabled={!scenarioName || runExperiments.isPending}
              className="border border-canonical/50 bg-canonical/10 px-3 py-1.5 text-xs font-medium text-canonical hover:bg-canonical/20 disabled:opacity-40"
            >
              Run MIRAGE
            </button>
            <button
              onClick={() => runExperiments.mutate({ mode: "baselines" })}
              disabled={runExperiments.isPending}
              className="border border-graphite-600 bg-graphite-800 px-3 py-1.5 text-xs font-medium text-gray-300 hover:bg-graphite-700 disabled:opacity-40"
            >
              Run Baseline Comparison
            </button>
            <button
              onClick={() => runExperiments.mutate({ mode: "all" })}
              disabled={runExperiments.isPending}
              className="border border-local/50 bg-local/10 px-3 py-1.5 text-xs font-medium text-local hover:bg-local/20 disabled:opacity-40"
            >
              Run Comparison Suite
            </button>
          </div>

          {runExperiments.isError && (
            <p className="text-xs text-conflict">
              {runExperiments.error instanceof ApiError
                ? `${runExperiments.error.envelope.error_code}: ${runExperiments.error.message}`
                : "Failed to run experiments."}
            </p>
          )}
          {runExperiments.isSuccess && (
            <p className="text-xs text-verified">
              {runExperiments.data.length} run(s) completed —{" "}
              <Link href="/experiments" className="underline">
                view results
              </Link>
            </p>
          )}
        </div>
      </Panel>
    </div>
  );
}
