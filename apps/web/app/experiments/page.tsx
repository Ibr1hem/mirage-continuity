"use client";

import { Panel } from "@/components/Panel";
import { StatusBadge } from "@/components/StatusBadge";
import { useExperimentReport, useExperiments } from "@/lib/queries";
import { taskStatusTone } from "@/lib/status-colors";

/** Spec section 40.5: duplicate effects, completion result, latencies,
 * conflicts, and baseline comparison - all read from real `ExperimentRun`
 * records (`mirage.application.experiment_report`), never hand-entered. */
export default function ExperimentsPage() {
  const experiments = useExperiments();
  const runs = experiments.data ?? [];
  const mostRecent = runs[runs.length - 1];
  const report = useExperimentReport(mostRecent?.id);

  return (
    <div className="flex flex-col gap-4">
      <Panel title="Suite Summary">
        {!report.data ? (
          <p className="text-xs text-gray-500">
            No experiment runs yet — launch one from the Experiment Launcher.
          </p>
        ) : (
          <div className="flex flex-col gap-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <Stat label="Scenarios run" value={report.data.summary.scenario_count} />
              <Stat
                label="Completion rate"
                value={`${(report.data.summary.scenario_completion_rate * 100).toFixed(0)}%`}
              />
              <Stat
                label="Duplicate effects (MIRAGE)"
                value={report.data.summary.scenario_duplicate_effect_total}
                tone={report.data.summary.scenario_duplicate_effect_total > 0 ? "text-conflict" : "text-verified"}
              />
            </div>

            <div>
              <p className="mb-2 text-xs uppercase tracking-widest text-gray-500">
                Baseline comparison — duplicate effect rate
              </p>
              <table className="w-full text-xs">
                <tbody>
                  {Object.entries(report.data.summary.baseline_duplicate_rates).map(([name, rate]) => (
                    <tr key={name} className="border-b border-graphite-800">
                      <td className="py-1 pr-4 text-gray-300">{name}</td>
                      <td className="py-1">
                        <div className="flex items-center gap-2">
                          <div className="h-2 flex-1 bg-graphite-800">
                            <div
                              className={`h-2 ${name === "mirage" ? "bg-verified" : "bg-conflict"}`}
                              style={{ width: `${Math.round(rate * 100)}%` }}
                            />
                          </div>
                          <span className={name === "mirage" ? "text-verified" : "text-conflict"}>
                            {(rate * 100).toFixed(0)}%
                          </span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Panel>

      <Panel title="Experiment Runs">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-graphite-700 text-left text-gray-500">
                <th className="py-1 pr-3">Scenario</th>
                <th className="py-1 pr-3">Baseline</th>
                <th className="py-1 pr-3">Status</th>
                <th className="py-1 pr-3">Completed</th>
                <th className="py-1 pr-3">Duplicates</th>
                <th className="py-1">Started</th>
              </tr>
            </thead>
            <tbody>
              {runs
                .slice()
                .reverse()
                .map((run) => (
                  <tr key={run.id} className="border-b border-graphite-800">
                    <td className="py-1 pr-3 text-gray-300">{run.scenario_name}</td>
                    <td className="py-1 pr-3 text-gray-400">{run.baseline_name}</td>
                    <td className="py-1 pr-3">
                      <StatusBadge label={run.status} tone={taskStatusTone(run.status)} />
                    </td>
                    <td className="py-1 pr-3">
                      <span className={run.result.task_completed ? "text-verified" : "text-warning"}>
                        {String(run.result.task_completed ?? "?")}
                      </span>
                    </td>
                    <td className="py-1 pr-3">
                      <span
                        className={
                          (run.metrics.duplicate_effect_count ?? 0) > 0 ? "text-conflict" : "text-verified"
                        }
                      >
                        {run.metrics.duplicate_effect_count ?? 0}
                      </span>
                    </td>
                    <td className="py-1 text-gray-500">{new Date(run.started_at).toLocaleString()}</td>
                  </tr>
                ))}
              {runs.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-3 text-center text-gray-500">
                    No runs yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}

function Stat({ label, value, tone }: { label: string; value: string | number; tone?: string }) {
  return (
    <div className="border border-graphite-700 p-3">
      <p className="text-[10px] uppercase tracking-widest text-gray-500">{label}</p>
      <p className={`text-lg font-semibold ${tone ?? "text-gray-100"}`}>{value}</p>
    </div>
  );
}
