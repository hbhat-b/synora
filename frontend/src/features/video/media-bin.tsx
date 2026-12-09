"use client";

import { Captions, Image as ImageIcon, Music, Plus, Type } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { useAssets } from "@/features/assets/api";
import { UploadDropzone } from "@/features/assets/upload-dropzone";
import { addMediaClip } from "@/features/video/edits";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import type { Asset, SubtitleTrack } from "@/lib/api/types";
import { formatDuration } from "@/lib/utils";
import { newId, useTimelineStore } from "@/stores/timeline-store";

function AssetRow({ asset }: { asset: Asset }) {
  const { apply, playhead, select } = useTimelineStore();
  const add = (kind: "narration" | "music") =>
    apply((draft) => {
      const selection = addMediaClip(draft, kind, asset.id, asset.duration_seconds ?? 0, playhead);
      if (selection) select(selection);
    });
  const addImage = () =>
    apply((draft) => {
      const track = draft.tracks.find((item) => item.kind === "image_overlay");
      if (!track) return;
      const id = newId("img");
      track.clips = [
        ...(track.clips ?? []),
        {
          type: "image",
          id,
          asset_id: asset.id,
          timeline_start: playhead,
          duration: 3,
          x: 0.7,
          y: 0.05,
          width: 0.25,
          opacity: 1,
        },
      ];
      select({ trackId: track.id, clipId: id });
    });
  return (
    <li className="flex items-center gap-2 px-2 py-1.5 text-xs">
      <span className="text-ink min-w-0 flex-1 truncate" title={asset.original_filename}>
        {asset.original_filename}
      </span>
      <span className="text-ink-subtle">
        {asset.kind === "image" ? "img" : formatDuration(asset.duration_seconds)}
      </span>
      {asset.kind === "audio" ? (
        <>
          <Button
            size="icon"
            variant="ghost"
            className="size-6"
            aria-label={`Add ${asset.original_filename} as narration`}
            title="Add as narration"
            onClick={() => add("narration")}
          >
            <Plus />
          </Button>
          <Button
            size="icon"
            variant="ghost"
            className="size-6"
            aria-label={`Add ${asset.original_filename} as music`}
            title="Add as music"
            onClick={() => add("music")}
          >
            <Music />
          </Button>
        </>
      ) : (
        <Button
          size="icon"
          variant="ghost"
          className="size-6"
          aria-label={`Add ${asset.original_filename} as overlay`}
          title="Add as overlay"
          onClick={addImage}
        >
          <ImageIcon />
        </Button>
      )}
    </li>
  );
}

export function MediaBin({ projectId }: { projectId: string }) {
  const audio = useAssets({ kind: "audio", limit: 100 });
  const images = useAssets({ kind: "image", limit: 100 });
  const subtitles = useQuery({
    queryKey: ["subtitles", "tracks"],
    queryFn: ({ signal }) => api.get<SubtitleTrack[]>("/subtitles/tracks", undefined, signal),
  });
  const { apply, playhead, select } = useTimelineStore();

  const addText = () =>
    apply((draft) => {
      const track = draft.tracks.find((item) => item.kind === "text_overlay");
      if (!track) return;
      const id = newId("text");
      track.clips = [
        ...(track.clips ?? []),
        {
          type: "text",
          id,
          text: "Title",
          timeline_start: playhead,
          duration: 3,
          x: 0.05,
          y: 0.05,
          font_size: 42,
          color: "#F8FAFC",
          background: "#0B1020",
          background_opacity: 0.6,
        },
      ];
      select({ trackId: track.id, clipId: id });
    });
  const addCaptions = (trackId: string) =>
    apply((draft) => {
      const track = draft.tracks.find((item) => item.kind === "subtitles");
      if (!track) return;
      const id = newId("subs");
      track.clips = [{ type: "subtitles", id, subtitle_track_id: trackId, burn_in: true }];
      select({ trackId: track.id, clipId: id });
    });

  return (
    <div className="flex flex-col gap-4">
      <UploadDropzone
        compact
        projectId={projectId}
        accept=".wav,.mp3,.m4a,.flac,.ogg,.png,.jpg,.jpeg"
      />
      <ul className="divide-line border-line max-h-64 divide-y overflow-y-auto rounded-md border">
        {[...(audio.data?.items ?? []), ...(images.data?.items ?? [])].map((asset) => (
          <AssetRow key={asset.id} asset={asset} />
        ))}
      </ul>
      <Button size="sm" variant="secondary" onClick={addText}>
        <Type /> Add text overlay at playhead
      </Button>
      <div className="flex flex-col gap-1.5">
        <span className="text-ink-muted flex items-center gap-1.5 text-xs">
          <Captions className="size-3.5" /> Captions
        </span>
        <Select
          aria-label="Attach subtitle track"
          className="h-8 text-xs"
          value=""
          onChange={(e) => e.target.value && addCaptions(e.target.value)}
        >
          <option value="">Attach a subtitle track…</option>
          {subtitles.data?.map((track) => (
            <option key={track.id} value={track.id}>
              {track.name}
            </option>
          ))}
        </Select>
      </div>
    </div>
  );
}
