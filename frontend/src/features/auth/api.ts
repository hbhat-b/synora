"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { api, ApiError } from "@/lib/api/client";
import type { CurrentUser, SessionResponse, SetupStatus } from "@/lib/api/types";

export const sessionKey = ["auth", "me"] as const;

export const signInSchema = z.object({
  email: z.email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

export const setupSchema = z
  .object({
    display_name: z.string().trim().min(1, "Name is required").max(120),
    workspace_name: z.string().trim().min(1, "Workspace name is required").max(120),
    email: z.email("Enter a valid email address"),
    password: z
      .string()
      .min(12, "Use at least 12 characters")
      .regex(/[a-z]/, "Include a lower-case letter")
      .regex(/[A-Z]/, "Include an upper-case letter")
      .regex(/\d/, "Include a digit"),
    confirm: z.string(),
  })
  .refine((values) => values.password === values.confirm, {
    message: "Passwords do not match",
    path: ["confirm"],
  });

export type SignInValues = z.infer<typeof signInSchema>;
export type SetupValues = z.infer<typeof setupSchema>;

export function useSession() {
  return useQuery({
    queryKey: sessionKey,
    queryFn: async () => {
      try {
        return await api.get<CurrentUser>("/auth/me");
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    staleTime: 60_000,
  });
}

export function useSetupStatus() {
  return useQuery({
    queryKey: ["auth", "setup"],
    queryFn: () => api.get<SetupStatus>("/auth/setup"),
  });
}

export function useSignIn() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (values: SignInValues) => api.post<SessionResponse>("/auth/login", values),
    onSuccess: (session) => queryClient.setQueryData(sessionKey, session.user),
  });
}

export function useCreateOwner() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ confirm: _confirm, ...values }: SetupValues) =>
      api.post<SessionResponse>("/auth/register", values),
    onSuccess: (session) => queryClient.setQueryData(sessionKey, session.user),
  });
}

export function useSignOut() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.post("/auth/logout"),
    onSettled: () => {
      queryClient.setQueryData(sessionKey, null);
      queryClient.clear();
    },
  });
}

export function hasPermission(user: CurrentUser | null | undefined, permission: string): boolean {
  return Boolean(user?.permissions.includes(permission));
}
