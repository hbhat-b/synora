"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import type { LibraryVoice, VoiceProfile, VoiceProfileAccepted } from "@/lib/api/types";

export const voiceLabKey = ["voice-lab"] as const;

export interface ProfileInput {
  name: string;
  language: string;
  referenceTranscript: string;
  speakerName: string;
  consentScope: string;
  consentConfirmed: boolean;
  file: File;
}

export function useVoiceLibrary() {
  return useQuery({
    queryKey: [...voiceLabKey, "library"],
    queryFn: ({ signal }) => api.get<LibraryVoice[]>("/voices", undefined, signal),
  });
}

export function useCloningStatus() {
  return useQuery({
    queryKey: [...voiceLabKey, "cloning"],
    queryFn: ({ signal }) =>
      api.get<Record<string, string | null>>("/voices/cloning", undefined, signal),
  });
}

export function isAnalyzing(profile: VoiceProfile): boolean {
  return !("checks" in (profile.quality_report ?? {}));
}

export function useProfiles() {
  return useQuery({
    queryKey: [...voiceLabKey, "profiles"],
    queryFn: ({ signal }) => api.get<VoiceProfile[]>("/voices/profiles", undefined, signal),
    refetchInterval: (query) => (query.state.data?.some(isAnalyzing) ? 3000 : false),
  });
}

function useInvalidating<T, R>(fn: (input: T) => Promise<R>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: voiceLabKey }),
  });
}

export const useToggleFavorite = () =>
  useInvalidating((voice: LibraryVoice) =>
    api.post("/voices/favorites", {
      provider_id: voice.provider_id,
      voice_id: voice.id,
      favorite: !voice.favorite,
    }),
  );

export const useCreateProfile = () =>
  useInvalidating((input: ProfileInput) => {
    const form = new FormData();
    form.append("reference", input.file);
    form.append("name", input.name);
    form.append("language", input.language);
    form.append("provider_id", "maya2-native");
    form.append("reference_transcript", input.referenceTranscript);
    form.append("speaker_name", input.speakerName);
    form.append("consent_scope", input.consentScope);
    form.append("consent_confirmed", String(input.consentConfirmed));
    return api.upload<VoiceProfileAccepted>("/voices", form);
  });

export const useRevokeConsent = () =>
  useInvalidating(({ id, deleteReference }: { id: string; deleteReference: boolean }) =>
    api.post<VoiceProfile>(`/voices/profiles/${id}/revoke`, { delete_reference: deleteReference }),
  );

export const useDeleteProfile = () => useInvalidating((id: string) => api.delete(`/voices/${id}`));
