"use client";

import { ArrowLeft, ArrowRight, Scissors, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { moveVideoClip, removeClip, rippleVideo, splitClip } from "@/features/video/edits";
import { findClip, useTimelineStore } from "@/stores/timeline-store";

type NumericKey =
  | "source_start"
  | "source_end"
  | "timeline_start"
  | "hold_seconds"
  | "volume"
  | "duration"
  | "x"
  | "y"
  | "width"
  | "opacity"
  | "font_size"
  | "time";

const FIELDS: Record<string, [NumericKey, string, number][]> = {
  media: [
    ["source_start", "Source in (s)", 0.04],
    ["source_end", "Source out (s)", 0.04],
    ["timeline_start", "Start on timeline (s)", 0.04],
    ["hold_seconds", "Freeze last frame (s)", 0.1],
    ["volume", "Volume", 0.05],
  ],
  image: [
    ["timeline_start", "Start (s)", 0.1],
    ["duration", "Duration (s)", 0.1],
    ["x", "X (0–1)", 0.01],
    ["y", "Y (0–1)", 0.01],
    ["width", "Width (0–1)", 0.01],
    ["opacity", "Opacity", 0.05],
  ],
  text: [
    ["timeline_start", "Start (s)", 0.1],
    ["duration", "Duration (s)", 0.1],
    ["x", "X (0–1)", 0.01],
    ["y", "Y (0–1)", 0.01],
    ["font_size", "Font size", 1],
  ],
  marker: [["time", "Time (s)", 0.04]],
  subtitles: [],
};

export function ClipInspector() {
  const { document, selection, playhead, apply, select } = useTimelineStore();
  const found = findClip(document, selection);
  if (!found || !selection) {
    return (
      <p className="text-ink-subtle text-sm">
        Select a clip on the timeline to edit its properties.
      </p>
    );
  }
  const { track, clip } = found;
  const values = clip as unknown as Record<string, number | string | boolean>;
  const update = (patch: Partial<Record<string, unknown>>) =>
    apply((draft) => {
      const target = draft.tracks
        .find((t) => t.id === track.id)
        ?.clips?.find((c) => c.id === clip.id);
      if (target) Object.assign(target, patch);
      if (track.kind === "video") rippleVideo(draft);
    });

  return (
    <div className="flex flex-col gap-4">
      <div>
        <p className="text-ink text-sm font-medium">{track.name}</p>
        <p className="text-ink-subtle font-mono text-xs">{clip.id}</p>
      </div>
      {clip.type === "text" ? (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="clip-text">Text</Label>
          <Input
            id="clip-text"
            value={clip.text}
            onChange={(e) => update({ text: e.target.value })}
            maxLength={500}
          />
        </div>
      ) : null}
      {clip.type === "subtitles" ? (
        <label className="text-ink-muted flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="accent-primary"
            checked={clip.burn_in}
            onChange={(e) => update({ burn_in: e.target.checked })}
          />
          Burn captions into the video
        </label>
      ) : null}
      <div className="grid grid-cols-2 gap-3">
        {(FIELDS[clip.type] ?? []).map(([key, label, step]) => (
          <div key={key} className="flex flex-col gap-1.5">
            <Label htmlFor={`clip-${key}`}>{label}</Label>
            <Input
              id={`clip-${key}`}
              type="number"
              step={step}
              min={0}
              className="h-8 text-xs"
              value={String(values[key] ?? 0)}
              onChange={(e) => update({ [key]: Number(e.target.value) })}
            />
          </div>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        {clip.type === "media" ? (
          <Button
            size="sm"
            variant="secondary"
            onClick={() =>
              apply((draft) => {
                splitClip(draft, selection, playhead);
              })
            }
          >
            <Scissors /> Split at playhead
          </Button>
        ) : null}
        {track.kind === "video" ? (
          <>
            <Button
              size="sm"
              variant="ghost"
              aria-label="Move clip earlier"
              onClick={() => apply((d) => moveVideoClip(d, clip.id, -1))}
            >
              <ArrowLeft />
            </Button>
            <Button
              size="sm"
              variant="ghost"
              aria-label="Move clip later"
              onClick={() => apply((d) => moveVideoClip(d, clip.id, 1))}
            >
              <ArrowRight />
            </Button>
          </>
        ) : null}
        <Button
          size="sm"
          variant="danger"
          onClick={() => {
            apply((draft) => {
              removeClip(draft, selection);
              if (track.kind === "video") rippleVideo(draft);
            });
            select(null);
          }}
        >
          <Trash2 /> Delete
        </Button>
      </div>
    </div>
  );
}
