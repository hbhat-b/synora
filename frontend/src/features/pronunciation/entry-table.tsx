"use client";

import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { EmptyState, Notice } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import {
  useCreateEntry,
  useDeleteEntry,
  useEntries,
  useUpdateEntry,
  type EntryInput,
} from "@/features/pronunciation/api";
import { ApiError } from "@/lib/api/client";

const EMPTY: EntryInput = {
  term: "",
  alias: "",
  language: "*",
  case_sensitive: false,
  whole_word: true,
  phonetic: null,
  priority: 0,
  enabled: true,
};

function Check({
  checked,
  onChange,
  label,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
}) {
  return (
    <input
      type="checkbox"
      checked={checked}
      aria-label={label}
      className="accent-primary"
      onChange={(event) => onChange(event.target.checked)}
    />
  );
}

export function EntryTable({ dictionaryId }: { dictionaryId: string }) {
  const entries = useEntries(dictionaryId);
  const create = useCreateEntry();
  const update = useUpdateEntry();
  const remove = useDeleteEntry();
  const [draft, setDraft] = useState<EntryInput>(EMPTY);
  const error = create.error ?? update.error;

  const add = (event: React.FormEvent) => {
    event.preventDefault();
    if (!draft.term.trim() || !draft.alias.trim()) return;
    create.mutate(
      { ...draft, dictionary_id: dictionaryId, phonetic: draft.phonetic || null },
      { onSuccess: () => setDraft(EMPTY) },
    );
  };

  return (
    <div className="flex flex-col gap-3">
      {error instanceof ApiError ? <Notice tone="danger">{error.message}</Notice> : null}
      <form onSubmit={add} className="grid grid-cols-[1fr_1fr_80px_1fr_auto] items-end gap-2">
        <Input
          placeholder="Written term"
          aria-label="Written term"
          value={draft.term}
          onChange={(event) => setDraft({ ...draft, term: event.target.value })}
        />
        <Input
          placeholder="Spoken as"
          aria-label="Spoken alias"
          value={draft.alias}
          onChange={(event) => setDraft({ ...draft, alias: event.target.value })}
        />
        <Input
          placeholder="*"
          aria-label="Language"
          value={draft.language}
          onChange={(event) => setDraft({ ...draft, language: event.target.value.toLowerCase() })}
        />
        <Input
          placeholder="Phonetic (optional IPA)"
          aria-label="Phonetic notation"
          value={draft.phonetic ?? ""}
          onChange={(event) => setDraft({ ...draft, phonetic: event.target.value })}
        />
        <Button
          type="submit"
          loading={create.isPending}
          disabled={!draft.term.trim() || !draft.alias.trim()}
        >
          <Plus /> Add
        </Button>
      </form>
      <div className="border-line overflow-hidden rounded-lg border">
        {entries.isPending ? (
          <div className="flex justify-center py-10">
            <Spinner />
          </div>
        ) : !entries.data?.length ? (
          <EmptyState
            title="No entries"
            description="Add terms that the voice should pronounce differently."
          />
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-surface border-line text-ink-subtle border-b text-left text-xs">
              <tr>
                {["Term", "Spoken as", "Lang", "Case", "Whole word", "Priority", "On", ""].map(
                  (head) => (
                    <th key={head} className="px-3 py-2 font-medium">
                      {head}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {entries.data.map((entry) => (
                <tr key={entry.id} className="border-line border-b last:border-0">
                  <td className="text-ink px-3 py-2 font-medium">{entry.term}</td>
                  <td className="text-ink-muted px-3 py-2">
                    {entry.alias}
                    {entry.phonetic ? (
                      <span className="text-ink-subtle ml-2 font-mono text-xs">
                        /{entry.phonetic}/
                      </span>
                    ) : null}
                  </td>
                  <td className="text-ink-muted px-3 py-2 font-mono text-xs">{entry.language}</td>
                  <td className="px-3 py-2">
                    <Check
                      label="Case sensitive"
                      checked={entry.case_sensitive}
                      onChange={(value) => update.mutate({ id: entry.id, case_sensitive: value })}
                    />
                  </td>
                  <td className="px-3 py-2">
                    <Check
                      label="Whole word"
                      checked={entry.whole_word}
                      onChange={(value) => update.mutate({ id: entry.id, whole_word: value })}
                    />
                  </td>
                  <td className="px-3 py-2">
                    <Input
                      type="number"
                      min={-100}
                      max={100}
                      defaultValue={entry.priority}
                      aria-label="Priority"
                      className="h-7 w-16"
                      onBlur={(event) => {
                        const value = Number(event.target.value);
                        if (value !== entry.priority)
                          update.mutate({ id: entry.id, priority: value });
                      }}
                    />
                  </td>
                  <td className="px-3 py-2">
                    <Check
                      label="Enabled"
                      checked={entry.enabled}
                      onChange={(value) => update.mutate({ id: entry.id, enabled: value })}
                    />
                  </td>
                  <td className="px-3 py-2 text-right">
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Delete ${entry.term}`}
                      onClick={() => remove.mutate(entry.id)}
                    >
                      <Trash2 />
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
