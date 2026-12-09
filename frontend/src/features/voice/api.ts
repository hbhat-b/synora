"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import type {
  GenerateRequest,
  Generation,
  GenerationAccepted,
  TTSModel,
  TTSPreviewRequest,
} from "@/lib/api/types";

export const ttsKey = ["tts"] as const;

export function useTTSModels() {
  return useQuery({
    queryKey: [...ttsKey, "models"],
    queryFn: ({ signal }) => api.get<TTSModel[]>("/tts/models", undefined, signal),
    staleTime: 60_000,
  });
}

export function useGenerations(projectId?: string) {
  return useQuery({
    queryKey: [...ttsKey, "generations", projectId ?? "all"],
    queryFn: ({ signal }) =>
      api.get<Generation[]>("/tts/generations", { project_id: projectId, limit: 20 }, signal),
  });
}

export function useGeneration(generationId: string | null, refreshKey?: string) {
  return useQuery({
    queryKey: [...ttsKey, "generation", generationId, refreshKey],
    queryFn: ({ signal }) =>
      api.get<Generation>(`/tts/generations/${generationId}`, undefined, signal),
    enabled: Boolean(generationId),
  });
}

export function useGenerate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: GenerateRequest) =>
      api.post<GenerationAccepted>("/tts/generate", payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [...ttsKey, "generations"] }),
  });
}

export function usePreviewVoice() {
  return useMutation({
    mutationFn: (payload: TTSPreviewRequest) =>
      api.post<GenerationAccepted>("/tts/preview", payload),
  });
}

export function wordCount(text: string): number {
  return text.trim() ? text.trim().split(/\s+/).length : 0;
}

export function estimateSeconds(text: string, wordsPerMinute = 150): number {
  return Math.round((wordCount(text) / wordsPerMinute) * 60);
}
