"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import type { Page, Project, ProjectCreate, ProjectUpdate } from "@/lib/api/types";

export const projectsKey = ["projects"] as const;

export interface ProjectFilters {
  search?: string;
  include_archived?: boolean;
  limit?: number;
  offset?: number;
}

export function useProjects(filters: ProjectFilters = {}) {
  return useQuery({
    queryKey: [...projectsKey, "list", filters],
    queryFn: ({ signal }) => api.get<Page<Project>>("/projects", { limit: 50, ...filters }, signal),
  });
}

export function useProject(projectId: string | undefined) {
  return useQuery({
    queryKey: [...projectsKey, "detail", projectId],
    queryFn: ({ signal }) => api.get<Project>(`/projects/${projectId}`, undefined, signal),
    enabled: Boolean(projectId),
  });
}

function useProjectMutation<TVariables>(mutationFn: (variables: TVariables) => Promise<unknown>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: projectsKey }),
  });
}

export function useCreateProject() {
  return useProjectMutation((payload: ProjectCreate) => api.post<Project>("/projects", payload));
}

export function useUpdateProject() {
  return useProjectMutation(({ id, ...payload }: ProjectUpdate & { id: string }) =>
    api.patch<Project>(`/projects/${id}`, payload),
  );
}

export function useDuplicateProject() {
  return useProjectMutation((id: string) => api.post<Project>(`/projects/${id}/duplicate`));
}

export function useDeleteProject() {
  return useProjectMutation((id: string) => api.delete(`/projects/${id}`));
}
