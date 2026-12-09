import type { MediaClip, TimelineDocument } from "@/lib/api/types";
import { clipDuration, clipStart, newId, type Selection } from "@/stores/timeline-store";

/** Split a media clip at the playhead into two clips referencing the same source. */
export function splitClip(document: TimelineDocument, selection: Selection, at: number): boolean {
  const track = document.tracks.find((item) => item.id === selection.trackId);
  const index = track?.clips?.findIndex((item) => item.id === selection.clipId) ?? -1;
  const clip = index >= 0 ? track?.clips?.[index] : undefined;
  if (!track?.clips || !clip || clip.type !== "media") return false;
  const offset = at - clip.timeline_start;
  const length = clip.source_end - clip.source_start;
  if (offset <= 0.05 || offset >= length - 0.05) return false;
  const first: MediaClip = { ...clip, source_end: clip.source_start + offset, hold_seconds: 0 };
  const second: MediaClip = {
    ...clip,
    id: newId("clip"),
    source_start: clip.source_start + offset,
    timeline_start: at,
  };
  track.clips.splice(index, 1, first, second);
  return true;
}

export function removeClip(document: TimelineDocument, selection: Selection): void {
  const track = document.tracks.find((item) => item.id === selection.trackId);
  if (track?.clips) track.clips = track.clips.filter((clip) => clip.id !== selection.clipId);
}

/** Place sequential video clips back to back after reordering or deletion (ripple). */
export function rippleVideo(document: TimelineDocument): void {
  const track = document.tracks.find((item) => item.kind === "video");
  if (!track?.clips) return;
  let cursor = 0;
  const clips = [...track.clips].sort((a, b) => clipStart(a) - clipStart(b));
  for (const clip of clips) {
    if (clip.type !== "media") continue;
    clip.timeline_start = Number(cursor.toFixed(3));
    cursor += clipDuration(clip, 0);
  }
  track.clips = clips;
}

export function moveVideoClip(document: TimelineDocument, clipId: string, direction: -1 | 1): void {
  const track = document.tracks.find((item) => item.kind === "video");
  if (!track?.clips) return;
  const clips = [...track.clips].sort((a, b) => clipStart(a) - clipStart(b));
  const index = clips.findIndex((clip) => clip.id === clipId);
  const target = index + direction;
  if (index < 0 || target < 0 || target >= clips.length) return;
  [clips[index], clips[target]] = [clips[target]!, clips[index]!];
  track.clips = clips;
  rippleVideo(document);
}

export function addMediaClip(
  document: TimelineDocument,
  kind: "narration" | "music" | "video",
  assetId: string,
  duration: number,
  at: number,
): Selection | null {
  const track = document.tracks.find((item) => item.kind === kind);
  if (!track) return null;
  const clip: MediaClip = {
    type: "media",
    id: newId("clip"),
    asset_id: assetId,
    source_start: 0,
    source_end: duration,
    timeline_start: Number(at.toFixed(3)),
    volume: 1,
    hold_seconds: 0,
  };
  track.clips = [...(track.clips ?? []), clip];
  return { trackId: track.id, clipId: clip.id };
}
