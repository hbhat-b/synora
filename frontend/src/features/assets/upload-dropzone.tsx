"use client";

import { useQueryClient } from "@tanstack/react-query";
import { UploadCloud, X } from "lucide-react";
import { useCallback, useRef, useState } from "react";

import { ProgressBar } from "@/components/ui/feedback";
import { ACCEPTED_MEDIA, assetsKey, uploadAsset } from "@/features/assets/api";
import { ApiError } from "@/lib/api/client";
import type { Asset } from "@/lib/api/types";
import { cn, formatBytes } from "@/lib/utils";

interface UploadItem {
  id: string;
  name: string;
  size: number;
  progress: number;
  status: "uploading" | "processing" | "done" | "error";
  error?: string;
  controller: AbortController;
}

export function UploadDropzone({
  projectId,
  accept = ACCEPTED_MEDIA,
  onUploaded,
  compact = false,
}: {
  projectId?: string;
  accept?: string;
  onUploaded?: (asset: Asset) => void;
  compact?: boolean;
}) {
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [items, setItems] = useState<UploadItem[]>([]);

  const patch = (id: string, values: Partial<UploadItem>) =>
    setItems((current) => current.map((item) => (item.id === id ? { ...item, ...values } : item)));

  const start = useCallback(
    (files: FileList | File[]) => {
      for (const file of Array.from(files)) {
        const item: UploadItem = {
          id: crypto.randomUUID(),
          name: file.name,
          size: file.size,
          progress: 0,
          status: "uploading",
          controller: new AbortController(),
        };
        setItems((current) => [item, ...current].slice(0, 6));
        uploadAsset(file, {
          projectId,
          signal: item.controller.signal,
          onProgress: (fraction) =>
            patch(item.id, {
              progress: fraction,
              status: fraction >= 1 ? "processing" : "uploading",
            }),
        })
          .then((asset) => {
            patch(item.id, { status: "done", progress: 1 });
            void queryClient.invalidateQueries({ queryKey: assetsKey });
            onUploaded?.(asset);
          })
          .catch((error: unknown) =>
            patch(item.id, {
              status: "error",
              error: error instanceof ApiError ? error.message : "Upload failed",
            }),
          );
      }
    },
    [projectId, queryClient, onUploaded],
  );

  return (
    <div className="flex flex-col gap-3">
      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          if (event.dataTransfer.files.length) start(event.dataTransfer.files);
        }}
        className={cn(
          "flex w-full flex-col items-center justify-center gap-2 rounded-lg border border-dashed text-sm transition-colors",
          compact ? "py-5" : "py-10",
          dragging
            ? "border-primary bg-primary-soft"
            : "border-line-strong hover:border-primary/60",
        )}
      >
        <UploadCloud className="text-ink-subtle size-5" aria-hidden />
        <span className="text-ink">Drop media here or browse</span>
        <span className="text-ink-subtle text-xs">Audio, video, images and subtitles</span>
      </button>
      <input
        ref={inputRef}
        type="file"
        multiple
        accept={accept}
        className="hidden"
        onChange={(event) => {
          if (event.target.files?.length) start(event.target.files);
          event.target.value = "";
        }}
      />
      {items.length > 0 ? (
        <ul className="flex flex-col gap-2" aria-label="Uploads">
          {items.map((item) => (
            <li
              key={item.id}
              className="border-line flex flex-col gap-1.5 rounded-md border px-3 py-2"
            >
              <div className="flex items-center gap-2 text-xs">
                <span className="text-ink min-w-0 flex-1 truncate">{item.name}</span>
                <span className="text-ink-subtle">{formatBytes(item.size)}</span>
                <span className={cn(item.status === "error" ? "text-danger" : "text-ink-muted")}>
                  {item.status === "uploading" && `${Math.round(item.progress * 100)}%`}
                  {item.status === "processing" && "Validating…"}
                  {item.status === "done" && "Uploaded"}
                  {item.status === "error" && "Failed"}
                </span>
                {item.status === "uploading" ? (
                  <button
                    type="button"
                    onClick={() => item.controller.abort()}
                    aria-label={`Cancel ${item.name}`}
                  >
                    <X className="text-ink-subtle hover:text-ink size-3.5" />
                  </button>
                ) : null}
              </div>
              {item.status === "uploading" || item.status === "processing" ? (
                <ProgressBar value={item.progress} />
              ) : null}
              {item.error ? <p className="text-danger text-xs">{item.error}</p> : null}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
