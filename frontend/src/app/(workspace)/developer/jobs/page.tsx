"use client";

import { useState } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { JobList } from "@/features/jobs/job-list";
import { cn } from "@/lib/utils";

const FILTERS = ["", "queued", "running", "completed", "failed", "cancelled"];

export default function JobMonitorPage() {
  const [status, setStatus] = useState("");
  return (
    <div>
      <PageHeader
        title="Job Monitor"
        description="Real progress, failures and cancellation for background work."
      />
      <div className="flex max-w-4xl flex-col gap-5 px-8 py-6">
        <div role="tablist" aria-label="Filter by status" className="flex gap-1">
          {FILTERS.map((value) => (
            <button
              key={value || "all"}
              role="tab"
              aria-selected={status === value}
              onClick={() => setStatus(value)}
              className={cn(
                "h-7 rounded-md px-2.5 text-xs capitalize",
                status === value
                  ? "bg-surface-raised text-ink syn-hairline"
                  : "text-ink-muted hover:text-ink",
              )}
            >
              {value || "All"}
            </button>
          ))}
        </div>
        <JobList filters={{ status: status || undefined }} />
      </div>
    </div>
  );
}
