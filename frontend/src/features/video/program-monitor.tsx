"use client";

import { useEffect, useMemo, useRef } from "react";

import { assetContentUrl } from "@/lib/api/client";
import type { MediaClip } from "@/lib/api/types";
import { formatTimecode } from "@/lib/utils";
import { clipDuration, documentDuration, useTimelineStore } from "@/stores/timeline-store";

/** Shows the source frame under the playhead; composed output is checked with preview renders. */
export function ProgramMonitor({ previewAssetId }: { previewAssetId: string | null }) {
  const { document, playhead } = useTimelineStore();
  const video = useRef<HTMLVideoElement>(null);
  const active = useMemo(() => {
    const track = document?.tracks.find((item) => item.kind === "video");
    const clips = (track?.clips ?? []).filter(
      (clip): clip is MediaClip & { type: "media" } => clip.type === "media",
    );
    const clip = clips.find(
      (item) =>
        playhead >= item.timeline_start && playhead < item.timeline_start + clipDuration(item, 0),
    );
    if (!clip) return null;
    const offset = Math.min(playhead - clip.timeline_start, clip.source_end - clip.source_start);
    return { assetId: clip.asset_id, time: clip.source_start + offset };
  }, [document, playhead]);

  useEffect(() => {
    if (video.current && active) video.current.currentTime = active.time;
  }, [active]);

  if (previewAssetId) {
    return (
      <video
        key={previewAssetId}
        src={assetContentUrl(previewAssetId)}
        controls
        className="aspect-video w-full rounded-md bg-black"
        aria-label="Rendered preview"
      />
    );
  }
  return (
    <div className="flex flex-col gap-1.5">
      {active ? (
        <video
          ref={video}
          src={assetContentUrl(active.assetId)}
          muted
          preload="auto"
          className="aspect-video w-full rounded-md bg-black"
          aria-label="Source frame at playhead"
        />
      ) : (
        <div className="text-ink-subtle flex aspect-video w-full items-center justify-center rounded-md bg-black text-xs">
          No video at playhead
        </div>
      )}
      <p className="text-ink-subtle font-mono text-xs">
        {formatTimecode(playhead)} / {formatTimecode(documentDuration(document))} · source frame
        (overlays, captions and audio mix appear in rendered previews)
      </p>
    </div>
  );
}
