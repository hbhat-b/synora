"use client";

import { Mic } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/feedback";
import { Label } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAssets } from "@/features/assets/api";
import { UploadDropzone } from "@/features/assets/upload-dropzone";
import { useSTTModels, useTranscribe } from "@/features/transcription/api";
import { ApiError } from "@/lib/api/client";
import type { TranscriptionAccepted } from "@/lib/api/types";

const LANGUAGES: [string, string][] = [
  ["", "Detect automatically"],
  ["en", "English"],
  ["hi", "Hindi"],
  ["kn", "Kannada"],
  ["ta", "Tamil"],
  ["te", "Telugu"],
  ["ml", "Malayalam"],
  ["mr", "Marathi"],
  ["bn", "Bengali"],
  ["gu", "Gujarati"],
  ["pa", "Punjabi"],
  ["ur", "Urdu"],
  ["es", "Spanish"],
  ["fr", "French"],
  ["de", "German"],
];
const MEDIA_ACCEPT = ".wav,.mp3,.m4a,.flac,.ogg,.mp4,.mov,.webm";

function Toggle({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <label className="text-ink-muted flex items-center gap-2 text-sm">
      <input
        type="checkbox"
        className="accent-primary"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      {label}
    </label>
  );
}

export function TranscribeForm({
  onStarted,
}: {
  onStarted: (accepted: TranscriptionAccepted) => void;
}) {
  const models = useSTTModels();
  const audio = useAssets({ kind: "audio", limit: 50 });
  const video = useAssets({ kind: "video", limit: 50 });
  const transcribe = useTranscribe();
  const [assetId, setAssetId] = useState("");
  const [modelId, setModelId] = useState("");
  const [language, setLanguage] = useState("");
  const [vad, setVad] = useState(true);
  const [words, setWords] = useState(true);
  const [lexicon, setLexicon] = useState(true);
  const media = [...(audio.data?.items ?? []), ...(video.data?.items ?? [])];
  const available = models.data?.filter((model) => model.available) ?? [];
  const selectedModel = modelId || available[0]?.id || "";

  const submit = () =>
    transcribe.mutate(
      {
        asset_id: assetId,
        model_id: selectedModel,
        language: language || null,
        vad_filter: vad,
        word_timestamps: words,
        use_lexicon_terms: lexicon,
        align: true,
        project_id: null,
      },
      { onSuccess: onStarted },
    );

  return (
    <div className="flex flex-col gap-4">
      <UploadDropzone compact accept={MEDIA_ACCEPT} onUploaded={(asset) => setAssetId(asset.id)} />
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="stt-media">Media</Label>
        <Select id="stt-media" value={assetId} onChange={(event) => setAssetId(event.target.value)}>
          <option value="">Choose audio or video…</option>
          {media.map((asset) => (
            <option key={asset.id} value={asset.id}>
              {asset.kind} · {asset.original_filename}
            </option>
          ))}
        </Select>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="stt-model">Model</Label>
        <Select
          id="stt-model"
          value={selectedModel}
          onChange={(event) => setModelId(event.target.value)}
        >
          {models.data?.map((model) => (
            <option key={model.id} value={model.id} disabled={!model.available}>
              {model.name} · {model.device} {model.compute_type}
              {model.available ? "" : " — not installed"}
            </option>
          ))}
        </Select>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="stt-language">Language</Label>
        <Select
          id="stt-language"
          value={language}
          onChange={(event) => setLanguage(event.target.value)}
        >
          {LANGUAGES.map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </Select>
      </div>
      <div className="flex flex-col gap-2">
        <Toggle label="Voice activity detection" checked={vad} onChange={setVad} />
        <Toggle label="Word-level timestamps" checked={words} onChange={setWords} />
        <Toggle
          label="Bias recognition toward Lexicon terms"
          checked={lexicon}
          onChange={setLexicon}
        />
      </div>
      <p className="text-ink-subtle text-xs">
        Speaker diarization requires the optional pyannote pipeline, which is not installed.
      </p>
      {!available.length && models.data ? (
        <Notice tone="warning">Install a Faster Whisper model from the Model Manager.</Notice>
      ) : null}
      {transcribe.error instanceof ApiError ? (
        <Notice tone="danger">{transcribe.error.message}</Notice>
      ) : null}
      <Button onClick={submit} disabled={!assetId || !selectedModel} loading={transcribe.isPending}>
        <Mic /> Transcribe
      </Button>
    </div>
  );
}
