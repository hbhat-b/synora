"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { Select, Slider } from "@/components/ui/select";
import { useUpdateTrack } from "@/features/captions/api";
import type { SubtitleStyle, SubtitleTrack } from "@/lib/api/types";

const FONTS = ["DejaVu Sans", "Ubuntu", "Ubuntu Sans", "DejaVu Serif"];

export function StylePanel({ track }: { track: SubtitleTrack }) {
  const update = useUpdateTrack(track.id);
  const [style, setStyle] = useState<SubtitleStyle>(track.style as unknown as SubtitleStyle);
  const set = (patch: Partial<SubtitleStyle>) => setStyle((current) => ({ ...current, ...patch }));

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="caption-font">Font</Label>
        <Select
          id="caption-font"
          value={style.font}
          onChange={(e) => set({ font: e.target.value })}
        >
          {FONTS.map((font) => (
            <option key={font}>{font}</option>
          ))}
        </Select>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="caption-size">Size (at 1080p)</Label>
        <Slider
          id="caption-size"
          value={style.size ?? 44}
          min={12}
          max={120}
          step={1}
          onValueChange={(size) => set({ size })}
          formatValue={(v) => `${v}px`}
        />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="caption-color">Text color</Label>
          <Input
            id="caption-color"
            type="color"
            className="h-9 p-1"
            value={style.color}
            onChange={(e) => set({ color: e.target.value.toUpperCase() })}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="caption-position">Position</Label>
          <Select
            id="caption-position"
            value={style.position}
            onChange={(e) => set({ position: e.target.value as SubtitleStyle["position"] })}
          >
            <option value="bottom">Bottom</option>
            <option value="middle">Middle</option>
            <option value="top">Top</option>
          </Select>
        </div>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="caption-background">Background opacity</Label>
        <Slider
          id="caption-background"
          value={style.background_opacity ?? 0.55}
          min={0}
          max={1}
          step={0.05}
          onValueChange={(background_opacity) => set({ background_opacity })}
          formatValue={(v) => `${Math.round(v * 100)}%`}
        />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="caption-lines">Max lines</Label>
          <Input
            id="caption-lines"
            type="number"
            min={1}
            max={4}
            value={style.max_lines}
            onChange={(e) => set({ max_lines: Number(e.target.value) })}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="caption-chars">Chars per line</Label>
          <Input
            id="caption-chars"
            type="number"
            min={16}
            max={80}
            value={style.max_chars_per_line}
            onChange={(e) => set({ max_chars_per_line: Number(e.target.value) })}
          />
        </div>
      </div>
      <p className="text-ink-subtle text-xs">
        Line limits apply when captions are generated; styling applies to burned-in and ASS output.
      </p>
      <Button
        variant="secondary"
        loading={update.isPending}
        onClick={() => update.mutate({ style })}
      >
        Save style
      </Button>
    </div>
  );
}
