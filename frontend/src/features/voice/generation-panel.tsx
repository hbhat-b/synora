"use client";

import { Download, X } from "lucide-react";
import { useCallback, useRef, useState } from "react";

import { WaveformPlayer, type WaveformHandle } from "@/components/waveform/waveform-player";
import { Button } from "@/components/ui/button";
import { Badge, Notice, ProgressBar } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { useCancelJob, useJob } from "@/features/jobs/api";
import { useGenerate, useGeneration } from "@/features/voice/api";
import { SegmentList } from "@/features/voice/segment-list";
import { useVoiceEditor } from "@/features/voice/store";
import { ApiError, assetContentUrl } from "@/lib/api/client";
import { TERMINAL_JOB_STATUSES } from "@/lib/api/types";
import { formatDuration } from "@/lib/utils";

export function GenerationPanel() {
  const generationId = useVoiceEditor((state) => state.activeGenerationId);
  const jobId = useVoiceEditor((state) => state.activeJobId);
  const setActive = useVoiceEditor((state) => state.setActive);
  const job = useJob(jobId);
  const finished = job.data ? TERMINAL_JOB_STATUSES.has(job.data.status) : !jobId;
  const generation = useGeneration(generationId, finished ? job.data?.status : "pending");
  const cancel = useCancelJob();
  const regenerate = useGenerate();
  const waveform = useRef<WaveformHandle | null>(null);
  const [time, setTime] = useState(0);
  const onReady = useCallback((handle: WaveformHandle) => {
    waveform.current = handle;
  }, []);

  if (!generationId) {
    return (
      <p className="text-ink-subtle text-sm">
        Generated narration appears here with per-sentence timing and regeneration.
      </p>
    );
  }
  const running = job.data && !TERMINAL_JOB_STATUSES.has(job.data.status);
  const data = generation.data;
  const wav = data?.outputs?.find((item) => item.format === "wav");
  const mp3 = data?.outputs?.find((item) => item.format === "mp3");

  const regenerateSegment = (position: number) => {
    if (!data) return;
    regenerate.mutate(
      {
        text: data.display_text,
        provider_id: data.provider_id,
        voice: data.voice_id,
        language: data.language,
        parameters: data.parameters,
        project_id: data.project_id,
        previous_generation_id: data.id,
        title: "",
        regenerate_positions: [position],
        voice_profile_id: data.voice_profile_id,
      },
      { onSuccess: (accepted) => setActive(accepted.generation.id, accepted.job.id) },
    );
  };

  return (
    <div className="flex flex-col gap-5">
      {running && job.data ? (
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-3 text-sm">
            <Spinner className="text-primary-strong" />
            <span className="text-ink flex-1">{job.data.stage}</span>
            <span className="text-ink-muted font-mono text-xs tabular-nums">
              {Math.round(job.data.progress * 100)}%
            </span>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => cancel.mutate(job.data.id)}
              disabled={job.data.cancel_requested}
            >
              <X /> {job.data.cancel_requested ? "Cancelling" : "Cancel"}
            </Button>
          </div>
          <ProgressBar value={job.data.progress} />
        </div>
      ) : null}
      {job.data?.status === "failed" ? (
        <Notice tone="danger" title="Generation failed">
          {job.data.error}
        </Notice>
      ) : null}
      {job.data?.status === "cancelled" ? <Notice title="Generation cancelled" /> : null}
      {regenerate.error instanceof ApiError ? (
        <Notice tone="danger">{regenerate.error.message}</Notice>
      ) : null}
      {data && data.status === "completed" && wav ? (
        <>
          <WaveformPlayer
            src={assetContentUrl(wav.asset_id)}
            onTimeUpdate={setTime}
            onReady={onReady}
          />
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Badge tone="primary">{data.provider_id}</Badge>
            <Badge>{data.voice_id}</Badge>
            <Badge>{data.language}</Badge>
            <span className="text-ink-muted">
              {formatDuration(data.duration_seconds)} audio · {data.inference_seconds?.toFixed(1)}s
              inference
            </span>
            <div className="ml-auto flex gap-2">
              <Button variant="secondary" size="sm" asChild>
                <a href={assetContentUrl(wav.asset_id, true)}>
                  <Download /> WAV
                </a>
              </Button>
              {mp3 ? (
                <Button variant="secondary" size="sm" asChild>
                  <a href={assetContentUrl(mp3.asset_id, true)}>
                    <Download /> MP3
                  </a>
                </Button>
              ) : null}
            </div>
          </div>
          <SegmentList
            segments={data.segments ?? []}
            currentTime={time}
            onSeek={(seconds) => waveform.current?.seekTo(seconds)}
            onRegenerate={regenerateSegment}
            regenerating={regenerate.isPending || Boolean(running)}
          />
        </>
      ) : null}
    </div>
  );
}
