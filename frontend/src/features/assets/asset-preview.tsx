"use client";

import { Download, Trash2 } from "lucide-react";

import { WaveformPlayer } from "@/components/waveform/waveform-player";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/feedback";
import { useDeleteAsset } from "@/features/assets/api";
import { assetContentUrl } from "@/lib/api/client";
import type { Asset } from "@/lib/api/types";
import { formatBytes, formatDuration } from "@/lib/utils";

function MetadataRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="border-line flex justify-between gap-4 border-b py-2 text-xs last:border-0">
      <dt className="text-ink-subtle">{label}</dt>
      <dd className="text-ink text-right">{value}</dd>
    </div>
  );
}

export function AssetPreview({ asset, onDeleted }: { asset: Asset; onDeleted?: () => void }) {
  const remove = useDeleteAsset();
  const info = asset.media_info as Record<string, unknown>;
  const src = assetContentUrl(asset.id);
  const width = typeof info.width === "number" ? info.width : null;
  const height = typeof info.height === "number" ? info.height : null;

  return (
    <div className="flex flex-col gap-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-ink truncate font-medium" title={asset.original_filename}>
            {asset.original_filename}
          </p>
          <div className="mt-1 flex gap-1.5">
            <Badge tone="primary">{asset.kind}</Badge>
            <Badge>{asset.category}</Badge>
          </div>
        </div>
      </div>
      {asset.kind === "audio" ? <WaveformPlayer src={src} /> : null}
      {asset.kind === "video" ? (
        <video
          src={src}
          controls
          preload="metadata"
          className="aspect-video w-full rounded-md bg-black"
        />
      ) : null}
      {asset.kind === "image" ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={src}
          alt={asset.original_filename}
          className="max-h-72 rounded-md object-contain"
        />
      ) : null}
      <dl>
        <MetadataRow label="Size" value={formatBytes(asset.size_bytes)} />
        <MetadataRow label="Duration" value={formatDuration(asset.duration_seconds)} />
        {width && height ? <MetadataRow label="Resolution" value={`${width} × ${height}`} /> : null}
        {typeof info.frame_rate === "number" ? (
          <MetadataRow label="Frame rate" value={`${info.frame_rate} fps`} />
        ) : null}
        <MetadataRow label="Format" value={String(info.format_name ?? asset.content_type)} />
        <MetadataRow
          label="SHA-256"
          value={<span className="font-mono">{asset.checksum_sha256.slice(0, 16)}…</span>}
        />
      </dl>
      <div className="flex gap-2">
        <Button variant="secondary" size="sm" asChild>
          <a href={assetContentUrl(asset.id, true)}>
            <Download /> Download
          </a>
        </Button>
        <Button
          variant="danger"
          size="sm"
          loading={remove.isPending}
          onClick={() => {
            if (
              window.confirm(`Delete ${asset.original_filename}? This removes the stored file.`)
            ) {
              remove.mutate(asset.id, { onSuccess: onDeleted });
            }
          }}
        >
          <Trash2 /> Delete
        </Button>
      </div>
    </div>
  );
}
