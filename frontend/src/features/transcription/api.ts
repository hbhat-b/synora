"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, buildUrl } from "@/lib/api/client";
import type {
  STTModel,
  TranscribeRequest,
  Transcription,
  TranscriptionAccepted,
  TranscriptVersion,
} from "@/lib/api/types";

export const sttKey = ["stt"] as const;
export const EXPORT_FORMATS = ["srt", "vtt", "txt", "csv", "json"] as const;

export function useSTTModels() {
  return useQuery({
    queryKey: [...sttKey, "models"],
    queryFn: ({ signal }) => api.get<STTModel[]>("/stt/models", undefined, signal),
  });
}

export function useTranscriptions() {
  return useQuery({
    queryKey: [...sttKey, "list"],
    queryFn: ({ signal }) => api.get<Transcription[]>("/stt/transcriptions", { limit: 30 }, signal),
  });
}

export function useTranscription(id: string | null, refreshKey?: string) {
  return useQuery({
    queryKey: [...sttKey, "detail", id, refreshKey],
    queryFn: ({ signal }) => api.get<Transcription>(`/stt/transcriptions/${id}`, undefined, signal),
    enabled: Boolean(id),
  });
}

export function useVersions(id: string | null) {
  return useQuery({
    queryKey: [...sttKey, "versions", id],
    queryFn: ({ signal }) =>
      api.get<TranscriptVersion[]>(`/stt/transcriptions/${id}/versions`, undefined, signal),
    enabled: Boolean(id),
  });
}

export function useTranscribe() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: TranscribeRequest) =>
      api.post<TranscriptionAccepted>("/stt/transcribe", payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [...sttKey, "list"] }),
  });
}

function useTranscriptMutation<T>(id: string, fn: (input: T) => Promise<Transcription>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (transcription) => {
      queryClient.setQueriesData({ queryKey: [...sttKey, "detail", id] }, transcription);
      void queryClient.invalidateQueries({ queryKey: [...sttKey, "versions", id] });
    },
  });
}

export const useEditSegments = (id: string) =>
  useTranscriptMutation(id, (edits: { segment_id: string; text?: string; speaker?: string }[]) =>
    api.patch<Transcription>(`/stt/transcriptions/${id}`, { edits }),
  );

export const useReplace = (id: string) =>
  useTranscriptMutation(id, (input: { find: string; replace: string; case_sensitive: boolean }) =>
    api.post<Transcription>(`/stt/transcriptions/${id}/replace`, { ...input, whole_word: true }),
  );

export const useRenameSpeaker = (id: string) =>
  useTranscriptMutation(id, (input: { speaker: string; name: string }) =>
    api.post<Transcription>(`/stt/transcriptions/${id}/speakers`, input),
  );

export const useRestoreVersion = (id: string) =>
  useTranscriptMutation(id, (version: number) =>
    api.post<Transcription>(`/stt/transcriptions/${id}/versions/${version}/restore`),
  );

export function exportUrl(id: string, format: string): string {
  return buildUrl(`/stt/transcriptions/${id}/export`, { format });
}
