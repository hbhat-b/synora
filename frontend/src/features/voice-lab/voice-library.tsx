"use client";

import { Play, Star } from "lucide-react";
import { useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { Badge, EmptyState } from "@/components/ui/feedback";
import { Select } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { usePreviewVoice } from "@/features/voice/api";
import { useVoiceEditor } from "@/features/voice/store";
import { useToggleFavorite, useVoiceLibrary } from "@/features/voice-lab/api";
import type { LibraryVoice } from "@/lib/api/types";
import { cn } from "@/lib/utils";

const SAMPLE: Record<string, string> = {
  hi: "नमस्ते, यह आवाज़ का एक छोटा सा नमूना है।",
  default: "Hello, this is a short sample of this voice.",
};

export function VoiceLibrary() {
  const library = useVoiceLibrary();
  const favorite = useToggleFavorite();
  const preview = usePreviewVoice();
  const setActive = useVoiceEditor((state) => state.setActive);
  const [model, setModel] = useState("");
  const [language, setLanguage] = useState("");
  const [gender, setGender] = useState("");
  const [onlyFavorites, setOnlyFavorites] = useState(false);
  const voices = useMemo(() => library.data ?? [], [library.data]);
  const languages = useMemo(
    () => Array.from(new Set(voices.flatMap((v) => v.languages))).sort(),
    [voices],
  );
  const models = useMemo(() => Array.from(new Set(voices.map((v) => v.provider_name))), [voices]);
  const filtered = voices.filter(
    (voice) =>
      (!model || voice.provider_name === model) &&
      (!language || voice.languages.includes(language)) &&
      (!gender || voice.gender === gender) &&
      (!onlyFavorites || voice.favorite),
  );

  const play = (voice: LibraryVoice) => {
    const lang = language || voice.languages[0] || "en-us";
    preview.mutate(
      {
        text: SAMPLE[lang.split("-")[0] ?? ""] ?? SAMPLE.default!,
        provider_id: voice.provider_id,
        voice: voice.id,
        language: lang,
        parameters: {},
      },
      { onSuccess: (accepted) => setActive(accepted.generation.id, accepted.job.id) },
    );
  };

  if (library.isPending) return <Spinner label="Loading voices" />;
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <Select
          aria-label="Filter by model"
          value={model}
          onChange={(e) => setModel(e.target.value)}
          className="h-8 w-44 text-xs"
        >
          <option value="">All models</option>
          {models.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </Select>
        <Select
          aria-label="Filter by language"
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
          className="h-8 w-36 text-xs"
        >
          <option value="">All languages</option>
          {languages.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </Select>
        <Select
          aria-label="Filter by gender"
          value={gender}
          onChange={(e) => setGender(e.target.value)}
          className="h-8 w-32 text-xs"
        >
          <option value="">Any voice</option>
          <option value="female">Female</option>
          <option value="male">Male</option>
        </Select>
        <label className="text-ink-muted flex items-center gap-1.5 text-xs">
          <input
            type="checkbox"
            className="accent-primary"
            checked={onlyFavorites}
            onChange={(e) => setOnlyFavorites(e.target.checked)}
          />
          Favorites
        </label>
        <span className="text-ink-subtle ml-auto text-xs">{filtered.length} voices</span>
      </div>
      {!filtered.length ? (
        <EmptyState title="No voices match" description="Install a TTS model or adjust filters." />
      ) : (
        <ul className="divide-line border-line divide-y rounded-lg border">
          {filtered.map((voice) => (
            <li
              key={`${voice.provider_id}:${voice.id}`}
              className="flex items-center gap-3 px-4 py-2.5"
            >
              <button
                type="button"
                aria-label={voice.favorite ? `Unfavorite ${voice.name}` : `Favorite ${voice.name}`}
                onClick={() => favorite.mutate(voice)}
              >
                <Star
                  className={cn(
                    "size-4",
                    voice.favorite ? "fill-warning text-warning" : "text-ink-subtle",
                  )}
                />
              </button>
              <div className="min-w-0 flex-1">
                <p className="text-ink text-sm font-medium">
                  {voice.name}
                  <span className="text-ink-subtle ml-2 font-mono text-xs">{voice.id}</span>
                </p>
                <p className="text-ink-subtle truncate text-xs">{voice.description}</p>
              </div>
              <div className="flex flex-wrap justify-end gap-1">
                {voice.languages.slice(0, 4).map((code) => (
                  <Badge key={code}>{code}</Badge>
                ))}
                {voice.languages.length > 4 ? <Badge>+{voice.languages.length - 4}</Badge> : null}
              </div>
              <Badge tone="primary">{voice.provider_name}</Badge>
              <Button
                size="sm"
                variant="ghost"
                disabled={!voice.available}
                onClick={() => play(voice)}
                aria-label={`Preview ${voice.name}`}
                title={voice.available ? "Preview" : "Model unavailable"}
              >
                <Play /> Preview
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
