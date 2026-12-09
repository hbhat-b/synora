"use client";

import { Gauge } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { useAnalyzeAudio, type AnalysisResult } from "@/features/audio/api";
import { useJob } from "@/features/jobs/api";
import { formatTimecode } from "@/lib/utils";

export function AnalysisPanel({ assetId, label }: { assetId: string; label: string }) {
  const analyze = useAnalyzeAudio();
  const [jobId, setJobId] = useState<string | null>(null);
  const job = useJob(jobId);
  const result =
    job.data?.status === "completed" ? (job.data.result as unknown as AnalysisResult) : null;

  return (
    <div className="border-line flex flex-col gap-2 rounded-md border px-3 py-2.5">
      <div className="flex items-center justify-between">
        <span className="text-ink-muted text-xs font-medium">{label}</span>
        <Button
          size="sm"
          variant="ghost"
          loading={analyze.isPending}
          onClick={() => analyze.mutate(assetId, { onSuccess: (created) => setJobId(created.id) })}
        >
          <Gauge /> Measure
        </Button>
      </div>
      {job.data && !result && job.data.status !== "failed" ? <Spinner label="Measuring" /> : null}
      {job.data?.status === "failed" ? <Notice tone="danger">{job.data.error}</Notice> : null}
      {result ? (
        <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
          <dt className="text-ink-subtle">Integrated</dt>
          <dd className="text-ink text-right font-mono">
            {result.loudness.integrated_lufs.toFixed(1)} LUFS
          </dd>
          <dt className="text-ink-subtle">True peak</dt>
          <dd className="text-ink text-right font-mono">
            {result.loudness.true_peak_db.toFixed(1)} dBTP
          </dd>
          <dt className="text-ink-subtle">Loudness range</dt>
          <dd className="text-ink text-right font-mono">
            {result.loudness.loudness_range_lu.toFixed(1)} LU
          </dd>
          <dt className="text-ink-subtle">Silence</dt>
          <dd className="text-ink text-right font-mono">
            {result.silences.length} gaps · {result.silence_seconds.toFixed(1)}s
          </dd>
          {result.silences.slice(0, 4).map((gap) => (
            <dd key={gap.start} className="text-ink-subtle col-span-2 font-mono">
              {formatTimecode(gap.start)} – {formatTimecode(gap.end)}
            </dd>
          ))}
        </dl>
      ) : null}
    </div>
  );
}
