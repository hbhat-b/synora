"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError, buildUrl, readCookie, type ApiErrorBody } from "@/lib/api/client";
import type { Asset, Page } from "@/lib/api/types";

export const assetsKey = ["assets"] as const;

export const ACCEPTED_MEDIA = ".wav,.mp3,.m4a,.flac,.ogg,.mp4,.mov,.webm,.png,.jpg,.jpeg,.srt,.vtt";

export interface AssetFilters {
  kind?: string;
  project_id?: string;
  search?: string;
  limit?: number;
  offset?: number;
}

export function useAssets(filters: AssetFilters = {}) {
  return useQuery({
    queryKey: [...assetsKey, "list", filters],
    queryFn: ({ signal }) => api.get<Page<Asset>>("/assets", { limit: 100, ...filters }, signal),
  });
}

export function useAsset(assetId: string | null | undefined) {
  return useQuery({
    queryKey: [...assetsKey, "detail", assetId],
    queryFn: ({ signal }) => api.get<Asset>(`/assets/${assetId}`, undefined, signal),
    enabled: Boolean(assetId),
  });
}

/** Upload with XMLHttpRequest so the UI can show true byte-level progress. */
export function uploadAsset(
  file: File,
  options: { projectId?: string; onProgress?: (fraction: number) => void; signal?: AbortSignal },
): Promise<Asset> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    const form = new FormData();
    form.append("file", file);
    if (options.projectId) form.append("project_id", options.projectId);
    request.open("POST", buildUrl("/assets/upload"));
    request.withCredentials = true;
    const csrf = readCookie("synora_csrf");
    if (csrf) request.setRequestHeader("X-Synora-CSRF", csrf);
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) options.onProgress?.(event.loaded / event.total);
    };
    request.onload = () => {
      const body: unknown = request.responseText ? JSON.parse(request.responseText) : null;
      if (request.status >= 200 && request.status < 300) {
        resolve(body as Asset);
        return;
      }
      const error = (body as Partial<ApiErrorBody> | null)?.error;
      reject(
        new ApiError(
          request.status,
          error?.code ?? "upload_failed",
          error?.message ?? "Upload failed",
          error?.details,
        ),
      );
    };
    request.onerror = () => reject(new ApiError(0, "network_error", "Network error during upload"));
    request.onabort = () => reject(new ApiError(0, "aborted", "Upload cancelled"));
    options.signal?.addEventListener("abort", () => request.abort());
    request.send(form);
  });
}

export function useDeleteAsset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (assetId: string) => api.delete(`/assets/${assetId}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: assetsKey }),
  });
}
