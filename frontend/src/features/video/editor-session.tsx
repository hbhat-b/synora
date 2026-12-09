"use client";

import { Download, Eye, Redo2, Save, Undo2, ZoomIn, ZoomOut } from "lucide-react";
import { useEffect, useState } from "react";

import { Section } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Notice, ProgressBar } from "@/components/ui/feedback";
import { Select } from "@/components/ui/select";
import { useJob } from "@/features/jobs/api";
import { useRenderVideo, useSaveTimeline, type RenderPresetName } from "@/features/video/api";
import { ClipInspector } from "@/features/video/clip-inspector";
import { removeClip, rippleVideo, splitClip } from "@/features/video/edits";
import { MediaBin } from "@/features/video/media-bin";
import { ProgramMonitor } from "@/features/video/program-monitor";
import { TimelineView } from "@/features/video/timeline-view";
import { ApiError, assetContentUrl } from "@/lib/api/client";
import { TERMINAL_JOB_STATUSES, type Timeline } from "@/lib/api/types";
import { useTimelineStore } from "@/stores/timeline-store";

const AUTOSAVE_MS = 2500;

export function EditorSession({ timeline }: { timeline: Timeline }) {
  const store = useTimelineStore();
  const save = useSaveTimeline();
  const render = useRenderVideo();
  const [preset, setPreset] = useState<RenderPresetName>("original");
  const [jobId, setJobId] = useState<string | null>(null);
  const job = useJob(jobId);
  const result = job.data?.status === "completed" ? job.data.result : null;
  const running = job.data && !TERMINAL_JOB_STATUSES.has(job.data.status);
  const { document, dirty, version, timelineId } = store;

  useEffect(() => {
    if (!dirty || !document || !timelineId || save.isPending) return;
    const timer = window.setTimeout(() => {
      save.mutate(
        { id: timelineId, document, expected_version: version, autosave: true },
        { onSuccess: (saved) => store.markSaved(saved.current_version) },
      );
    }, AUTOSAVE_MS);
    return () => window.clearTimeout(timer);
  }, [dirty, document, timelineId, version, save, store]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement;
      if (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      const state = useTimelineStore.getState();
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") {
        event.preventDefault();
        if (event.shiftKey) state.redo();
        else state.undo();
      } else if (event.key === "s" && state.selection) {
        state.apply((draft) => {
          splitClip(draft, state.selection!, state.playhead);
        });
      } else if (event.key === "Delete" && state.selection) {
        state.apply((draft) => {
          removeClip(draft, state.selection!);
          rippleVideo(draft);
        });
        state.select(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const saveVersion = () =>
    document &&
    timelineId &&
    save.mutate(
      {
        id: timelineId,
        document,
        expected_version: version,
        autosave: false,
        note: "Saved from Video Studio",
      },
      { onSuccess: (saved) => store.markSaved(saved.current_version) },
    );
  const start = (preview: boolean) =>
    timelineId &&
    render.mutate(
      { timeline_id: timelineId, preset: preview ? "original" : preset, preview },
      { onSuccess: (created) => setJobId(created.id) },
    );
  const error = save.error ?? render.error;
  const previewId = result && result.preview ? String(result.asset_id) : null;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex min-h-0 flex-1">
        <aside className="border-line w-72 shrink-0 overflow-y-auto border-r px-4 py-4">
          <MediaBin projectId={timeline.project_id} />
        </aside>
        <div className="flex min-w-0 flex-1 flex-col gap-3 overflow-y-auto px-6 py-4">
          <ProgramMonitor previewAssetId={previewId} />
          {running && job.data ? (
            <div className="flex flex-col gap-1">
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
          {error instanceof ApiError ? (
            <Notice tone="danger">
              {error.status === 409
                ? "This timeline changed elsewhere. Reload to continue."
                : error.message}
            </Notice>
          ) : null}
          {result && !result.preview ? (
            <Notice title={`Export ready · ${result.width}×${result.height}`}>
              <a
                className="text-primary-strong hover:underline"
                href={assetContentUrl(String(result.asset_id), true)}
              >
                <Download className="inline size-3.5" /> Download MP4
              </a>
            </Notice>
          ) : null}
        </div>
        <aside className="border-line bg-surface w-80 shrink-0 overflow-y-auto border-l px-5 py-4">
          <Section title="Inspector">
            <ClipInspector />
          </Section>
          <Section title="Render" className="mt-6">
            <div className="flex flex-col gap-2">
              <Button variant="secondary" onClick={() => start(true)} disabled={Boolean(running)}>
                <Eye /> Render preview (480p)
              </Button>
              <Select
                aria-label="Export preset"
                value={preset}
                onChange={(e) => setPreset(e.target.value as RenderPresetName)}
              >
                <option value="original">
                  Original quality ({document?.width}×{document?.height})
                </option>
                <option value="1080p">1080p (aspect preserved)</option>
                <option value="720p">720p (aspect preserved)</option>
              </Select>
              <Button onClick={() => start(false)} disabled={Boolean(running)}>
                <Download /> Export MP4
              </Button>
            </div>
          </Section>
        </aside>
      </div>
      <div className="border-line border-t">
        <div className="flex items-center gap-1 px-3 py-1.5">
          <Button
            size="icon"
            variant="ghost"
            aria-label="Undo"
            onClick={store.undo}
            disabled={!store.past.length}
          >
            <Undo2 />
          </Button>
          <Button
            size="icon"
            variant="ghost"
            aria-label="Redo"
            onClick={store.redo}
            disabled={!store.future.length}
          >
            <Redo2 />
          </Button>
          <Button
            size="icon"
            variant="ghost"
            aria-label="Zoom out"
            onClick={() => store.setZoom(store.zoom / 1.5)}
          >
            <ZoomOut />
          </Button>
          <Button
            size="icon"
            variant="ghost"
            aria-label="Zoom in"
            onClick={() => store.setZoom(store.zoom * 1.5)}
          >
            <ZoomIn />
          </Button>
          <span className="text-ink-subtle ml-2 text-xs">
            {save.isPending ? "Saving…" : dirty ? "Unsaved changes" : `Saved · version ${version}`}{" "}
            · S split · Del delete · Ctrl+Z undo
          </span>
          <Button
            size="sm"
            variant="secondary"
            className="ml-auto"
            onClick={saveVersion}
            loading={save.isPending}
          >
            <Save /> Save version
          </Button>
        </div>
        <div className="max-h-80 overflow-y-auto">
          <TimelineView />
        </div>
      </div>
    </div>
  );
}
