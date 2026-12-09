"use client";

import Link from "next/link";
import { useRef, useState } from "react";

import { PageHeader, Section } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Notice, ProgressBar } from "@/components/ui/feedback";
import { Label } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAssets } from "@/features/assets/api";
import { useJob } from "@/features/jobs/api";
import { useProjects } from "@/features/projects/api";
import { useApprovePlan, useStartMapping, useSyncPlan } from "@/features/sync/api";
import { MappingRow } from "@/features/sync/mapping-row";
import { useRenderVideo } from "@/features/video/api";
import { ApiError, assetContentUrl } from "@/lib/api/client";
import { TERMINAL_JOB_STATUSES } from "@/lib/api/types";

function SelectField({
  id,
  label,
  value,
  onChange,
  children,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        {children}
      </Select>
    </div>
  );
}

export default function SyncPage() {
  const projects = useProjects({ limit: 100 });
  const videos = useAssets({ kind: "video", limit: 100 });
  const audio = useAssets({ kind: "audio", limit: 100 });
  const [projectId, setProjectId] = useState("");
  const [videoId, setVideoId] = useState("");
  const [narrationId, setNarrationId] = useState("");
  const [planId, setPlanId] = useState<string | null>(null);
  const [renderJobId, setRenderJobId] = useState<string | null>(null);
  const start = useStartMapping();
  const job = useJob(planId);
  const done = job.data ? TERMINAL_JOB_STATUSES.has(job.data.status) : false;
  const plan = useSyncPlan(planId && done ? planId : null, job.data?.status);
  const approve = useApprovePlan(planId ?? "");
  const render = useRenderVideo();
  const renderJob = useJob(renderJobId);
  const preview = useRef<HTMLVideoElement>(null);
  const error = start.error ?? approve.error ?? render.error;
  const data = plan.data;
  const ambiguous = data?.mappings.filter((m) => m.ambiguous).length ?? 0;

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="Intelligent Sync"
        description="Synora Sync — map new narration onto existing footage scene by scene, then review before rendering."
      />
      <div className="flex flex-col gap-6 overflow-y-auto px-8 py-6">
        <div className="grid grid-cols-4 items-end gap-3">
          <SelectField id="sync-project" label="Project" value={projectId} onChange={setProjectId}>
            <option value="">Choose…</option>
            {projects.data?.items.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </SelectField>
          <SelectField id="sync-video" label="Original video" value={videoId} onChange={setVideoId}>
            <option value="">Choose…</option>
            {videos.data?.items.map((a) => (
              <option key={a.id} value={a.id}>
                {a.original_filename}
              </option>
            ))}
          </SelectField>
          <SelectField
            id="sync-narration"
            label="Replacement narration"
            value={narrationId}
            onChange={setNarrationId}
          >
            <option value="">Choose…</option>
            {audio.data?.items.map((a) => (
              <option key={a.id} value={a.id}>
                {a.original_filename}
              </option>
            ))}
          </SelectField>
          <Button
            disabled={!projectId || !videoId || !narrationId}
            loading={start.isPending}
            onClick={() =>
              start.mutate(
                {
                  project_id: projectId,
                  video_asset_id: videoId,
                  replacement_asset_id: narrationId,
                  stt_model_id: "faster-whisper-small",
                  scene_descriptions: {},
                  anchors: [],
                  threshold: 27,
                },
                {
                  onSuccess: (created) => {
                    setPlanId(created.id);
                    setRenderJobId(null);
                  },
                },
              )
            }
          >
            Analyze and map
          </Button>
        </div>
        {error instanceof ApiError ? <Notice tone="danger">{error.message}</Notice> : null}
        {job.data && !done ? (
          <div className="flex flex-col gap-1.5">
            <span className="text-ink-muted text-xs">
              {job.data.stage} · {Math.round(job.data.progress * 100)}%
            </span>
            <ProgressBar value={job.data.progress} />
          </div>
        ) : null}
        {job.data?.status === "failed" ? (
          <Notice tone="danger" title="Mapping failed">
            {job.data.error}
          </Notice>
        ) : null}
        {data ? (
          <>
            {data.notes.map((note) => (
              <Notice key={note} tone="warning">
                {note}
              </Notice>
            ))}
            <div className="flex items-center gap-3">
              <p className="text-ink-muted text-sm">
                {data.mappings.length} scenes ·{" "}
                {data.semantic ? "semantic + temporal matching" : "temporal order only"} ·{" "}
                {ambiguous ? (
                  <span className="text-warning">{ambiguous} need review</span>
                ) : (
                  "no ambiguous scenes"
                )}
              </p>
              <div className="ml-auto flex gap-2">
                {data.approved && data.timeline_id ? (
                  <>
                    <Button variant="secondary" asChild>
                      <Link href="/studio">Open in Video Studio</Link>
                    </Button>
                    <Button
                      loading={render.isPending}
                      onClick={() =>
                        render.mutate(
                          { timeline_id: data.timeline_id!, preset: "original", preview: false },
                          { onSuccess: (created) => setRenderJobId(created.id) },
                        )
                      }
                    >
                      Render synchronized video
                    </Button>
                  </>
                ) : (
                  <Button loading={approve.isPending} onClick={() => approve.mutate()}>
                    Approve mapping
                  </Button>
                )}
              </div>
            </div>
            {renderJob.data?.status === "completed" ? (
              <Section title="Synchronized result">
                <video
                  ref={preview}
                  controls
                  className="aspect-video w-full max-w-3xl rounded-md bg-black"
                  src={assetContentUrl(String(renderJob.data.result.asset_id))}
                />
              </Section>
            ) : renderJob.data ? (
              <ProgressBar value={renderJob.data.progress} />
            ) : null}
            <div className="border-line overflow-x-auto rounded-lg border">
              <table className="w-full text-left text-sm">
                <thead className="bg-surface text-ink-subtle text-xs">
                  <tr>
                    {[
                      "Scene",
                      "Original narration",
                      "Replacement narration",
                      "Narration range (s)",
                      "Proposed",
                      "Confidence",
                      "",
                    ].map((h) => (
                      <th key={h} className="px-3 py-2 font-medium">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.mappings.map((mapping) => (
                    <MappingRow
                      key={`${mapping.id}-${mapping.narration_start}-${mapping.narration_end}`}
                      planId={data.id}
                      mapping={mapping}
                      approved={data.approved}
                      onPreview={(s) => {
                        if (preview.current) preview.current.currentTime = s;
                      }}
                    />
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </div>
    </div>
  );
}
