"use client";

import { Boxes, FileAudio, FileImage, FileText, FileVideo } from "lucide-react";
import { useState } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState, Notice } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { useAssets } from "@/features/assets/api";
import { AssetPreview } from "@/features/assets/asset-preview";
import { UploadDropzone } from "@/features/assets/upload-dropzone";
import type { Asset } from "@/lib/api/types";
import { cn, formatBytes, formatDuration, formatRelative } from "@/lib/utils";

const KIND_FILTERS = [
  { value: "", label: "All" },
  { value: "audio", label: "Audio" },
  { value: "video", label: "Video" },
  { value: "image", label: "Images" },
  { value: "subtitle", label: "Subtitles" },
];

const KIND_ICONS: Record<string, typeof FileAudio> = {
  audio: FileAudio,
  video: FileVideo,
  image: FileImage,
};

export default function AssetsPage() {
  const [kind, setKind] = useState("");
  const [selected, setSelected] = useState<Asset | null>(null);
  const assets = useAssets({ kind: kind || undefined });

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="Media Assets"
        description="Original uploads are preserved; edits always create new assets."
      />
      <div className="flex min-h-0 flex-1">
        <div className="flex min-w-0 flex-1 flex-col gap-5 overflow-y-auto px-8 py-6">
          <UploadDropzone onUploaded={setSelected} compact />
          <div role="tablist" aria-label="Filter by type" className="flex gap-1">
            {KIND_FILTERS.map((filter) => (
              <button
                key={filter.value}
                role="tab"
                aria-selected={kind === filter.value}
                onClick={() => setKind(filter.value)}
                className={cn(
                  "h-7 rounded-md px-2.5 text-xs",
                  kind === filter.value
                    ? "bg-surface-raised text-ink syn-hairline"
                    : "text-ink-muted hover:text-ink",
                )}
              >
                {filter.label}
              </button>
            ))}
          </div>
          {assets.isPending ? (
            <Spinner label="Loading assets" />
          ) : assets.isError ? (
            <Notice tone="danger">Assets could not be loaded.</Notice>
          ) : assets.data.items.length === 0 ? (
            <EmptyState
              icon={<Boxes />}
              title="No media yet"
              description="Upload audio or video to get started."
            />
          ) : (
            <ul className="divide-line border-line divide-y rounded-lg border">
              {assets.data.items.map((asset) => {
                const Icon = KIND_ICONS[asset.kind] ?? FileText;
                return (
                  <li key={asset.id}>
                    <button
                      type="button"
                      onClick={() => setSelected(asset)}
                      className={cn(
                        "hover:bg-surface flex w-full items-center gap-3 px-4 py-2.5 text-left text-sm",
                        selected?.id === asset.id && "bg-primary-soft",
                      )}
                    >
                      <Icon className="text-ink-subtle size-4 shrink-0" aria-hidden />
                      <span className="text-ink min-w-0 flex-1 truncate">
                        {asset.original_filename}
                      </span>
                      <span className="text-ink-muted w-16 text-right text-xs tabular-nums">
                        {formatDuration(asset.duration_seconds)}
                      </span>
                      <span className="text-ink-muted w-20 text-right text-xs">
                        {formatBytes(asset.size_bytes)}
                      </span>
                      <span className="text-ink-subtle w-28 text-right text-xs">
                        {formatRelative(asset.created_at)}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
        <aside className="border-line bg-surface w-96 shrink-0 overflow-y-auto border-l px-6 py-6">
          {selected ? (
            <AssetPreview key={selected.id} asset={selected} onDeleted={() => setSelected(null)} />
          ) : (
            <p className="text-ink-subtle text-sm">
              Select an asset to preview it and inspect its metadata.
            </p>
          )}
        </aside>
      </div>
    </div>
  );
}
