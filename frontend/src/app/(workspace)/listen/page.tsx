"use client";

import { X } from "lucide-react";
import { useCallback, useRef, useState } from "react";

import { MediaPlayer, type MediaHandle } from "@/components/shared/media-player";
import { PageHeader, Section } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Badge, Notice, ProgressBar } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { useAsset } from "@/features/assets/api";
import { useCancelJob, useJob } from "@/features/jobs/api";
import { useTranscription, useTranscriptions } from "@/features/transcription/api";
import { TranscribeForm } from "@/features/transcription/transcribe-form";
import { SpeakerNames, TranscriptEditor } from "@/features/transcription/transcript-editor";
import { TranscriptToolbar } from "@/features/transcription/transcript-toolbar";
import { TERMINAL_JOB_STATUSES } from "@/lib/api/types";
import { cn, formatDuration, formatRelative } from "@/lib/utils";

export default function ListenPage() {
  const [activeId, setActiveId] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [time, setTime] = useState(0);
  const player = useRef<MediaHandle | null>(null);
  const job = useJob(jobId);
  const cancel = useCancelJob();
  const finished = !jobId || (job.data ? TERMINAL_JOB_STATUSES.has(job.data.status) : false);
  const transcription = useTranscription(
    activeId,
    finished ? (job.data?.status ?? "loaded") : "pending",
  );
  const asset = useAsset(transcription.data?.asset_id);
  const history = useTranscriptions();
  const onReady = useCallback((handle: MediaHandle) => {
    player.current = handle;
  }, []);
  const running = job.data && !TERMINAL_JOB_STATUSES.has(job.data.status);
  const data = transcription.data;

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="Speech to Text"
        description="Synora Listen — timestamped, editable transcripts from audio or video."
      />
      <div className="flex min-h-0 flex-1">
        <aside className="border-line w-80 shrink-0 overflow-y-auto border-r px-5 py-6">
          <TranscribeForm
            onStarted={(accepted) => {
              setActiveId(accepted.transcription.id);
              setJobId(accepted.job.id);
            }}
          />
          <Section title="Recent transcripts" className="mt-8">
            <ul className="flex flex-col gap-px">
              {history.data?.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setActiveId(item.id);
                      setJobId(null);
                    }}
                    className={cn(
                      "flex w-full flex-col rounded-md px-2 py-1.5 text-left text-xs",
                      item.id === activeId ? "bg-primary-soft" : "hover:bg-surface-raised",
                    )}
                  >
                    <span className="text-ink">
                      {item.language ?? "…"} · {formatDuration(item.duration_seconds)} ·{" "}
                      {item.provider_id}
                    </span>
                    <span className="text-ink-subtle">
                      {item.status} · {formatRelative(item.created_at)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </Section>
        </aside>
        <div className="flex min-w-0 flex-1 flex-col gap-5 overflow-y-auto px-8 py-6">
          {running && job.data ? (
            <div className="flex flex-col gap-2">
              <div className="flex items-center gap-3 text-sm">
                <Spinner className="text-primary-strong" />
                <span className="text-ink flex-1">{job.data.stage}</span>
                <span className="text-ink-muted font-mono text-xs">
                  {Math.round(job.data.progress * 100)}%
                </span>
                <Button size="sm" variant="ghost" onClick={() => cancel.mutate(job.data.id)}>
                  <X /> Cancel
                </Button>
              </div>
              <ProgressBar value={job.data.progress} />
            </div>
          ) : null}
          {job.data?.status === "failed" ? (
            <Notice tone="danger" title="Transcription failed">
              {job.data.error}
            </Notice>
          ) : null}
          {!activeId ? (
            <p className="text-ink-subtle text-sm">
              Upload or choose media, then start a transcription.
            </p>
          ) : null}
          {data && data.status === "completed" ? (
            <>
              {asset.data ? (
                <MediaPlayer
                  assetId={asset.data.id}
                  kind={asset.data.kind}
                  onTimeUpdate={setTime}
                  onReady={onReady}
                />
              ) : null}
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <Badge tone="primary">{data.language}</Badge>
                {data.language_probability !== null ? (
                  <Badge>detected {Math.round(data.language_probability * 100)}%</Badge>
                ) : null}
                <Badge>{data.timestamp_precision.replace("_", " ")} timestamps</Badge>
                <span className="text-ink-muted">
                  {formatDuration(data.duration_seconds)} · {data.inference_seconds?.toFixed(1)}s
                  processing
                </span>
              </div>
              {data.alignment_note ? (
                <p className="text-ink-subtle text-xs">{data.alignment_note}</p>
              ) : null}
              <TranscriptToolbar transcription={data} />
              <SpeakerNames transcription={data} />
              <TranscriptEditor
                transcription={data}
                currentTime={time}
                onSeek={(seconds) => player.current?.seekTo(seconds)}
              />
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
