"use client";

import { ListChecks, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Badge, EmptyState, Notice, ProgressBar } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { jobLabel, useCancelJob, useJobs, type JobFilters } from "@/features/jobs/api";
import type { Job } from "@/lib/api/types";
import { TERMINAL_JOB_STATUSES } from "@/lib/api/types";
import { formatRelative } from "@/lib/utils";

const STATUS_TONES = {
  queued: "neutral",
  running: "primary",
  completed: "success",
  failed: "danger",
  cancelled: "warning",
} as const;

export function JobStatusBadge({ status }: { status: string }) {
  const tone = STATUS_TONES[status as keyof typeof STATUS_TONES] ?? "neutral";
  return <Badge tone={tone}>{status}</Badge>;
}

function JobItem({ job, compact }: { job: Job; compact: boolean }) {
  const cancel = useCancelJob();
  const active = !TERMINAL_JOB_STATUSES.has(job.status);
  return (
    <li className="flex flex-col gap-2 px-4 py-3">
      <div className="flex items-center gap-3 text-sm">
        <span className="text-ink min-w-0 flex-1 truncate font-medium">{jobLabel(job.kind)}</span>
        <JobStatusBadge status={job.status} />
        {active && !compact ? (
          <Button
            variant="ghost"
            size="sm"
            loading={cancel.isPending}
            disabled={job.cancel_requested}
            onClick={() => cancel.mutate(job.id)}
          >
            <X /> {job.cancel_requested ? "Cancelling" : "Cancel"}
          </Button>
        ) : null}
      </div>
      {active ? (
        <div className="flex items-center gap-3">
          <ProgressBar value={job.progress} className="flex-1" />
          <span className="text-ink-muted w-10 text-right text-xs tabular-nums">
            {Math.round(job.progress * 100)}%
          </span>
        </div>
      ) : null}
      <div className="text-ink-subtle flex gap-3 text-xs">
        <span>{job.stage}</span>
        <span>·</span>
        <span>{formatRelative(job.created_at)}</span>
      </div>
      {job.error ? <p className="text-danger text-xs break-words">{job.error}</p> : null}
    </li>
  );
}

export function JobList({ filters, compact = false }: { filters: JobFilters; compact?: boolean }) {
  const jobs = useJobs(filters);
  if (jobs.isPending) return <Spinner label="Loading jobs" />;
  if (jobs.isError) return <Notice tone="danger">Jobs could not be loaded.</Notice>;
  if (jobs.data.items.length === 0) {
    return compact ? (
      <p className="text-ink-subtle text-sm">Nothing is processing right now.</p>
    ) : (
      <EmptyState
        icon={<ListChecks />}
        title="No jobs"
        description="Background work such as generation, transcription and rendering appears here."
      />
    );
  }
  return (
    <ul className="divide-line border-line divide-y rounded-lg border">
      {jobs.data.items.map((job) => (
        <JobItem key={job.id} job={job} compact={compact} />
      ))}
    </ul>
  );
}
