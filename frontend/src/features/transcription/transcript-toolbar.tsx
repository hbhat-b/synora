"use client";

import { Download, History, Replace } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import {
  EXPORT_FORMATS,
  exportUrl,
  useReplace,
  useRestoreVersion,
  useVersions,
} from "@/features/transcription/api";
import { ApiError } from "@/lib/api/client";
import type { Transcription } from "@/lib/api/types";
import { formatRelative } from "@/lib/utils";

export function TranscriptToolbar({ transcription }: { transcription: Transcription }) {
  const [find, setFind] = useState("");
  const [replace, setReplace] = useState("");
  const [caseSensitive, setCaseSensitive] = useState(false);
  const replacer = useReplace(transcription.id);
  const versions = useVersions(transcription.id);
  const restore = useRestoreVersion(transcription.id);
  const error = replacer.error ?? restore.error;

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <Input
          value={find}
          onChange={(event) => setFind(event.target.value)}
          placeholder="Find"
          aria-label="Find text"
          className="h-8 w-44"
        />
        <Input
          value={replace}
          onChange={(event) => setReplace(event.target.value)}
          placeholder="Replace with"
          aria-label="Replacement text"
          className="h-8 w-44"
        />
        <label className="text-ink-muted flex items-center gap-1.5 text-xs">
          <input
            type="checkbox"
            className="accent-primary"
            checked={caseSensitive}
            onChange={(event) => setCaseSensitive(event.target.checked)}
          />
          Match case
        </label>
        <Button
          size="sm"
          variant="secondary"
          disabled={!find}
          loading={replacer.isPending}
          onClick={() => replacer.mutate({ find, replace, case_sensitive: caseSensitive })}
        >
          <Replace /> Replace all
        </Button>
        <div className="ml-auto flex items-center gap-2">
          <History className="text-ink-subtle size-4" aria-hidden />
          <Select
            aria-label="Transcript version"
            className="h-8 w-60 text-xs"
            value=""
            onChange={(event) => {
              const version = Number(event.target.value);
              if (
                version &&
                window.confirm(`Restore version ${version}? Current text becomes a new version.`)
              ) {
                restore.mutate(version);
              }
            }}
          >
            <option value="">Version {transcription.current_version} (current)</option>
            {versions.data
              ?.filter((item) => item.version !== transcription.current_version)
              .map((item) => (
                <option key={item.version} value={item.version}>
                  v{item.version} · {item.note} · {formatRelative(item.created_at)}
                </option>
              ))}
          </Select>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-ink-subtle text-xs">Export</span>
        {EXPORT_FORMATS.map((format) => (
          <Button key={format} size="sm" variant="secondary" asChild>
            <a href={exportUrl(transcription.id, format)}>
              <Download /> {format.toUpperCase()}
            </a>
          </Button>
        ))}
      </div>
      {replacer.isSuccess ? <p className="text-ink-subtle text-xs">Replacement applied.</p> : null}
      {error instanceof ApiError ? <Notice tone="danger">{error.message}</Notice> : null}
    </div>
  );
}
