"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { blobToWav } from "@/lib/media/wav";

export type RecorderState = "idle" | "recording" | "processing" | "error";

/** Microphone recording that yields a WAV file; requires an explicit user gesture to start. */
export function useRecorder() {
  const [state, setState] = useState<RecorderState>("idle");
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef<number | undefined>(undefined);

  const stopTracks = () => recorder.current?.stream.getTracks().forEach((track) => track.stop());

  useEffect(
    () => () => {
      window.clearInterval(timer.current);
      stopTracks();
    },
    [],
  );

  const start = useCallback(async () => {
    setError(null);
    setFile(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      });
      const chunks: Blob[] = [];
      const media = new MediaRecorder(stream);
      media.ondataavailable = (event) => chunks.push(event.data);
      media.onstop = async () => {
        window.clearInterval(timer.current);
        setState("processing");
        try {
          const wav = await blobToWav(new Blob(chunks, { type: media.mimeType }));
          setFile(new File([wav], `recording-${Date.now()}.wav`, { type: "audio/wav" }));
          setState("idle");
        } catch {
          setError("The recording could not be decoded");
          setState("error");
        }
      };
      recorder.current = media;
      media.start();
      setSeconds(0);
      timer.current = window.setInterval(() => setSeconds((value) => value + 1), 1000);
      setState("recording");
    } catch {
      setError("Microphone access was denied or is unavailable");
      setState("error");
    }
  }, []);

  const stop = useCallback(() => {
    recorder.current?.stop();
    stopTracks();
  }, []);

  return { state, seconds, error, file, start, stop, clear: () => setFile(null) };
}
