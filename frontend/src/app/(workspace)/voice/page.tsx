"use client";

import { AudioLines, Wand2 } from "lucide-react";

import { PageHeader, Section } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/feedback";
import { Input, Textarea } from "@/components/ui/input";
import {
  estimateSeconds,
  useGenerate,
  useGenerations,
  usePreviewVoice,
  wordCount,
} from "@/features/voice/api";
import { GenerationPanel } from "@/features/voice/generation-panel";
import { useVoiceEditor } from "@/features/voice/store";
import { useSelectedModel, VoiceSettingsPanel } from "@/features/voice/voice-settings";
import { ApiError } from "@/lib/api/client";
import { cn, formatDuration, formatRelative } from "@/lib/utils";

const MAX_CHARACTERS = 100_000;
const PREVIEW_TEXT = "This is a short preview of the selected voice.";

export default function VoicePage() {
  const { script, title, settings, setScript, setTitle, setActive, activeGenerationId } =
    useVoiceEditor();
  const model = useSelectedModel();
  const generate = useGenerate();
  const preview = usePreviewVoice();
  const history = useGenerations();
  const ready = Boolean(model?.available && settings.voice && settings.language);
  const error = generate.error ?? preview.error;

  const request = {
    provider_id: settings.providerId,
    voice: settings.voice,
    language: settings.language,
    parameters: settings.parameters,
    project_id: settings.projectId || null,
  };

  const submit = () =>
    generate.mutate(
      {
        ...request,
        text: script,
        title,
        pauses: { sentence_ms: settings.sentencePauseMs, paragraph_ms: settings.paragraphPauseMs },
        regenerate_positions: [],
      },
      { onSuccess: (accepted) => setActive(accepted.generation.id, accepted.job.id) },
    );

  const previewVoice = () => {
    const firstSentence =
      script
        .trim()
        .split(/(?<=[.!?।])\s/)[0]
        ?.slice(0, 500) || PREVIEW_TEXT;
    preview.mutate(
      { ...request, text: firstSentence },
      { onSuccess: (accepted) => setActive(accepted.generation.id, accepted.job.id) },
    );
  };

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="Text to Speech"
        description="Synora Voice — long-form narration with pronunciation control."
      />
      <div className="flex min-h-0 flex-1">
        <div className="flex min-w-0 flex-1 flex-col gap-6 overflow-y-auto px-8 py-6">
          <Input
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="Untitled narration"
            aria-label="Narration title"
            className="border-0 bg-transparent px-0 text-lg font-medium"
          />
          <div className="flex flex-col gap-2">
            <Textarea
              value={script}
              onChange={(event) => setScript(event.target.value)}
              placeholder={"Write or paste your script. Blank lines separate paragraphs."}
              aria-label="Script"
              maxLength={MAX_CHARACTERS}
              className="min-h-72 text-[15px]"
            />
            <div className="text-ink-subtle flex gap-4 text-xs tabular-nums">
              <span>
                {script.length.toLocaleString()} / {MAX_CHARACTERS.toLocaleString()} characters
              </span>
              <span>{wordCount(script).toLocaleString()} words</span>
              <span>≈ {formatDuration(estimateSeconds(script))} estimated at 150 wpm</span>
            </div>
          </div>
          <div className="flex gap-2">
            <Button
              onClick={submit}
              disabled={!ready || !script.trim()}
              loading={generate.isPending}
            >
              <Wand2 /> Generate narration
            </Button>
            <Button
              variant="secondary"
              onClick={previewVoice}
              disabled={!ready}
              loading={preview.isPending}
            >
              <AudioLines /> Preview voice
            </Button>
          </div>
          {error instanceof ApiError ? <Notice tone="danger">{error.message}</Notice> : null}
          <Section title="Output">
            <GenerationPanel />
          </Section>
          <Section title="History">
            <ul className="divide-line border-line divide-y rounded-lg border">
              {history.data?.length ? (
                history.data.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => setActive(item.id, null)}
                      className={cn(
                        "hover:bg-surface flex w-full items-center gap-3 px-4 py-2.5 text-left text-sm",
                        item.id === activeGenerationId && "bg-primary-soft",
                      )}
                    >
                      <span className="text-ink min-w-0 flex-1 truncate">{item.display_text}</span>
                      <span className="text-ink-muted text-xs">
                        {item.voice_id} · {formatDuration(item.duration_seconds)}
                      </span>
                      <span className="text-ink-subtle w-28 text-right text-xs">
                        {item.status === "completed"
                          ? formatRelative(item.created_at)
                          : item.status}
                      </span>
                    </button>
                  </li>
                ))
              ) : (
                <li className="text-ink-subtle px-4 py-3 text-sm">No generations yet.</li>
              )}
            </ul>
          </Section>
        </div>
        <aside className="border-line bg-surface w-80 shrink-0 overflow-y-auto border-l px-5 py-6">
          <VoiceSettingsPanel />
        </aside>
      </div>
    </div>
  );
}
