"use client";

import { Plus, Save, Trash2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Badge, Notice } from "@/components/ui/feedback";
import { Input, Textarea } from "@/components/ui/input";
import { useUpdateTrack, type CueInput } from "@/features/captions/api";
import { ApiError } from "@/lib/api/client";
import type { SubtitleTrack } from "@/lib/api/types";

export function CueEditor({ track }: { track: SubtitleTrack }) {
  const update = useUpdateTrack(track.id);
  const [cues, setCues] = useState<CueInput[]>(() =>
    (track.cues ?? []).map(({ start_seconds, end_seconds, text }) => ({
      start_seconds,
      end_seconds,
      text,
    })),
  );
  const [dirty, setDirty] = useState(false);
  const issues = new Map<number, string[]>();
  for (const issue of track.issues ?? [])
    issues.set(issue.index, [...(issues.get(issue.index) ?? []), issue.message]);

  const change = (index: number, patch: Partial<CueInput>) => {
    setCues((current) => current.map((cue, i) => (i === index ? { ...cue, ...patch } : cue)));
    setDirty(true);
  };
  const addAfter = (index: number) => {
    const previous = cues[index];
    const start = previous ? previous.end_seconds + 0.1 : 0;
    setCues((current) => [
      ...current.slice(0, index + 1),
      { start_seconds: start, end_seconds: start + 2, text: "New caption" },
      ...current.slice(index + 1),
    ]);
    setDirty(true);
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-2">
        <span className="text-ink-subtle text-xs">
          {cues.length} cues · {track.issues?.length ?? 0} timing issues
        </span>
        <Button
          size="sm"
          className="ml-auto"
          disabled={!dirty}
          loading={update.isPending}
          onClick={() => update.mutate({ cues }, { onSuccess: () => setDirty(false) })}
        >
          <Save /> Save cues
        </Button>
      </div>
      {update.error instanceof ApiError ? (
        <Notice tone="danger">{update.error.message}</Notice>
      ) : null}
      <ol className="divide-line border-line divide-y rounded-lg border" aria-label="Captions">
        {cues.map((cue, index) => (
          <li key={index} className="flex gap-3 px-3 py-2.5">
            <div className="flex w-28 shrink-0 flex-col gap-1">
              <Input
                type="number"
                step={0.01}
                min={0}
                aria-label={`Cue ${index + 1} start`}
                className="h-7 font-mono text-xs"
                value={cue.start_seconds}
                onChange={(e) => change(index, { start_seconds: Number(e.target.value) })}
              />
              <Input
                type="number"
                step={0.01}
                min={0}
                aria-label={`Cue ${index + 1} end`}
                className="h-7 font-mono text-xs"
                value={cue.end_seconds}
                onChange={(e) => change(index, { end_seconds: Number(e.target.value) })}
              />
            </div>
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <Textarea
                aria-label={`Cue ${index + 1} text`}
                className="min-h-14 text-sm"
                value={cue.text}
                onChange={(e) => change(index, { text: e.target.value })}
              />
              {!dirty &&
                issues.get(index)?.map((message) => (
                  <Badge key={message} tone="warning">
                    {message}
                  </Badge>
                ))}
            </div>
            <div className="flex flex-col gap-1">
              <Button
                size="icon"
                variant="ghost"
                aria-label={`Insert cue after ${index + 1}`}
                onClick={() => addAfter(index)}
              >
                <Plus />
              </Button>
              <Button
                size="icon"
                variant="ghost"
                aria-label={`Delete cue ${index + 1}`}
                onClick={() => {
                  setCues((current) => current.filter((_, i) => i !== index));
                  setDirty(true);
                }}
              >
                <Trash2 />
              </Button>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
