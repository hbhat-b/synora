"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import type { Job, ModelInfo } from "@/lib/api/types";

export const modelsKey = ["models"] as const;

export interface HardwareReport {
  operating_system: string;
  python_version: string;
  cpu: string;
  cpu_cores: number;
  ram_total_gb: number;
  ram_available_gb: number;
  gpus: { name: string; memory_total_mb: number; memory_used_mb: number; driver: string }[];
  cuda_available: boolean;
  torch_version: string | null;
  ffmpeg: string | null;
  disk_free_gb: number;
  notes: string[];
}

export function useModels(poll: boolean) {
  return useQuery({
    queryKey: [...modelsKey, "list"],
    queryFn: ({ signal }) => api.get<ModelInfo[]>("/models", undefined, signal),
    refetchInterval: poll ? 3000 : false,
  });
}

export function useHardware() {
  return useQuery({
    queryKey: [...modelsKey, "hardware"],
    queryFn: ({ signal }) => api.get<HardwareReport>("/models/hardware", undefined, signal),
    staleTime: 60_000,
  });
}

export function useInstallModel() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (modelId: string) => api.post<Job>(`/models/${modelId}/install`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["jobs"] }),
  });
}

export function useRemoveModel() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (modelId: string) => api.delete(`/models/${modelId}`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: modelsKey });
      void queryClient.invalidateQueries({ queryKey: ["tts"] });
    },
  });
}
