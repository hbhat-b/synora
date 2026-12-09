"use client";

import { useEffect, useRef } from "react";

import { WaveformPlayer, type WaveformHandle } from "@/components/waveform/waveform-player";
import { assetContentUrl } from "@/lib/api/client";

export interface MediaHandle {
  seekTo: (seconds: number) => void;
}

/** Plays an audio or video asset and reports time; exposes seeking through `onReady`. */
export function MediaPlayer({
  assetId,
  kind,
  onTimeUpdate,
  onReady,
}: {
  assetId: string;
  kind: string;
  onTimeUpdate?: (seconds: number) => void;
  onReady?: (handle: MediaHandle) => void;
}) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const src = assetContentUrl(assetId);

  useEffect(() => {
    if (kind !== "video" || !videoRef.current) return;
    const element = videoRef.current;
    onReady?.({
      seekTo: (seconds) => {
        element.currentTime = seconds;
        void element.play();
      },
    });
  }, [kind, onReady, assetId]);

  if (kind === "video") {
    return (
      <video
        ref={videoRef}
        src={src}
        controls
        preload="metadata"
        onTimeUpdate={(event) => onTimeUpdate?.(event.currentTarget.currentTime)}
        className="aspect-video w-full rounded-md bg-black"
      />
    );
  }
  return (
    <WaveformPlayer
      src={src}
      onTimeUpdate={onTimeUpdate}
      onReady={(handle: WaveformHandle) => onReady?.(handle)}
    />
  );
}
