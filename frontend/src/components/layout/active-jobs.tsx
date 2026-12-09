"use client";

import Link from "next/link";

import { useJobs } from "@/features/jobs/api";
import { useJobStream } from "@/features/jobs/use-job-stream";
import { cn } from "@/lib/utils";

export function ActiveJobsIndicator() {
  const stream = useJobStream(true);
  const running = useJobs({ status: "running", limit: 1 }, { poll: stream === "polling" });
  const queued = useJobs({ status: "queued", limit: 1 }, { poll: stream === "polling" });
  const active = (running.data?.total ?? 0) + (queued.data?.total ?? 0);

  return (
    <Link
      href="/developer/jobs"
      className="text-ink-muted hover:bg-surface-raised hover:text-ink flex h-8 items-center gap-2 rounded-md px-2.5 text-xs"
      title={stream === "live" ? "Live job updates connected" : "Job updates via polling"}
    >
      <span
        aria-hidden
        className={cn(
          "size-1.5 rounded-full",
          stream === "live" ? "bg-teal" : stream === "polling" ? "bg-warning" : "bg-ink-subtle",
        )}
      />
      {active > 0 ? `${active} active job${active === 1 ? "" : "s"}` : "No active jobs"}
    </Link>
  );
}
