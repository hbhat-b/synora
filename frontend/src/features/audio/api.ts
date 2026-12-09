"use client";

import { useMutation, useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import type { AudioPreset, AudioRenderAccepted, AudioRenderRequest, Job } from "@/lib/api/types";

export interface LoudnessResult {
  integrated_lufs: number;
  true_peak_db: number;
  loudness_range_lu: number;
}

export interface AnalysisResult {
  asset_id: string;
  loudness: LoudnessResult;
  silences: { start: number; end: number }[];
  silence_seconds: number;
}

export function usePresets() {
  return useQuery({
    queryKey: ["audio", "presets"],
    queryFn: ({ signal }) => api.get<AudioPreset[]>("/audio/presets", undefined, signal),
    staleTime: Infinity,
  });
}

export function useRenderAudio() {
  return useMutation({
    mutationFn: (payload: AudioRenderRequest) =>
      api.post<AudioRenderAccepted>("/audio/render", payload),
  });
}

export function useAnalyzeAudio() {
  return useMutation({
    mutationFn: (assetId: string) => api.post<Job>("/audio/analyze", { asset_id: assetId }),
  });
}
