"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import type { Dictionary, ImportResult, LexiconEntry, NormalizationPreview } from "@/lib/api/types";

export const lexiconKey = ["lexicon"] as const;

export interface EntryInput {
  term: string;
  alias: string;
  language: string;
  case_sensitive: boolean;
  whole_word: boolean;
  phonetic: string | null;
  priority: number;
  enabled: boolean;
}

export function useDictionaries() {
  return useQuery({
    queryKey: [...lexiconKey, "dictionaries"],
    queryFn: ({ signal }) =>
      api.get<Dictionary[]>("/pronunciations/dictionaries", undefined, signal),
  });
}

export function useEntries(dictionaryId: string | null) {
  return useQuery({
    queryKey: [...lexiconKey, "entries", dictionaryId],
    queryFn: ({ signal }) =>
      api.get<LexiconEntry[]>("/pronunciations", { dictionary_id: dictionaryId }, signal),
    enabled: Boolean(dictionaryId),
  });
}

function useLexiconMutation<T, R>(fn: (input: T) => Promise<R>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: lexiconKey }),
  });
}

export const useCreateDictionary = () =>
  useLexiconMutation((name: string) =>
    api.post<Dictionary>("/pronunciations/dictionaries", { name }),
  );

export const useDeleteDictionary = () =>
  useLexiconMutation((id: string) => api.delete(`/pronunciations/dictionaries/${id}`));

export const useCreateEntry = () =>
  useLexiconMutation((input: EntryInput & { dictionary_id: string }) =>
    api.post<LexiconEntry>("/pronunciations", input),
  );

export const useUpdateEntry = () =>
  useLexiconMutation(({ id, ...patch }: Partial<EntryInput> & { id: string }) =>
    api.patch<LexiconEntry>(`/pronunciations/${id}`, patch),
  );

export const useDeleteEntry = () =>
  useLexiconMutation((id: string) => api.delete(`/pronunciations/${id}`));

export const useImportEntries = () =>
  useLexiconMutation(({ dictionaryId, file }: { dictionaryId: string; file: File }) => {
    const form = new FormData();
    form.append("file", file);
    return api.upload<ImportResult>(`/pronunciations/dictionaries/${dictionaryId}/import`, form);
  });

export function useNormalizationPreview() {
  return useMutation({
    mutationFn: (input: { text: string; language: string }) =>
      api.post<NormalizationPreview>("/pronunciations/preview", input),
  });
}
