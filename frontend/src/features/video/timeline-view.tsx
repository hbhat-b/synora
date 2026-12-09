"use client";

import { useRef, useState } from "react";

import type { TimelineClip, TimelineTrack } from "@/lib/api/types";
import { cn, formatTimecode } from "@/lib/utils";
import {
  clipDuration,
  clipStart,
  documentDuration,
  useTimelineStore,
} from "@/stores/timeline-store";

const HEADER_WIDTH = 168;
const TRACK_HEIGHT = 40;
const TRACK_TONES: Record<string, string> = {
  video: "bg-primary/35 border-primary/60",
  original_audio: "bg-teal/20 border-teal/50",
  narration: "bg-violet/30 border-violet/60",
  music: "bg-teal/15 border-teal/40",
  subtitles: "bg-warning/15 border-warning/40",
  image_overlay: "bg-line border-line-strong",
  text_overlay: "bg-line border-line-strong",
  markers: "bg-danger/30 border-danger/60",
};

function clipLabel(clip: TimelineClip): string {
  if (clip.type === "text") return clip.text;
  if (clip.type === "marker") return clip.label || "Marker";
  if (clip.type === "subtitles") return clip.burn_in ? "Captions (burned in)" : "Captions";
  if (clip.type === "media" && clip.hold_seconds)
    return `Clip · hold ${clip.hold_seconds.toFixed(1)}s`;
  return clip.type === "image" ? "Image" : "Clip";
}

function Ruler({ duration, zoom }: { duration: number; zoom: number }) {
  const setPlayhead = useTimelineStore((state) => state.setPlayhead);
  const step = zoom >= 60 ? 1 : zoom >= 20 ? 5 : 15;
  const ticks = Array.from({ length: Math.ceil(duration / step) + 1 }, (_, i) => i * step);
  return (
    <div
      className="border-line relative h-6 cursor-pointer border-b"
      style={{ width: duration * zoom + 200 }}
      onClick={(event) =>
        setPlayhead((event.clientX - event.currentTarget.getBoundingClientRect().left) / zoom)
      }
    >
      {ticks.map((tick) => (
        <span
          key={tick}
          className="text-ink-subtle absolute top-1 font-mono text-[10px]"
          style={{ left: tick * zoom + 3 }}
        >
          {formatTimecode(tick, false)}
        </span>
      ))}
    </div>
  );
}

function TrackHeader({ track }: { track: TimelineTrack }) {
  const apply = useTimelineStore((state) => state.apply);
  const toggle = (key: "muted" | "solo") =>
    apply((draft) => {
      const target = draft.tracks.find((item) => item.id === track.id);
      if (target) target[key] = !target[key];
    });
  return (
    <div
      className="border-line bg-surface flex items-center gap-1 border-b px-2"
      style={{ height: TRACK_HEIGHT }}
    >
      <span className="text-ink-muted min-w-0 flex-1 truncate text-xs">{track.name}</span>
      {(["muted", "solo"] as const).map((key) => (
        <button
          key={key}
          type="button"
          onClick={() => toggle(key)}
          aria-pressed={Boolean(track[key])}
          aria-label={`${key === "muted" ? "Mute" : "Solo"} ${track.name}`}
          className={cn(
            "size-5 rounded-sm text-[10px] font-semibold",
            track[key]
              ? key === "muted"
                ? "bg-danger text-white"
                : "bg-warning text-midnight"
              : "bg-surface-raised text-ink-subtle",
          )}
        >
          {key === "muted" ? "M" : "S"}
        </button>
      ))}
    </div>
  );
}

function TrackLane({ track, total }: { track: TimelineTrack; total: number }) {
  const { zoom, selection, select, apply } = useTimelineStore();
  const [drag, setDrag] = useState<{ id: string; startX: number; offset: number } | null>(null);
  const movable = track.kind !== "video" && track.kind !== "subtitles";

  const finishDrag = () => {
    if (!drag || Math.abs(drag.offset) < 0.01) return setDrag(null);
    const { id, offset } = drag;
    apply((draft) => {
      const clip = draft.tracks
        .find((item) => item.id === track.id)
        ?.clips?.find((item) => item.id === id);
      if (!clip) return;
      if (clip.type === "marker") clip.time = Math.max(0, clip.time + offset);
      else if (clip.type !== "subtitles")
        clip.timeline_start = Math.max(0, Number((clip.timeline_start + offset).toFixed(3)));
    });
    setDrag(null);
  };

  return (
    <div
      className={cn("border-line relative border-b", track.muted && "opacity-40")}
      style={{ height: TRACK_HEIGHT }}
    >
      {(track.clips ?? []).map((clip) => {
        const offset = drag?.id === clip.id ? drag.offset : 0;
        const left = (clipStart(clip) + offset) * zoom;
        const width = clip.type === "marker" ? 4 : Math.max(6, clipDuration(clip, total) * zoom);
        const selected = selection?.clipId === clip.id;
        return (
          <button
            key={clip.id}
            type="button"
            aria-label={`${track.name}: ${clipLabel(clip)} at ${formatTimecode(clipStart(clip))}`}
            onClick={() => select({ trackId: track.id, clipId: clip.id })}
            onPointerDown={(event) => {
              if (movable) {
                event.currentTarget.setPointerCapture(event.pointerId);
                setDrag({ id: clip.id, startX: event.clientX, offset: 0 });
              }
            }}
            onPointerMove={(event) =>
              drag?.id === clip.id &&
              setDrag({ ...drag, offset: (event.clientX - drag.startX) / zoom })
            }
            onPointerUp={finishDrag}
            className={cn(
              "text-ink absolute top-1 bottom-1 truncate rounded-sm border px-1.5 text-left text-[11px]",
              TRACK_TONES[track.kind],
              selected && "ring-teal ring-2",
              movable && "cursor-grab",
            )}
            style={{ left, width }}
          >
            {clipLabel(clip)}
          </button>
        );
      })}
    </div>
  );
}

export function TimelineView() {
  const { document, zoom, playhead, setPlayhead } = useTimelineStore();
  const scroller = useRef<HTMLDivElement>(null);
  if (!document) return null;
  const duration = Math.max(documentDuration(document), 5);
  return (
    <div className="flex min-h-0" aria-label="Timeline" role="region">
      <div className="shrink-0" style={{ width: HEADER_WIDTH }}>
        <div className="border-line h-6 border-b" />
        {document.tracks.map((track) => (
          <TrackHeader key={track.id} track={track} />
        ))}
      </div>
      <div ref={scroller} className="relative min-w-0 flex-1 overflow-x-auto">
        <Ruler duration={duration} zoom={zoom} />
        <div style={{ width: duration * zoom + 200 }} className="relative">
          {document.tracks.map((track) => (
            <TrackLane key={track.id} track={track} total={duration} />
          ))}
          <div
            aria-hidden
            className="bg-teal pointer-events-none absolute top-0 bottom-0 w-px"
            style={{ left: playhead * zoom }}
          />
        </div>
        <input
          type="range"
          aria-label="Playhead"
          className="sr-only"
          min={0}
          max={duration}
          step={0.04}
          value={playhead}
          onChange={(event) => setPlayhead(Number(event.target.value))}
        />
      </div>
    </div>
  );
}
