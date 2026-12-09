"use client";

import { Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type WaveSurfer from "wavesurfer.js";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/feedback";
import { formatTimecode } from "@/lib/utils";

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888";
}

export interface WaveformHandle {
  seekTo: (seconds: number) => void;
}

export function WaveformPlayer({
  src,
  height = 72,
  onTimeUpdate,
  onReady,
}: {
  src: string;
  height?: number;
  onTimeUpdate?: (seconds: number) => void;
  onReady?: (handle: WaveformHandle) => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const instanceRef = useRef<WaveSurfer | null>(null);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let disposed = false;
    let instance: WaveSurfer | null = null;
    void import("wavesurfer.js").then(({ default: WaveSurferClass }) => {
      if (disposed || !containerRef.current) return;
      instance = WaveSurferClass.create({
        container: containerRef.current,
        url: src,
        height,
        waveColor: cssVar("--syn-waveform"),
        progressColor: cssVar("--syn-waveform-progress"),
        cursorColor: cssVar("--syn-teal"),
        barWidth: 2,
        barGap: 1,
        barRadius: 2,
        normalize: true,
        fetchParams: { credentials: "include" },
      });
      instanceRef.current = instance;
      instance.on("ready", (seconds) => {
        setDuration(seconds);
        onReady?.({ seekTo: (target) => instance?.setTime(target) });
      });
      instance.on("timeupdate", (seconds) => {
        setTime(seconds);
        onTimeUpdate?.(seconds);
      });
      instance.on("play", () => setPlaying(true));
      instance.on("pause", () => setPlaying(false));
      instance.on("finish", () => setPlaying(false));
      instance.on("error", (cause) => setError(String(cause)));
    });
    return () => {
      disposed = true;
      instance?.destroy();
      instanceRef.current = null;
    };
  }, [src, height, onTimeUpdate, onReady]);

  if (error)
    return (
      <Notice tone="danger" title="Audio could not be loaded">
        {error}
      </Notice>
    );

  return (
    <div className="flex items-center gap-3">
      <Button
        variant="secondary"
        size="icon"
        className="size-9 rounded-full"
        onClick={() => void instanceRef.current?.playPause()}
        aria-label={playing ? "Pause" : "Play"}
      >
        {playing ? <Pause /> : <Play />}
      </Button>
      <div ref={containerRef} className="min-w-0 flex-1" />
      <span className="text-ink-muted w-28 shrink-0 text-right font-mono text-xs tabular-nums">
        {formatTimecode(time, false)} / {formatTimecode(duration, false)}
      </span>
    </div>
  );
}
