"use client";

/**
 * TanStack Query hooks over `./api`. `stream_url` (spec section 38) points
 * at the timeline GET endpoint - there is no push/SSE transport behind it,
 * so "live" here honestly means short-interval polling while a task is
 * still in a non-terminal state, not a websocket. Polling stops once a
 * task reaches a terminal status so an idle console doesn't keep hammering
 * the API.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as api from "./api";
import type { FailureMode, Task } from "./types";

const TERMINAL_STATUSES: Task["status"][] = ["COMPLETED", "FAILED", "ABSTAINED", "CANCELLED"];

function isTerminal(task: Task | undefined): boolean {
  return !!task && TERMINAL_STATUSES.includes(task.status);
}

export const taskKeys = {
  all: ["tasks"] as const,
  list: () => [...taskKeys.all, "list"] as const,
  detail: (taskId: string) => [...taskKeys.all, "detail", taskId] as const,
  timeline: (taskId: string) => [...taskKeys.all, taskId, "timeline"] as const,
  checkpoint: (taskId: string) => [...taskKeys.all, taskId, "checkpoint"] as const,
  capsule: (taskId: string) => [...taskKeys.all, taskId, "capsule"] as const,
  effects: (taskId: string) => [...taskKeys.all, taskId, "effects"] as const,
  effect: (taskId: string, effectId: string) =>
    [...taskKeys.all, taskId, "effects", effectId] as const,
  reconciliation: (taskId: string) => [...taskKeys.all, taskId, "reconciliation"] as const,
};

export const experimentKeys = {
  all: ["experiments"] as const,
  list: () => [...experimentKeys.all, "list"] as const,
  detail: (id: string) => [...experimentKeys.all, "detail", id] as const,
  report: (id: string) => [...experimentKeys.all, id, "report"] as const,
};

export const systemKeys = {
  status: ["system", "status"] as const,
  models: ["system", "models"] as const,
};

export function useTasks() {
  return useQuery({ queryKey: taskKeys.list(), queryFn: api.listTasks, refetchInterval: 4_000 });
}

export function useTask(taskId: string | undefined) {
  return useQuery({
    queryKey: taskKeys.detail(taskId ?? ""),
    queryFn: () => api.getTask(taskId as string),
    enabled: !!taskId,
    refetchInterval: (query) => (isTerminal(query.state.data) ? false : 1_500),
  });
}

export function useTimeline(taskId: string | undefined, live: boolean) {
  return useQuery({
    queryKey: taskKeys.timeline(taskId ?? ""),
    queryFn: () => api.getTimeline(taskId as string),
    enabled: !!taskId,
    refetchInterval: live ? 1_500 : false,
  });
}

export function useCheckpoint(taskId: string | undefined) {
  return useQuery({
    queryKey: taskKeys.checkpoint(taskId ?? ""),
    queryFn: () => api.getCheckpoint(taskId as string),
    enabled: !!taskId,
  });
}

export function useCapsule(taskId: string | undefined) {
  return useQuery({
    queryKey: taskKeys.capsule(taskId ?? ""),
    queryFn: () => api.getCapsule(taskId as string),
    enabled: !!taskId,
  });
}

export function useEffects(taskId: string | undefined) {
  return useQuery({
    queryKey: taskKeys.effects(taskId ?? ""),
    queryFn: () => api.getEffects(taskId as string),
    enabled: !!taskId,
  });
}

export function useEffectDetail(taskId: string | undefined, effectId: string | undefined) {
  return useQuery({
    queryKey: taskKeys.effect(taskId ?? "", effectId ?? ""),
    queryFn: () => api.getEffectDetail(taskId as string, effectId as string),
    enabled: !!taskId && !!effectId,
  });
}

export function useReconciliation(taskId: string | undefined) {
  return useQuery({
    queryKey: taskKeys.reconciliation(taskId ?? ""),
    queryFn: () => api.getReconciliation(taskId as string),
    enabled: !!taskId,
  });
}

export function useSystemStatus() {
  return useQuery({ queryKey: systemKeys.status, queryFn: api.getSystemStatus, refetchInterval: 5_000 });
}

export function useSystemModels() {
  return useQuery({ queryKey: systemKeys.models, queryFn: api.getSystemModels, refetchInterval: 5_000 });
}

export function useExperiments() {
  return useQuery({ queryKey: experimentKeys.list(), queryFn: api.listExperiments, refetchInterval: 4_000 });
}

export function useScenarios() {
  return useQuery({ queryKey: ["scenarios"], queryFn: api.listScenarios, staleTime: Infinity });
}

export function useExperimentReport(experimentId: string | undefined) {
  return useQuery({
    queryKey: experimentKeys.report(experimentId ?? ""),
    queryFn: () => api.getExperimentReport(experimentId as string),
    enabled: !!experimentId,
  });
}

function useInvalidateTask(taskId: string) {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: taskKeys.detail(taskId) });
    void queryClient.invalidateQueries({ queryKey: taskKeys.timeline(taskId) });
    void queryClient.invalidateQueries({ queryKey: taskKeys.checkpoint(taskId) });
    void queryClient.invalidateQueries({ queryKey: taskKeys.capsule(taskId) });
    void queryClient.invalidateQueries({ queryKey: taskKeys.effects(taskId) });
    void queryClient.invalidateQueries({ queryKey: taskKeys.reconciliation(taskId) });
  };
}

export function useCreateTask() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.createTask,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: taskKeys.list() }),
  });
}

export function useStartTask(taskId: string) {
  const invalidate = useInvalidateTask(taskId);
  return useMutation({ mutationFn: () => api.startTask(taskId), onSuccess: invalidate });
}

export function useDisconnectTask(taskId: string) {
  const invalidate = useInvalidateTask(taskId);
  return useMutation({
    mutationFn: (localModelId?: string) => api.disconnectTask(taskId, localModelId),
    onSuccess: invalidate,
  });
}

export function useReconnectTask(taskId: string) {
  const invalidate = useInvalidateTask(taskId);
  return useMutation({ mutationFn: () => api.reconnectTask(taskId), onSuccess: invalidate });
}

export function useRunExperiments() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.runExperiments,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: experimentKeys.list() }),
  });
}

export function useDevSetFailureMode() {
  return useMutation({
    mutationFn: ({ taskId, mode }: { taskId: string; mode: FailureMode }) =>
      api.devSetFailureMode(taskId, mode),
  });
}
