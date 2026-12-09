"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, buildUrl } from "@/lib/api/client";
import type { Job, MapNarrationRequest, SyncPlan } from "@/lib/api/types";

export const syncKey = ["sync"] as const;

export function useStartMapping() {
  return useMutation({
    mutationFn: (payload: MapNarrationRequest) => api.post<Job>("/video/map-narration", payload),
  });
}

export function useSyncPlan(planId: string | null, refreshKey?: string) {
  return useQuery({
    queryKey: [...syncKey, "plan", planId, refreshKey],
    queryFn: ({ signal }) => api.get<SyncPlan>(`/sync/plans/${planId}`, undefined, signal),
    enabled: Boolean(planId),
  });
}

function usePlanMutation<T>(planId: string, fn: (input: T) => Promise<SyncPlan>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (plan) =>
      queryClient.setQueriesData({ queryKey: [...syncKey, "plan", planId] }, plan),
  });
}

export const useUpdateMapping = (planId: string) =>
  usePlanMutation(
    planId,
    (input: { id: string; narration_start?: number; narration_end?: number; locked?: boolean }) => {
      const { id, ...patch } = input;
      return api.patch<SyncPlan>(`/sync/mappings/${id}`, patch);
    },
  );

export function useApprovePlan(planId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api.post<{ timeline_id: string; plan: SyncPlan }>(`/sync/plans/${planId}/approve`),
    onSuccess: (result) =>
      queryClient.setQueriesData({ queryKey: [...syncKey, "plan", planId] }, result.plan),
  });
}

export const sceneThumbnailUrl = (sceneId: string) =>
  buildUrl(`/video/scenes/${sceneId}/thumbnail`);
