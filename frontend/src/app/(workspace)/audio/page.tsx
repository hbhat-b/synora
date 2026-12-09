"use client";

import { Download, Eye, Wand2 } from "lucide-react";
import { useState } from "react";

import { MediaPlayer } from "@/components/shared/media-player";
import { PageHeader, Section } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Notice, ProgressBar } from "@/components/ui/feedback";
import { Label } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAssets } from "@/features/assets/api";
import { UploadDropzone } from "@/features/assets/upload-dropzone";
import { AnalysisPanel } from "@/features/audio/analysis-panel";
import { usePresets, useRenderAudio } from "@/features/audio/api";
import { OperationEditor } from "@/features/audio/operation-editor";
import { useJob } from "@/features/jobs/api";
import { ApiError, assetContentUrl } from "@/lib/api/client";
import type { AudioOperation } from "@/lib/api/types";
import { TERMINAL_JOB_STATUSES } from "@/lib/api/types";
import { cn } from "@/lib/utils";

export default function AudioStudioPage() {
  const audio = useAssets({ kind: "audio", limit: 100 });
  const presets = usePresets();
  const render = useRenderAudio();
  const [sourceId, setSourceId] = useState("");
  const [operations, setOperations] = useState<AudioOperation[]>([]);
  const [jobId, setJobId] = useState<string | null>(null);
  const [view, setView] = useState<"before" | "after">("before");
  const job = useJob(jobId);
  const resultId = job.data?.status === "completed" ? String(job.data.result.asset_id) : null;
  const running = job.data && !TERMINAL_JOB_STATUSES.has(job.data.status);
  const exported = Boolean(resultId && job.data && !job.data.result.preview);

  const start = (preview: boolean, format: "wav" | "mp3" = "wav") =>
    render.mutate(
      {
        asset_id: sourceId,
        operations,
        format,
        preview,
        preset: null,
        project_id: null,
        title: "",
      },
      {
        onSuccess: (accepted) => {
          setJobId(accepted.job.id);
          setView("after");
        },
      },
    );
  const playing = view === "after" && resultId ? resultId : sourceId;

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="Audio Studio"
        description="Synora Audio — non-destructive editing and enhancement. Originals are never modified."
      />
      <div className="flex min-h-0 flex-1">
        <div className="flex min-w-0 flex-1 flex-col gap-6 overflow-y-auto px-8 py-6">
          <UploadDropzone
            compact
            accept=".wav,.mp3,.m4a,.flac,.ogg"
            onUploaded={(asset) => {
              setSourceId(asset.id);
              setJobId(null);
            }}
          />
          <div className="flex items-end gap-3">
            <div className="flex flex-1 flex-col gap-1.5">
              <Label htmlFor="audio-source">Source audio</Label>
              <Select
                id="audio-source"
                value={sourceId}
                onChange={(e) => {
                  setSourceId(e.target.value);
                  setJobId(null);
                  setView("before");
                }}
              >
                <option value="">Choose audio…</option>
                {audio.data?.items.map((asset) => (
                  <option key={asset.id} value={asset.id}>
                    {asset.original_filename}
                  </option>
                ))}
              </Select>
            </div>
            <div
              role="tablist"
              aria-label="Compare"
              className="border-line flex rounded-md border p-0.5"
            >
              {(["before", "after"] as const).map((option) => (
                <button
                  key={option}
                  role="tab"
                  aria-selected={view === option}
                  disabled={option === "after" && !resultId}
                  onClick={() => setView(option)}
                  className={cn(
                    "h-8 rounded px-3 text-xs capitalize disabled:opacity-40",
                    view === option ? "bg-primary-soft text-ink" : "text-ink-muted",
                  )}
                >
                  {option}
                </button>
              ))}
            </div>
          </div>
          {playing ? (
            <MediaPlayer key={playing} assetId={playing} kind="audio" />
          ) : (
            <p className="text-ink-subtle text-sm">Choose or upload audio to begin.</p>
          )}
          {running && job.data ? (
            <div className="flex flex-col gap-1.5">
              <span className="text-ink-muted text-xs">
                {job.data.stage} · {Math.round(job.data.progress * 100)}%
              </span>
              <ProgressBar value={job.data.progress} />
            </div>
          ) : null}
          {job.data?.status === "failed" ? (
            <Notice tone="danger" title="Render failed">
              {job.data.error}
            </Notice>
          ) : null}
          {render.error instanceof ApiError ? (
            <Notice tone="danger">{render.error.message}</Notice>
          ) : null}
          {exported && resultId ? (
            <Notice title="Export ready">
              <a
                className="text-primary-strong inline-flex items-center gap-1 hover:underline"
                href={assetContentUrl(resultId, true)}
              >
                <Download className="size-3.5" /> Download rendered file
              </a>{" "}
              — saved to Media Assets and linked to its source.
            </Notice>
          ) : null}
          {sourceId ? (
            <Section title="Measurements">
              <div className="grid grid-cols-2 gap-3">
                <AnalysisPanel key={`a-${sourceId}`} assetId={sourceId} label="Before" />
                {resultId ? (
                  <AnalysisPanel key={`b-${resultId}`} assetId={resultId} label="After" />
                ) : null}
              </div>
            </Section>
          ) : null}
        </div>
        <aside className="border-line bg-surface w-96 shrink-0 overflow-y-auto border-l px-5 py-6">
          <Section title="Enhancement preset">
            <Select
              aria-label="Apply preset"
              value=""
              onChange={(e) => {
                const preset = presets.data?.find((item) => item.id === e.target.value);
                if (preset) setOperations(preset.operations);
              }}
            >
              <option value="">Load a preset…</option>
              {presets.data?.map((preset) => (
                <option key={preset.id} value={preset.id}>
                  {preset.name}
                </option>
              ))}
            </Select>
            <p className="text-ink-subtle mt-2 text-xs">
              Presets load real, editable operations below.
            </p>
          </Section>
          <Section title="Operations" className="mt-6">
            <OperationEditor
              operations={operations}
              onChange={setOperations}
              assets={audio.data?.items.filter((a) => a.id !== sourceId) ?? []}
            />
          </Section>
          <div className="mt-6 flex flex-col gap-2">
            <Button
              variant="secondary"
              disabled={!sourceId || !operations.length}
              loading={render.isPending && !running}
              onClick={() => start(true)}
            >
              <Eye /> Render preview
            </Button>
            <div className="grid grid-cols-2 gap-2">
              <Button
                disabled={!sourceId || !operations.length}
                onClick={() => start(false, "wav")}
              >
                <Wand2 /> Export WAV
              </Button>
              <Button
                disabled={!sourceId || !operations.length}
                onClick={() => start(false, "mp3")}
              >
                <Wand2 /> Export MP3
              </Button>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
