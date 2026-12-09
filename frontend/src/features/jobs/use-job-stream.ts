"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { jobLabel, jobsKey } from "@/features/jobs/api";
import { buildUrl } from "@/lib/api/client";
import type { Job } from "@/lib/api/types";
import { notify } from "@/stores/toast-store";

export type StreamState = "connecting" | "live" | "polling";

interface JobStreamPayload {
  id: string;
  kind: string;
  status: string;
  stage: string;
  progress: number;
  error: string | null;
  result: Record<string, unknown>;
}

const MAX_SSE_FAILURES = 3;

/** Subscribes to workspace job events; falls back to polling when SSE is unavailable. */
export function useJobStream(enabled: boolean): StreamState {
  const queryClient = useQueryClient();
  const [state, setState] = useState<StreamState>("connecting");
  const failures = useRef(0);
  const announced = useRef(new Set<string>());

  useEffect(() => {
    if (!enabled) return;
    let source: EventSource | null = null;
    let pollTimer: number | undefined;

    const handle = (payload: JobStreamPayload) => {
      queryClient.setQueryData<Job>([...jobsKey, "detail", payload.id], (previous) =>
        previous ? { ...previous, ...payload } : previous,
      );
      void queryClient.invalidateQueries({ queryKey: [...jobsKey, "list"] });
      const key = `${payload.id}:${payload.status}`;
      if (announced.current.has(key)) return;
      if (payload.status === "completed") {
        announced.current.add(key);
        notify({ tone: "success", title: `${jobLabel(payload.kind)} completed` });
        void queryClient.invalidateQueries({ queryKey: ["assets"] });
      } else if (payload.status === "failed") {
        announced.current.add(key);
        notify({
          tone: "danger",
          title: `${jobLabel(payload.kind)} failed`,
          description: payload.error ?? undefined,
        });
      }
    };

    const startPolling = () => {
      setState("polling");
      pollTimer = window.setInterval(() => {
        void queryClient.invalidateQueries({ queryKey: jobsKey });
      }, 5000);
    };

    const connect = () => {
      source = new EventSource(buildUrl("/jobs/stream"), { withCredentials: true });
      source.onopen = () => {
        failures.current = 0;
        setState("live");
      };
      source.addEventListener("job", (event) => {
        try {
          handle(JSON.parse((event as MessageEvent<string>).data) as JobStreamPayload);
        } catch {
          // Ignore malformed events; the next poll or event refreshes state.
        }
      });
      source.onerror = () => {
        failures.current += 1;
        if (failures.current >= MAX_SSE_FAILURES) {
          source?.close();
          startPolling();
        }
      };
    };

    connect();
    return () => {
      source?.close();
      if (pollTimer) window.clearInterval(pollTimer);
    };
  }, [enabled, queryClient]);

  return state;
}
