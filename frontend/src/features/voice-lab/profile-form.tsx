"use client";

import { Circle, Square, Upload } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/feedback";
import { Field, Input, Textarea } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useCloningStatus, useCreateProfile } from "@/features/voice-lab/api";
import { useRecorder } from "@/features/voice-lab/use-recorder";
import { ApiError } from "@/lib/api/client";
import { formatBytes } from "@/lib/utils";

const STATEMENT =
  "I confirm that I am the speaker in this recording, or that I have the speaker's explicit permission to create and use a synthetic version of this voice within the stated scope.";
const LANGUAGES = ["en", "hi", "kn", "ta", "te", "ml", "mr", "bn", "gu", "pa", "or", "as"];

export function ProfileForm() {
  const create = useCreateProfile();
  const cloning = useCloningStatus();
  const recorder = useRecorder();
  const fileInput = useRef<HTMLInputElement>(null);
  const [uploaded, setUploaded] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [language, setLanguage] = useState("en");
  const [transcript, setTranscript] = useState("");
  const [speaker, setSpeaker] = useState("");
  const [scope, setScope] = useState("workspace");
  const [consent, setConsent] = useState(false);
  const file = recorder.file ?? uploaded;
  const cloningReason = cloning.data?.["maya2-native"];
  const ready = Boolean(file && name.trim() && speaker.trim() && consent);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!file) return;
    create.mutate(
      {
        name,
        language,
        referenceTranscript: transcript,
        speakerName: speaker,
        consentScope: scope,
        consentConfirmed: consent,
        file,
      },
      {
        onSuccess: () => {
          setName("");
          setTranscript("");
          setConsent(false);
          setUploaded(null);
          recorder.clear();
        },
      },
    );
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      {cloningReason ? (
        <Notice tone="warning" title="Cloning model unavailable">
          {cloningReason} Profiles and consent records can still be created; speech generation with
          them starts working once the Maya runtime is connected.
        </Notice>
      ) : null}
      <Field label="Profile name" htmlFor="profile-name">
        <Input
          id="profile-name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          maxLength={120}
        />
      </Field>
      <Field label="Reference language" htmlFor="profile-language">
        <Select
          id="profile-language"
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
        >
          {LANGUAGES.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </Select>
      </Field>
      <div className="flex flex-col gap-2">
        <span className="text-ink-muted text-xs font-medium">
          Reference recording (3–30 s of clean speech)
        </span>
        <div className="flex gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => fileInput.current?.click()}
          >
            <Upload /> Upload audio
          </Button>
          {recorder.state === "recording" ? (
            <Button type="button" variant="danger" size="sm" onClick={recorder.stop}>
              <Square /> Stop · {recorder.seconds}s
            </Button>
          ) : (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => void recorder.start()}
              loading={recorder.state === "processing"}
            >
              <Circle className="text-danger" /> Record
            </Button>
          )}
        </div>
        <input
          ref={fileInput}
          type="file"
          accept=".wav,.mp3,.m4a,.flac,.ogg"
          className="hidden"
          onChange={(e) => {
            setUploaded(e.target.files?.[0] ?? null);
            recorder.clear();
            e.target.value = "";
          }}
        />
        {file ? (
          <p className="text-ink-subtle text-xs">
            {file.name} · {formatBytes(file.size)}
          </p>
        ) : null}
        {recorder.error ? <p className="text-danger text-xs">{recorder.error}</p> : null}
      </div>
      <Field
        label="Exact transcript of the recording"
        htmlFor="profile-transcript"
        hint="Used to condition cloning and verified against speech recognition."
      >
        <Textarea
          id="profile-transcript"
          value={transcript}
          onChange={(e) => setTranscript(e.target.value)}
          maxLength={2000}
          className="min-h-20"
        />
      </Field>
      <fieldset className="border-line flex flex-col gap-3 rounded-md border px-4 py-3">
        <legend className="text-ink px-1 text-sm font-medium">Consent</legend>
        <Field label="Speaker's full name" htmlFor="profile-speaker">
          <Input
            id="profile-speaker"
            value={speaker}
            onChange={(e) => setSpeaker(e.target.value)}
            maxLength={120}
          />
        </Field>
        <Field label="Permitted scope" htmlFor="profile-scope">
          <Select id="profile-scope" value={scope} onChange={(e) => setScope(e.target.value)}>
            <option value="personal">Personal use</option>
            <option value="workspace">Internal workspace use</option>
            <option value="commercial">Commercial use</option>
          </Select>
        </Field>
        <label className="text-ink-muted flex gap-2 text-sm leading-relaxed">
          <input
            type="checkbox"
            className="accent-primary mt-1"
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
          />
          {STATEMENT}
        </label>
      </fieldset>
      {create.error instanceof ApiError ? (
        <Notice tone="danger">{create.error.message}</Notice>
      ) : null}
      <Button type="submit" disabled={!ready} loading={create.isPending}>
        Create voice profile
      </Button>
    </form>
  );
}
