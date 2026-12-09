"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import type { Job, JobEvent, Page } from "@/lib/api/types";
import { TERMINAL_JOB_STATUSES } from "@/lib/api/types";

export const jobsKey = ["jobs"] as const;

export interface JobFilters {
  status?: string;
  kind?: string;
  project_id?: string;
  limit?: number;
  offset?: number;
}

export function useJobs(filters: JobFilters = {}, options: { poll?: boolean } = {}) {
  return useQuery({
    queryKey: [...jobsKey, "list", filters],
    queryFn: ({ signal }) => api.get<Page<Job>>("/jobs", { limit: 50, ...filters }, signal),
    refetchInterval: options.poll ? 5000 : false,
  });
}

export function useJob(jobId: string | null | undefined) {
  return useQuery({
    queryKey: [...jobsKey, "detail", jobId],
    queryFn: ({ signal }) => api.get<Job>(`/jobs/${jobId}`, undefined, signal),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && TERMINAL_JOB_STATUSES.has(status) ? false : 3000;
    },
  });
}

export function useJobEvents(jobId: string | null | undefined) {
  return useQuery({
    queryKey: [...jobsKey, "events", jobId],
    queryFn: ({ signal }) => api.get<JobEvent[]>(`/jobs/${jobId}/events`, undefined, signal),
    enabled: Boolean(jobId),
  });
}

export function useCancelJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (jobId: string) => api.post<Job>(`/jobs/${jobId}/cancel`),
    onSuccess: (job) => {
      queryClient.setQueryData([...jobsKey, "detail", job.id], job);
      void queryClient.invalidateQueries({ queryKey: [...jobsKey, "list"] });
    },
  });
}

export function jobLabel(kind: string): string {
  return kind
    .split(/[._]/)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}
