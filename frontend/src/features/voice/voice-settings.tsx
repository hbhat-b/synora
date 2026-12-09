"use client";

import { useEffect, useMemo } from "react";

import { Badge, Notice } from "@/components/ui/feedback";
import { Label } from "@/components/ui/input";
import { Select, Slider } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { useProjects } from "@/features/projects/api";
import { useTTSModels } from "@/features/voice/api";
import { useVoiceEditor } from "@/features/voice/store";
import type { TTSModel, TTSVoice } from "@/lib/api/types";

const CROSS_LINGUAL_PROVIDERS = new Set(["maya2-native"]);

export function voicesForLanguage(model: TTSModel | undefined, language: string): TTSVoice[] {
  if (!model) return [];
  if (CROSS_LINGUAL_PROVIDERS.has(model.id)) return model.voices;
  return model.voices.filter((voice) => voice.languages.includes(language));
}

export function useSelectedModel(): TTSModel | undefined {
  const models = useTTSModels();
  const providerId = useVoiceEditor((state) => state.settings.providerId);
  return models.data?.find((model) => model.id === providerId);
}

/** Selects an available model, language, voice and default parameters when none are valid. */
export function useVoiceDefaults(): void {
  const models = useTTSModels();
  const settings = useVoiceEditor((state) => state.settings);
  const update = useVoiceEditor((state) => state.updateSettings);
  const model = models.data?.find((item) => item.id === settings.providerId);

  useEffect(() => {
    if (!models.data) return;
    const current = models.data.find((item) => item.id === settings.providerId);
    if (current?.available) return;
    const fallback = models.data.find((item) => item.available);
    if (fallback) update({ providerId: fallback.id, language: "", voice: "", parameters: {} });
  }, [models.data, settings.providerId, update]);

  useEffect(() => {
    if (!model?.available) return;
    const languageValid = model.languages.some((item) => item.code === settings.language);
    const language = languageValid ? settings.language : (model.languages[0]?.code ?? "");
    const available = voicesForLanguage(model, language);
    const voiceValid = available.some((item) => item.id === settings.voice);
    const parameters = Object.fromEntries(
      model.parameters.map((spec) => [
        spec.name,
        settings.parameters[spec.name] ?? Number(spec.default),
      ]),
    );
    if (
      !languageValid ||
      !voiceValid ||
      Object.keys(parameters).length !== Object.keys(settings.parameters).length
    ) {
      update({
        language,
        voice: voiceValid ? settings.voice : (available[0]?.id ?? ""),
        parameters,
      });
    }
  }, [model, settings.language, settings.voice, settings.parameters, update]);
}

function Row({
  label,
  htmlFor,
  children,
}: {
  label: string;
  htmlFor?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={htmlFor}>{label}</Label>
      {children}
    </div>
  );
}

export function VoiceSettingsPanel() {
  const models = useTTSModels();
  const projects = useProjects({ limit: 100 });
  const settings = useVoiceEditor((state) => state.settings);
  const update = useVoiceEditor((state) => state.updateSettings);
  const setParameter = useVoiceEditor((state) => state.setParameter);
  const model = models.data?.find((item) => item.id === settings.providerId);
  const voices = useMemo(
    () => voicesForLanguage(model, settings.language),
    [model, settings.language],
  );

  useVoiceDefaults();

  if (models.isPending) return <Spinner label="Loading models" />;
  if (models.isError) return <Notice tone="danger">Models could not be loaded.</Notice>;
  const anyAvailable = models.data.some((item) => item.available);

  return (
    <div className="flex flex-col gap-5">
      {!anyAvailable ? (
        <Notice tone="warning" title="No text-to-speech model is ready">
          Install Kokoro from the Model Manager, or connect a Maya GPU runtime.
        </Notice>
      ) : null}
      <Row label="Model" htmlFor="voice-model">
        <Select
          id="voice-model"
          value={settings.providerId}
          onChange={(event) => update({ providerId: event.target.value })}
        >
          {models.data.map((item) => (
            <option key={item.id} value={item.id} disabled={!item.available}>
              {item.name}
              {item.available ? "" : " — unavailable"}
            </option>
          ))}
        </Select>
        {models.data
          .filter((item) => !item.available)
          .map((item) => (
            <p key={item.id} className="text-ink-subtle text-xs">
              {item.name}: {item.unavailable_reason}
            </p>
          ))}
      </Row>
      {model?.available ? (
        <>
          <Row label="Language" htmlFor="voice-language">
            <Select
              id="voice-language"
              value={settings.language}
              onChange={(event) => update({ language: event.target.value })}
            >
              {model.languages.map((item) => (
                <option key={item.code} value={item.code}>
                  {item.name}
                </option>
              ))}
            </Select>
          </Row>
          <Row label={`Voice (${voices.length})`} htmlFor="voice-voice">
            <Select
              id="voice-voice"
              value={settings.voice}
              onChange={(event) => update({ voice: event.target.value })}
            >
              {voices.map((voice) => {
                const trained = voice.languages.includes(settings.language);
                return (
                  <option key={voice.id} value={voice.id}>
                    {voice.name}
                    {voice.gender ? ` · ${voice.gender}` : ""}
                    {trained ? "" : " · cross-lingual"}
                  </option>
                );
              })}
            </Select>
            {voices.find((voice) => voice.id === settings.voice)?.synthetic ? (
              <p className="text-ink-subtle text-xs">
                Synthetic voice persona provided by the model.
              </p>
            ) : null}
          </Row>
          {model.parameters.map((spec) => (
            <Row key={spec.name} label={spec.label} htmlFor={`voice-param-${spec.name}`}>
              <Slider
                id={`voice-param-${spec.name}`}
                value={settings.parameters[spec.name] ?? Number(spec.default)}
                onValueChange={(value) => setParameter(spec.name, value)}
                min={spec.minimum ?? 0}
                max={spec.maximum ?? 1}
                step={spec.step ?? 0.01}
                formatValue={(value) => `${value.toFixed(2)}×`}
                aria-label={spec.label}
              />
              <p className="text-ink-subtle text-xs">{spec.description}</p>
            </Row>
          ))}
          {model.expressive_tags.length ? (
            <Row label="Expressive tags (best effort)">
              <div className="flex flex-wrap gap-1">
                {model.expressive_tags.map((tag) => (
                  <Badge key={tag}>{tag}</Badge>
                ))}
              </div>
            </Row>
          ) : null}
        </>
      ) : null}
      <Row label="Sentence pause" htmlFor="voice-sentence-pause">
        <Slider
          id="voice-sentence-pause"
          value={settings.sentencePauseMs}
          onValueChange={(value) => update({ sentencePauseMs: value })}
          min={0}
          max={1500}
          step={50}
          formatValue={(value) => `${value} ms`}
          aria-label="Sentence pause"
        />
      </Row>
      <Row label="Paragraph pause" htmlFor="voice-paragraph-pause">
        <Slider
          id="voice-paragraph-pause"
          value={settings.paragraphPauseMs}
          onValueChange={(value) => update({ paragraphPauseMs: value })}
          min={0}
          max={3000}
          step={50}
          formatValue={(value) => `${value} ms`}
          aria-label="Paragraph pause"
        />
      </Row>
      <Row label="Save to project" htmlFor="voice-project">
        <Select
          id="voice-project"
          value={settings.projectId}
          onChange={(event) => update({ projectId: event.target.value })}
        >
          <option value="">No project</option>
          {projects.data?.items.map((project) => (
            <option key={project.id} value={project.id}>
              {project.name}
            </option>
          ))}
        </Select>
      </Row>
    </div>
  );
}
