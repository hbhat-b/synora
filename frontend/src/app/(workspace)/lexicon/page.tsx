"use client";

import { Download, Plus, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";

import { PageHeader, Section } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState, Notice } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import {
  useCreateDictionary,
  useDeleteDictionary,
  useDictionaries,
  useImportEntries,
} from "@/features/pronunciation/api";
import { EntryTable } from "@/features/pronunciation/entry-table";
import { PronunciationTester } from "@/features/pronunciation/pronunciation-tester";
import { ApiError, buildUrl } from "@/lib/api/client";
import { cn } from "@/lib/utils";

export default function LexiconPage() {
  const dictionaries = useDictionaries();
  const create = useCreateDictionary();
  const remove = useDeleteDictionary();
  const importer = useImportEntries();
  const [chosen, setSelected] = useState<string | null>(null);
  const [name, setName] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const selected = chosen ?? dictionaries.data?.[0]?.id ?? null;
  const current = dictionaries.data?.find((item) => item.id === selected);

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="Pronunciation Studio"
        description="Synora Lexicon — control how terms are spoken while captions keep the written form."
      />
      <div className="flex min-h-0 flex-1">
        <nav
          aria-label="Dictionaries"
          className="border-line flex w-64 shrink-0 flex-col gap-3 border-r px-4 py-6"
        >
          <form
            className="flex gap-1.5"
            onSubmit={(event) => {
              event.preventDefault();
              if (name.trim())
                create.mutate(name.trim(), {
                  onSuccess: (item) => {
                    setName("");
                    setSelected((item as { id: string }).id);
                  },
                });
            }}
          >
            <Input
              placeholder="New dictionary"
              aria-label="New dictionary name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              className="h-8"
            />
            <Button
              type="submit"
              size="icon"
              aria-label="Create dictionary"
              disabled={!name.trim()}
            >
              <Plus />
            </Button>
          </form>
          <ul className="flex flex-col gap-px">
            {dictionaries.data?.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => setSelected(item.id)}
                  className={cn(
                    "flex h-8 w-full items-center justify-between rounded-md px-2 text-left text-[13px]",
                    item.id === selected
                      ? "bg-primary-soft text-ink"
                      : "text-ink-muted hover:bg-surface-raised",
                  )}
                >
                  <span className="truncate">{item.name}</span>
                  <span className="text-ink-subtle text-xs">{item.entry_count}</span>
                </button>
              </li>
            ))}
          </ul>
        </nav>
        <div className="flex min-w-0 flex-1 flex-col gap-6 overflow-y-auto px-8 py-6">
          {current ? (
            <>
              <div className="flex items-center gap-2">
                <h2 className="text-ink flex-1 text-base font-medium">{current.name}</h2>
                <input
                  ref={fileInput}
                  type="file"
                  accept=".csv,.json"
                  className="hidden"
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file) importer.mutate({ dictionaryId: current.id, file });
                    event.target.value = "";
                  }}
                />
                <Button
                  variant="secondary"
                  size="sm"
                  loading={importer.isPending}
                  onClick={() => fileInput.current?.click()}
                >
                  <Upload /> Import
                </Button>
                {(["csv", "json"] as const).map((format) => (
                  <Button key={format} variant="secondary" size="sm" asChild>
                    <a
                      href={buildUrl(`/pronunciations/dictionaries/${current.id}/export`, {
                        format,
                      })}
                    >
                      <Download /> {format.toUpperCase()}
                    </a>
                  </Button>
                ))}
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    if (
                      window.confirm(`Delete dictionary "${current.name}" and all its entries?`)
                    ) {
                      remove.mutate(current.id, { onSuccess: () => setSelected(null) });
                    }
                  }}
                >
                  <Trash2 /> Delete
                </Button>
              </div>
              {importer.data ? (
                <Notice
                  title={`Imported ${importer.data.created} new, updated ${importer.data.updated}`}
                >
                  {importer.data.skipped.length
                    ? `Skipped: ${importer.data.skipped.join("; ")}`
                    : null}
                </Notice>
              ) : null}
              {importer.error instanceof ApiError ? (
                <Notice tone="danger">{importer.error.message}</Notice>
              ) : null}
              <EntryTable dictionaryId={current.id} />
            </>
          ) : (
            <EmptyState
              title="No dictionary selected"
              description="Create a dictionary to manage pronunciations."
            />
          )}
        </div>
        <aside className="border-line bg-surface w-96 shrink-0 overflow-y-auto border-l px-6 py-6">
          <Section title="Test pronunciation">
            <PronunciationTester />
          </Section>
        </aside>
      </div>
    </div>
  );
}
