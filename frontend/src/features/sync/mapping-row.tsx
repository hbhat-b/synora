"use client";

import { Lock, LockOpen } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import { sceneThumbnailUrl, useUpdateMapping } from "@/features/sync/api";
import type { NarrationMapping } from "@/lib/api/types";
import { cn, formatTimecode } from "@/lib/utils";

export function MappingRow({
  planId,
  mapping,
  approved,
  onPreview,
}: {
  planId: string;
  mapping: NarrationMapping;
  approved: boolean;
  onPreview: (seconds: number) => void;
}) {
  const update = useUpdateMapping(planId);
  const [start, setStart] = useState(mapping.narration_start);
  const [end, setEnd] = useState(mapping.narration_end);
  const detail = mapping.confidence_detail as Record<string, unknown>;
  const hold = Number((mapping.adjustment as Record<string, unknown>).hold_seconds ?? 0);
  const editable = !approved && !mapping.locked;
  const changed = start !== mapping.narration_start || end !== mapping.narration_end;

  return (
    <tr className={cn("border-line border-b align-top", mapping.ambiguous && "bg-warning-soft")}>
      <td className="px-3 py-3">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={sceneThumbnailUrl(mapping.scene_id)}
          alt={`Scene ${mapping.position + 1}`}
          className="w-36 rounded-sm"
        />
        <p className="text-ink-subtle mt-1 font-mono text-[11px]">
          Scene {mapping.position + 1} · {formatTimecode(mapping.original_start, false)}–
          {formatTimecode(mapping.original_end, false)}
        </p>
      </td>
      <td className="text-ink-muted max-w-56 px-3 py-3 text-xs leading-relaxed">
        {mapping.original_text || <em>No original narration</em>}
      </td>
      <td className="text-ink max-w-64 px-3 py-3 text-xs leading-relaxed">
        {mapping.replacement_text || <em className="text-ink-subtle">Nothing assigned</em>}
      </td>
      <td className="px-3 py-3">
        <div className="flex flex-col gap-1">
          <Input
            type="number"
            step={0.05}
            aria-label={`Scene ${mapping.position + 1} narration start`}
            disabled={!editable}
            className="h-7 w-24 font-mono text-xs"
            value={start}
            onChange={(e) => setStart(Number(e.target.value))}
          />
          <Input
            type="number"
            step={0.05}
            aria-label={`Scene ${mapping.position + 1} narration end`}
            disabled={!editable}
            className="h-7 w-24 font-mono text-xs"
            value={end}
            onChange={(e) => setEnd(Number(e.target.value))}
          />
          {changed ? (
            <Button
              size="sm"
              variant="secondary"
              loading={update.isPending}
              onClick={() =>
                update.mutate({ id: mapping.id, narration_start: start, narration_end: end })
              }
            >
              Apply
            </Button>
          ) : null}
        </div>
      </td>
      <td className="px-3 py-3 font-mono text-xs">
        <p className="text-ink">{formatTimecode(mapping.proposed_start)}</p>
        <p className="text-ink-subtle">→ {formatTimecode(mapping.proposed_end)}</p>
        {hold > 0 ? <Badge tone="violet">hold {hold.toFixed(2)}s</Badge> : null}
      </td>
      <td className="px-3 py-3" title={String(detail.explanation ?? "")}>
        <Badge tone={mapping.ambiguous ? "warning" : "success"}>
          {Math.round(mapping.confidence * 100)}%
        </Badge>
        <p className="text-ink-subtle mt-1 text-[11px]">{String(detail.method ?? "")}</p>
        {detail.semantic_similarity !== undefined ? (
          <p className="text-ink-subtle text-[11px]">
            sim {String(detail.semantic_similarity)} · margin {String(detail.margin)}
          </p>
        ) : null}
        {mapping.ambiguous ? <p className="text-warning text-[11px]">Review this mapping</p> : null}
      </td>
      <td className="px-3 py-3">
        <div className="flex flex-col gap-1">
          <Button size="sm" variant="ghost" onClick={() => onPreview(mapping.proposed_start)}>
            Preview
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={approved}
            aria-pressed={mapping.locked}
            onClick={() => update.mutate({ id: mapping.id, locked: !mapping.locked })}
          >
            {mapping.locked ? <Lock /> : <LockOpen />} {mapping.locked ? "Locked" : "Lock"}
          </Button>
        </div>
      </td>
    </tr>
  );
}
