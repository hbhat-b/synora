"use client";

import { Check, Pencil, X } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { useEditSegments, useRenameSpeaker } from "@/features/transcription/api";
import type { Transcription, TranscriptSegment } from "@/lib/api/types";
import { cn, formatTimecode } from "@/lib/utils";

function SegmentText({
  segment,
  currentTime,
  onSeek,
}: {
  segment: TranscriptSegment;
  currentTime: number;
  onSeek: (seconds: number) => void;
}) {
  const words = segment.words ?? [];
  if (!words.length) return <p className="text-ink text-sm leading-relaxed">{segment.text}</p>;
  return (
    <p className="text-ink text-sm leading-relaxed">
      {words.map((word, index) => {
        const active = currentTime >= word.start_seconds && currentTime < word.end_seconds;
        const lowConfidence = word.probability !== null && word.probability < 0.5;
        return (
          <span key={index}>
            <button
              type="button"
              onClick={() => onSeek(word.start_seconds)}
              title={`${formatTimecode(word.start_seconds)}${word.probability !== null ? ` · confidence ${Math.round(word.probability * 100)}%` : ""}`}
              className={cn(
                "hover:bg-primary-soft rounded-sm px-px",
                active && "bg-primary-soft text-primary-strong",
                lowConfidence &&
                  "decoration-warning underline decoration-dotted underline-offset-4",
              )}
            >
              {word.word}
            </button>{" "}
          </span>
        );
      })}
    </p>
  );
}

function SegmentRow({
  transcription,
  segment,
  currentTime,
  onSeek,
}: {
  transcription: Transcription;
  segment: TranscriptSegment;
  currentTime: number;
  onSeek: (seconds: number) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(segment.text);
  const [speaker, setSpeaker] = useState(segment.speaker ?? "");
  const edit = useEditSegments(transcription.id);
  const active = currentTime >= segment.start_seconds && currentTime < segment.end_seconds;
  const speakerName = segment.speaker
    ? (transcription.speakers[segment.speaker] ?? segment.speaker)
    : null;

  const save = () =>
    edit.mutate([{ segment_id: segment.id, text, speaker }], {
      onSuccess: () => setEditing(false),
    });

  return (
    <li className={cn("group flex gap-4 px-4 py-3", active && "bg-surface")}>
      <button
        type="button"
        onClick={() => onSeek(segment.start_seconds)}
        className="text-ink-subtle hover:text-primary-strong w-24 shrink-0 pt-0.5 text-left font-mono text-xs tabular-nums"
      >
        {formatTimecode(segment.start_seconds)}
      </button>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        {editing ? (
          <>
            <Input
              value={speaker}
              onChange={(event) => setSpeaker(event.target.value)}
              placeholder="Speaker label (optional)"
              aria-label="Speaker label"
              className="h-7 w-48"
            />
            <Textarea
              value={text}
              onChange={(event) => setText(event.target.value)}
              aria-label="Segment text"
              className="min-h-16"
              autoFocus
            />
            <p className="text-ink-subtle text-xs">
              Changing the number of words removes word-level timing for this segment; segment
              timing is kept.
            </p>
          </>
        ) : (
          <>
            {speakerName ? (
              <span className="text-violet text-xs font-medium">{speakerName}</span>
            ) : null}
            <SegmentText segment={segment} currentTime={currentTime} onSeek={onSeek} />
          </>
        )}
      </div>
      <div className="flex shrink-0 items-start gap-1">
        {editing ? (
          <>
            <Button
              size="icon"
              variant="ghost"
              aria-label="Save segment"
              loading={edit.isPending}
              onClick={save}
            >
              <Check />
            </Button>
            <Button
              size="icon"
              variant="ghost"
              aria-label="Cancel editing"
              onClick={() => {
                setEditing(false);
                setText(segment.text);
              }}
            >
              <X />
            </Button>
          </>
        ) : (
          <Button
            size="icon"
            variant="ghost"
            aria-label={`Edit segment at ${formatTimecode(segment.start_seconds)}`}
            className="opacity-0 group-hover:opacity-100 focus-visible:opacity-100"
            onClick={() => setEditing(true)}
          >
            <Pencil />
          </Button>
        )}
      </div>
    </li>
  );
}

export function SpeakerNames({ transcription }: { transcription: Transcription }) {
  const rename = useRenameSpeaker(transcription.id);
  const labels = Array.from(
    new Set((transcription.segments ?? []).map((s) => s.speaker).filter(Boolean)),
  ) as string[];
  if (!labels.length) return null;
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      <span className="text-ink-subtle">Speakers</span>
      {labels.map((label) => (
        <Input
          key={label}
          defaultValue={transcription.speakers[label] ?? label}
          aria-label={`Name for ${label}`}
          className="h-7 w-36"
          onBlur={(event) => {
            const name = event.target.value.trim();
            if (name && name !== (transcription.speakers[label] ?? label))
              rename.mutate({ speaker: label, name });
          }}
        />
      ))}
    </div>
  );
}

export function TranscriptEditor({
  transcription,
  currentTime,
  onSeek,
}: {
  transcription: Transcription;
  currentTime: number;
  onSeek: (seconds: number) => void;
}) {
  return (
    <ol aria-label="Transcript" className="divide-line border-line divide-y rounded-lg border">
      {(transcription.segments ?? []).map((segment) => (
        <SegmentRow
          key={`${segment.id}-${transcription.current_version}`}
          transcription={transcription}
          segment={segment}
          currentTime={currentTime}
          onSeek={onSeek}
        />
      ))}
    </ol>
  );
}
