import { create } from "zustand";

import type { TimelineClip, TimelineDocument, TimelineTrack } from "@/lib/api/types";

const HISTORY_LIMIT = 100;

export interface Selection {
  trackId: string;
  clipId: string;
}

interface TimelineState {
  timelineId: string | null;
  version: number;
  document: TimelineDocument | null;
  past: TimelineDocument[];
  future: TimelineDocument[];
  dirty: boolean;
  selection: Selection | null;
  playhead: number;
  zoom: number;
  load: (timelineId: string, version: number, document: TimelineDocument) => void;
  markSaved: (version: number) => void;
  apply: (mutate: (draft: TimelineDocument) => void) => void;
  undo: () => void;
  redo: () => void;
  select: (selection: Selection | null) => void;
  setPlayhead: (seconds: number) => void;
  setZoom: (pixelsPerSecond: number) => void;
}

export const clipStart = (clip: TimelineClip): number =>
  clip.type === "marker" ? clip.time : clip.type === "subtitles" ? 0 : clip.timeline_start;

export function clipDuration(clip: TimelineClip, total: number): number {
  if (clip.type === "media") return clip.source_end - clip.source_start + (clip.hold_seconds ?? 0);
  if (clip.type === "image" || clip.type === "text") return clip.duration;
  if (clip.type === "subtitles") return total;
  return 0;
}

export function documentDuration(document: TimelineDocument | null): number {
  if (!document) return 0;
  let end = 0;
  for (const track of document.tracks) {
    for (const clip of track.clips ?? []) {
      if (clip.type !== "subtitles") end = Math.max(end, clipStart(clip) + clipDuration(clip, 0));
    }
  }
  return end;
}

export function findClip(
  document: TimelineDocument | null,
  selection: Selection | null,
): { track: TimelineTrack; clip: TimelineClip } | null {
  if (!document || !selection) return null;
  const track = document.tracks.find((item) => item.id === selection.trackId);
  const clip = track?.clips?.find((item) => item.id === selection.clipId);
  return track && clip ? { track, clip } : null;
}

export const newId = (prefix: string): string =>
  `${prefix}-${Math.random().toString(36).slice(2, 10)}`;

export const useTimelineStore = create<TimelineState>((set, get) => ({
  timelineId: null,
  version: 0,
  document: null,
  past: [],
  future: [],
  dirty: false,
  selection: null,
  playhead: 0,
  zoom: 60,
  load: (timelineId, version, document) =>
    set({
      timelineId,
      version,
      document,
      past: [],
      future: [],
      dirty: false,
      selection: null,
      playhead: 0,
    }),
  markSaved: (version) => set({ version, dirty: false }),
  apply: (mutate) => {
    const current = get().document;
    if (!current) return;
    const draft = structuredClone(current);
    mutate(draft);
    set({
      document: draft,
      past: [...get().past, current].slice(-HISTORY_LIMIT),
      future: [],
      dirty: true,
    });
  },
  undo: () => {
    const { past, document, future } = get();
    const previous = past.at(-1);
    if (!previous || !document) return;
    set({
      document: previous,
      past: past.slice(0, -1),
      future: [document, ...future],
      dirty: true,
    });
  },
  redo: () => {
    const { past, document, future } = get();
    const next = future[0];
    if (!next || !document) return;
    set({ document: next, past: [...past, document], future: future.slice(1), dirty: true });
  },
  select: (selection) => set({ selection }),
  setPlayhead: (seconds) => set({ playhead: Math.max(0, seconds) }),
  setZoom: (zoom) => set({ zoom: Math.min(400, Math.max(5, zoom)) }),
}));
