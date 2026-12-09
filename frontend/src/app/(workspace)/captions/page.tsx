"use client";

import { Captions, Download, Upload } from "lucide-react";
import { useRef, useState } from "react";

import { PageHeader, Section } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState, Notice } from "@/components/ui/feedback";
import { Select } from "@/components/ui/select";
import { useAssets } from "@/features/assets/api";
import {
  exportCaptionsUrl,
  useGenerateCaptions,
  useImportCaptions,
  useRemoveStreams,
  useSubtitleTrack,
  useSubtitleTracks,
} from "@/features/captions/api";
import { CueEditor } from "@/features/captions/cue-editor";
import { StylePanel } from "@/features/captions/style-panel";
import { useJob } from "@/features/jobs/api";
import { useTranscriptions } from "@/features/transcription/api";
import { useGenerations } from "@/features/voice/api";
import { ApiError } from "@/lib/api/client";
import { cn, formatDuration } from "@/lib/utils";

export default function SubtitleStudioPage() {
  const tracks = useSubtitleTracks();
  const transcriptions = useTranscriptions();
  const generations = useGenerations();
  const videos = useAssets({ kind: "video", limit: 100 });
  const generate = useGenerateCaptions();
  const importer = useImportCaptions();
  const remove = useRemoveStreams();
  const [selected, setSelected] = useState<string | null>(null);
  const [removalJob, setRemovalJob] = useState<string | null>(null);
  const removal = useJob(removalJob);
  const track = useSubtitleTrack(selected);
  const fileInput = useRef<HTMLInputElement>(null);
  const error = generate.error ?? importer.error ?? remove.error;
  const withStreams =
    videos.data?.items.filter((asset) =>
      ((asset.media_info.streams as { codec_type: string }[] | undefined) ?? []).some(
        (s) => s.codec_type === "subtitle",
      ),
    ) ?? [];

  const fromSource = (value: string) => {
    const [source, id] = value.split(":") as ["transcription" | "speech_generation", string];
    generate.mutate(
      {
        source,
        source_id: id,
        name: source === "transcription" ? "Transcript captions" : "Narration captions",
      },
      { onSuccess: (created) => setSelected(created.id) },
    );
  };

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="Subtitle Studio"
        description="Synora Captions — captions from final narration, keeping the written terminology."
      />
      <div className="flex min-h-0 flex-1">
        <aside className="border-line flex w-72 shrink-0 flex-col gap-4 overflow-y-auto border-r px-4 py-5">
          <Select
            aria-label="Generate captions from"
            value=""
            onChange={(e) => e.target.value && fromSource(e.target.value)}
          >
            <option value="">Generate from…</option>
            <optgroup label="Narration (written display text)">
              {generations.data
                ?.filter((g) => g.status === "completed")
                .map((g) => (
                  <option key={g.id} value={`speech_generation:${g.id}`}>
                    {g.display_text.slice(0, 40)} · {formatDuration(g.duration_seconds)}
                  </option>
                ))}
            </optgroup>
            <optgroup label="Transcripts">
              {transcriptions.data
                ?.filter((t) => t.status === "completed")
                .map((t) => (
                  <option key={t.id} value={`transcription:${t.id}`}>
                    {t.language} · {formatDuration(t.duration_seconds)} · v{t.current_version}
                  </option>
                ))}
            </optgroup>
          </Select>
          <input
            ref={fileInput}
            type="file"
            accept=".srt,.vtt"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) importer.mutate(file, { onSuccess: (created) => setSelected(created.id) });
              e.target.value = "";
            }}
          />
          <Button
            variant="secondary"
            size="sm"
            onClick={() => fileInput.current?.click()}
            loading={importer.isPending}
          >
            <Upload /> Import SRT / VTT
          </Button>
          {error instanceof ApiError ? <Notice tone="danger">{error.message}</Notice> : null}
          <ul className="flex flex-col gap-px" aria-label="Subtitle tracks">
            {tracks.data?.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => setSelected(item.id)}
                  className={cn(
                    "flex w-full flex-col rounded-md px-2 py-1.5 text-left text-xs",
                    item.id === selected ? "bg-primary-soft" : "hover:bg-surface-raised",
                  )}
                >
                  <span className="text-ink">{item.name}</span>
                  <span className="text-ink-subtle">
                    {item.source} · {item.language}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <Section title="Remove embedded subtitles" className="mt-4">
            <Select
              aria-label="Video with subtitle streams"
              value=""
              onChange={(e) =>
                e.target.value &&
                remove.mutate(e.target.value, { onSuccess: (job) => setRemovalJob(job.id) })
              }
            >
              <option value="">
                {withStreams.length ? "Choose video…" : "No videos with subtitle streams"}
              </option>
              {withStreams.map((asset) => (
                <option key={asset.id} value={asset.id}>
                  {asset.original_filename}
                </option>
              ))}
            </Select>
            {removal.data?.status === "completed" ? (
              <p className="text-teal mt-2 text-xs">
                Subtitle streams removed without re-encoding; new asset saved.
              </p>
            ) : null}
            <p className="text-ink-subtle mt-2 text-xs">
              Captions burned into pixels need region-based removal (planned for phase 7).
            </p>
          </Section>
        </aside>
        <div className="flex min-w-0 flex-1 flex-col gap-4 overflow-y-auto px-8 py-6">
          {track.data ? (
            <>
              <div className="flex items-center gap-2">
                <h2 className="text-ink flex-1 text-base font-medium">{track.data.name}</h2>
                {(["srt", "vtt", "ass"] as const).map((format) => (
                  <Button key={format} size="sm" variant="secondary" asChild>
                    <a href={exportCaptionsUrl(track.data.id, format)}>
                      <Download /> {format.toUpperCase()}
                    </a>
                  </Button>
                ))}
              </div>
              <CueEditor key={`${track.data.id}-${track.data.updated_at}`} track={track.data} />
            </>
          ) : (
            <EmptyState
              icon={<Captions />}
              title="No track selected"
              description="Generate captions from a narration or transcript, or import a file."
            />
          )}
        </div>
        {track.data ? (
          <aside className="border-line bg-surface w-80 shrink-0 overflow-y-auto border-l px-5 py-6">
            <Section title="Style">
              <StylePanel key={track.data.id} track={track.data} />
            </Section>
          </aside>
        ) : null}
      </div>
    </div>
  );
}
