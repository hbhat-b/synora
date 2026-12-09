"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, buildUrl } from "@/lib/api/client";
import type { Job, SubtitleStyle, SubtitleTrack } from "@/lib/api/types";

export const captionsKey = ["subtitles"] as const;

export interface CueInput {
  start_seconds: number;
  end_seconds: number;
  text: string;
}

export function useSubtitleTracks() {
  return useQuery({
    queryKey: [...captionsKey, "tracks"],
    queryFn: ({ signal }) => api.get<SubtitleTrack[]>("/subtitles/tracks", undefined, signal),
  });
}

export function useSubtitleTrack(id: string | null) {
  return useQuery({
    queryKey: [...captionsKey, "track", id],
    queryFn: ({ signal }) => api.get<SubtitleTrack>(`/subtitles/tracks/${id}`, undefined, signal),
    enabled: Boolean(id),
  });
}

function useCaptionMutation<T>(fn: (input: T) => Promise<SubtitleTrack>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (track) => {
      queryClient.setQueryData([...captionsKey, "track", track.id], track);
      void queryClient.invalidateQueries({ queryKey: [...captionsKey, "tracks"] });
    },
  });
}

export const useGenerateCaptions = () =>
  useCaptionMutation(
    (input: { source: "transcription" | "speech_generation"; source_id: string; name: string }) =>
      api.post<SubtitleTrack>("/subtitles/generate", input),
  );

export const useImportCaptions = () =>
  useCaptionMutation((file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api.upload<SubtitleTrack>("/subtitles/import", form);
  });

export const useUpdateTrack = (id: string) =>
  useCaptionMutation((input: { cues?: CueInput[]; style?: SubtitleStyle; name?: string }) =>
    api.patch<SubtitleTrack>(`/subtitles/tracks/${id}`, input),
  );

export const useReplaceCues = (id: string) =>
  useCaptionMutation((input: { find: string; replace: string; case_sensitive: boolean }) =>
    api.post<SubtitleTrack>(`/subtitles/tracks/${id}/replace`, input),
  );

export function useRemoveStreams() {
  return useMutation({
    mutationFn: (assetId: string) => api.post<Job>("/subtitles/remove", { asset_id: assetId }),
  });
}

export const exportCaptionsUrl = (id: string, format: "srt" | "vtt" | "ass") =>
  buildUrl(`/subtitles/tracks/${id}/export`, { format });
