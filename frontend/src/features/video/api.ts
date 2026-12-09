"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import type { Job, Timeline, TimelineDocument, TimelineVersion } from "@/lib/api/types";

export const timelinesKey = ["timelines"] as const;
export type RenderPresetName = "original" | "1080p" | "720p" | "custom";

export function useTimelines(projectId: string | null) {
  return useQuery({
    queryKey: [...timelinesKey, "list", projectId],
    queryFn: ({ signal }) => api.get<Timeline[]>("/timelines", { project_id: projectId }, signal),
    enabled: Boolean(projectId),
  });
}

export function useTimeline(id: string | null) {
  return useQuery({
    queryKey: [...timelinesKey, "detail", id],
    queryFn: ({ signal }) => api.get<Timeline>(`/timelines/${id}`, undefined, signal),
    enabled: Boolean(id),
    staleTime: Infinity,
  });
}

export function useTimelineVersions(id: string | null) {
  return useQuery({
    queryKey: [...timelinesKey, "versions", id],
    queryFn: ({ signal }) =>
      api.get<TimelineVersion[]>(`/timelines/${id}/versions`, undefined, signal),
    enabled: Boolean(id),
  });
}

export function useCreateTimeline() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { project_id: string; source_asset_id: string; name: string }) =>
      api.post<Timeline>("/timelines", input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: timelinesKey }),
  });
}

export function useSaveTimeline() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: {
      id: string;
      document: TimelineDocument;
      expected_version: number;
      autosave: boolean;
      note?: string;
    }) =>
      api.put<Timeline>(`/timelines/${input.id}`, {
        document: input.document,
        expected_version: input.expected_version,
        autosave: input.autosave,
        note: input.note ?? "",
      }),
    onSuccess: (timeline) => {
      void queryClient.invalidateQueries({ queryKey: [...timelinesKey, "versions", timeline.id] });
    },
  });
}

export function useRestoreTimeline() {
  return useMutation({
    mutationFn: ({ id, version }: { id: string; version: number }) =>
      api.post<Timeline>(`/timelines/${id}/versions/${version}/restore`),
  });
}

export function useRenderVideo() {
  return useMutation({
    mutationFn: (input: {
      timeline_id: string;
      preset: RenderPresetName;
      preview: boolean;
      width?: number;
      height?: number;
    }) => api.post<Job>(input.preview ? "/video/preview" : "/video/render", input),
  });
}
