"use client";

import { AudioLines } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/feedback";
import { Input, Label, Textarea } from "@/components/ui/input";
import { useNormalizationPreview } from "@/features/pronunciation/api";
import { usePreviewVoice } from "@/features/voice/api";
import { GenerationPanel } from "@/features/voice/generation-panel";
import { useVoiceEditor } from "@/features/voice/store";
import { useSelectedModel, useVoiceDefaults } from "@/features/voice/voice-settings";
import { ApiError } from "@/lib/api/client";
import type { NormalizationPreview } from "@/lib/api/types";

function Highlighted({ preview }: { preview: NormalizationPreview }) {
  const parts: React.ReactNode[] = [];
  let cursor = 0;
  preview.replacements.forEach((item, index) => {
    parts.push(preview.synthesis.slice(cursor, item.synthesis_start));
    parts.push(
      <mark
        key={index}
        title={`Written: ${item.term}`}
        className="bg-primary-soft text-primary-strong rounded-sm px-0.5"
      >
        {preview.synthesis.slice(item.synthesis_start, item.synthesis_end)}
      </mark>,
    );
    cursor = item.synthesis_end;
  });
  parts.push(preview.synthesis.slice(cursor));
  return <p className="text-ink text-sm leading-relaxed">{parts}</p>;
}

export function PronunciationTester() {
  const [text, setText] = useState("Dhimath runs its AI on Dataraft and accepts UPI.");
  const [language, setLanguage] = useState("en-us");
  const normalize = useNormalizationPreview();
  const listen = usePreviewVoice();
  const settings = useVoiceEditor((state) => state.settings);
  const setActive = useVoiceEditor((state) => state.setActive);
  const model = useSelectedModel();
  useVoiceDefaults();

  const speak = () =>
    listen.mutate(
      {
        text,
        provider_id: settings.providerId,
        voice: settings.voice,
        language: settings.language,
        parameters: settings.parameters,
      },
      { onSuccess: (accepted) => setActive(accepted.generation.id, accepted.job.id) },
    );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="test-text">Test sentence</Label>
        <Textarea
          id="test-text"
          value={text}
          onChange={(event) => setText(event.target.value)}
          className="min-h-20"
          maxLength={500}
        />
      </div>
      <div className="flex items-end gap-2">
        <div className="flex w-28 flex-col gap-1.5">
          <Label htmlFor="test-language">Language</Label>
          <Input
            id="test-language"
            value={language}
            onChange={(event) => setLanguage(event.target.value)}
          />
        </div>
        <Button
          variant="secondary"
          loading={normalize.isPending}
          disabled={!text.trim()}
          onClick={() => normalize.mutate({ text, language })}
        >
          Show spoken text
        </Button>
        <Button
          loading={listen.isPending}
          disabled={!text.trim() || !model?.available || !settings.voice}
          onClick={speak}
          title={model ? `${model.name} · ${settings.voice}` : "Select a voice in Text to Speech"}
        >
          <AudioLines /> Listen
        </Button>
      </div>
      {normalize.data ? (
        <div className="border-line flex flex-col gap-2 rounded-md border px-4 py-3">
          <p className="text-ink-subtle text-xs">
            Spoken text · {normalize.data.replacements.length} replacements from{" "}
            {normalize.data.rules_considered} rules
          </p>
          <Highlighted preview={normalize.data} />
          <p className="text-ink-subtle text-xs">
            Captions keep the written form: {normalize.data.display}
          </p>
        </div>
      ) : null}
      {(normalize.error ?? listen.error) instanceof ApiError ? (
        <Notice tone="danger">{((normalize.error ?? listen.error) as ApiError).message}</Notice>
      ) : null}
      <p className="text-ink-subtle text-xs">
        Listening uses the model and voice selected in Text to Speech
        {model ? ` (${model.name}, ${settings.voice})` : ""}.
      </p>
      <GenerationPanel />
    </div>
  );
}
