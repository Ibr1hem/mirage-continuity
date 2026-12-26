"use client";

import { useParams } from "next/navigation";
import { CapsuleInspector } from "@/components/CapsuleInspector";
import { EffectInspector } from "@/components/EffectInspector";
import { ExecutionTimeline } from "@/components/ExecutionTimeline";
import { Panel } from "@/components/Panel";
import { StatusBadge } from "@/components/StatusBadge";
import { Tabs } from "@/components/Tabs";
import { ApiError } from "@/lib/api";
import {
  useCapsule,
  useCheckpoint,
  useDisconnectTask,
  useEffects,
  useReconciliation,
  useReconnectTask,
  useStartTask,
  useTask,
  useTimeline,
} from "@/lib/queries";
import { reconciliationStatusTone, taskStatusTone } from "@/lib/status-colors";

const NON_TERMINAL: string[] = [
  "CREATED",
  "INTERPRETING",
  "PLANNING",
  "RUNNING_CLOUD",
  "CHECKPOINTING",
  "HANDOFF_PENDING",
  "RUNNING_LOCAL",
  "RECONNECTING",
  "RECONCILING",
];

export default function TaskDetailPage() {
  const params = useParams<{ taskId: string }>();
  const taskId = params.taskId;

  const task = useTask(taskId);
  const live = NON_TERMINAL.includes(task.data?.status ?? "");
  const timeline = useTimeline(taskId, live);
  const checkpoint = useCheckpoint(taskId);
  const capsule = useCapsule(taskId);
  const effects = useEffects(taskId);
  const reconciliation = useReconciliation(taskId);

  const startTask = useStartTask(taskId);
  const disconnectTask = useDisconnectTask(taskId);
  const reconnectTask = useReconnectTask(taskId);

  if (task.isLoading) return <p className="text-xs text-gray-500">Loading task…</p>;
  if (task.isError || !task.data) {
    return (
      <p className="text-xs text-conflict">
        {task.error instanceof ApiError ? task.error.message : "Task not found."}
      </p>
    );
  }

  const status = task.data.status;
  const mutationError = startTask.error ?? disconnectTask.error ?? reconnectTask.error;

  return (
    <div className="flex flex-col gap-4">
      <Panel
        title="Task"
        actions={<StatusBadge label={status} tone={taskStatusTone(status)} testId="task-status" />}
      >
        <div className="flex flex-col gap-3">
          <p className="text-sm text-gray-200">{task.data.objective ?? task.data.original_user_message}</p>
          <p className="text-xs text-gray-500">task_id: {task.data.id}</p>

          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => startTask.mutate()}
              disabled={status !== "RUNNING_CLOUD" || startTask.isPending}
              className="border border-cloud/50 bg-cloud/10 px-3 py-1.5 text-xs font-medium text-cloud hover:bg-cloud/20 disabled:opacity-30"
            >
              Start
            </button>
            <button
              onClick={() => disconnectTask.mutate(undefined)}
              disabled={status !== "CHECKPOINTING" || disconnectTask.isPending}
              className="border border-canonical/50 bg-canonical/10 px-3 py-1.5 text-xs font-medium text-canonical hover:bg-canonical/20 disabled:opacity-30"
            >
              Disconnect (hand off to local)
            </button>
            <button
              onClick={() => reconnectTask.mutate()}
              disabled={status !== "RUNNING_LOCAL" || reconnectTask.isPending}
              className="border border-local/50 bg-local/10 px-3 py-1.5 text-xs font-medium text-local hover:bg-local/20 disabled:opacity-30"
            >
              Reconnect (reconcile)
            </button>
          </div>

          {mutationError && (
            <p className="text-xs text-conflict">
              {mutationError instanceof ApiError
                ? `${mutationError.envelope.error_code}: ${mutationError.message}`
                : "Action failed."}
            </p>
          )}
        </div>
      </Panel>

      <Tabs
        testId="task-tabs"
        tabs={[
          {
            label: "Timeline",
            content: (
              <ExecutionTimeline events={timeline.data ?? []} />
            ),
          },
          {
            label: "Capsule",
            content: capsule.data ? (
              <CapsuleInspector capsule={capsule.data} />
            ) : (
              <p className="text-xs text-gray-500">No capsule yet — this task has not handed off to local.</p>
            ),
          },
          {
            label: "Effects",
            content: <EffectInspector taskId={taskId} effects={effects.data ?? []} />,
          },
          {
            label: "Reconciliation",
            content: (
              <div className="flex flex-col gap-2">
                {(reconciliation.data ?? []).length === 0 && (
                  <p className="text-xs text-gray-500">No reconciliation run yet.</p>
                )}
                {(reconciliation.data ?? []).map((run) => (
                  <div key={run.id} className="border border-graphite-700 p-3 text-xs">
                    <div className="mb-2 flex items-center justify-between">
                      <StatusBadge
                        label={run.status}
                        tone={reconciliationStatusTone(run.status)}
                        testId="reconciliation-status"
                      />
                      <span className="text-gray-500">resolution: {run.resolution ?? "(none)"}</span>
                    </div>
                    <p className="mb-1 text-gray-500">
                      Conflicts detected ({run.conflicts.length})
                    </p>
                    {run.conflicts.length === 0 ? (
                      <p className="text-verified">None.</p>
                    ) : (
                      <ul className="flex flex-col gap-1">
                        {run.conflicts.map((conflict, index) => (
                          <li key={index} className="border-l-2 border-conflict pl-2 text-conflict">
                            {conflict.conflict_type}: {conflict.description}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            ),
          },
        ]}
      />

      {checkpoint.data && (
        <Panel title="Latest Checkpoint (raw state hash)">
          <p className="break-all text-xs text-gray-400">{checkpoint.data.state_hash}</p>
        </Panel>
      )}
    </div>
  );
}
