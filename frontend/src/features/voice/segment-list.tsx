"use client";

import { RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/feedback";
import type { GenerationSegment } from "@/lib/api/types";
import { cn, formatTimecode } from "@/lib/utils";

export function SegmentList({
  segments,
  currentTime,
  onSeek,
  onRegenerate,
  regenerating,
}: {
  segments: GenerationSegment[];
  currentTime: number;
  onSeek: (seconds: number) => void;
  onRegenerate: (position: number) => void;
  regenerating: boolean;
}) {
  return (
    <ol
      className="divide-line border-line divide-y rounded-lg border"
      aria-label="Narration segments"
    >
      {segments.map((segment) => {
        const start = segment.start_seconds ?? 0;
        const end = start + (segment.duration_seconds ?? 0);
        const active = currentTime >= start && currentTime < end;
        const changed = segment.synthesis_text !== segment.display_text;
        return (
          <li
            key={segment.position}
            className={cn(
              "group flex gap-4 px-4 py-3 transition-colors",
              active && "bg-primary-soft",
            )}
          >
            <button
              type="button"
              onClick={() => onSeek(start)}
              className="text-ink-subtle hover:text-primary-strong w-20 shrink-0 pt-0.5 text-left font-mono text-xs tabular-nums"
              aria-label={`Play from ${formatTimecode(start)}`}
            >
              {formatTimecode(start)}
            </button>
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <p className="text-ink text-sm leading-relaxed">{segment.display_text}</p>
              {changed ? (
                <p className="text-ink-subtle text-xs">
                  <span className="text-ink-muted">Spoken as</span> {segment.synthesis_text}
                </p>
              ) : null}
            </div>
            <div className="flex shrink-0 items-start gap-2">
              {segment.from_cache ? <Badge>cached</Badge> : null}
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onRegenerate(segment.position)}
                disabled={regenerating}
                aria-label={`Regenerate segment ${segment.position + 1}`}
                className="opacity-0 group-hover:opacity-100 focus-visible:opacity-100"
              >
                <RefreshCw /> Regenerate
              </Button>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
