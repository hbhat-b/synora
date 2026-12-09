"use client";

import { Clapperboard, Plus } from "lucide-react";
import { useEffect, useState } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState, Notice } from "@/components/ui/feedback";
import { Label } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { useAssets } from "@/features/assets/api";
import { UploadDropzone } from "@/features/assets/upload-dropzone";
import { useProjects } from "@/features/projects/api";
import { useCreateTimeline, useTimeline, useTimelines } from "@/features/video/api";
import { EditorSession } from "@/features/video/editor-session";
import { ApiError } from "@/lib/api/client";
import type { TimelineDocument } from "@/lib/api/types";
import { useTimelineStore } from "@/stores/timeline-store";

export default function VideoStudioPage() {
  const projects = useProjects({ limit: 100 });
  const videos = useAssets({ kind: "video", limit: 100 });
  const [projectId, setProjectId] = useState("");
  const [timelineId, setTimelineId] = useState<string | null>(null);
  const [sourceId, setSourceId] = useState("");
  const timelines = useTimelines(projectId || null);
  const timeline = useTimeline(timelineId);
  const create = useCreateTimeline();
  const load = useTimelineStore((state) => state.load);
  const loadedId = useTimelineStore((state) => state.timelineId);

  useEffect(() => {
    if (timeline.data && timeline.data.id !== loadedId) {
      load(
        timeline.data.id,
        timeline.data.current_version,
        timeline.data.document as unknown as TimelineDocument,
      );
    }
  }, [timeline.data, loadedId, load]);

  const editing = timeline.data && loadedId === timeline.data.id;

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="Video Studio"
        description="Synora Studio — non-destructive multi-track editing. Source files are never modified or cropped."
        actions={
          <div className="flex items-end gap-2">
            <Select
              aria-label="Project"
              className="w-48"
              value={projectId}
              onChange={(e) => {
                setProjectId(e.target.value);
                setTimelineId(null);
              }}
            >
              <option value="">Choose project…</option>
              {projects.data?.items.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </Select>
            {timelines.data?.length ? (
              <Select
                aria-label="Timeline"
                className="w-48"
                value={timelineId ?? ""}
                onChange={(e) => setTimelineId(e.target.value || null)}
              >
                <option value="">Open timeline…</option>
                {timelines.data.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name} · v{item.current_version}
                  </option>
                ))}
              </Select>
            ) : null}
          </div>
        }
      />
      {editing && timeline.data ? (
        <EditorSession timeline={timeline.data} />
      ) : timelineId ? (
        <div className="flex flex-1 items-center justify-center">
          <Spinner label="Loading timeline" />
        </div>
      ) : !projectId ? (
        <EmptyState
          icon={<Clapperboard />}
          title="Choose a project"
          description="Timelines belong to projects. Create one on the Projects page if needed."
        />
      ) : (
        <div className="mx-auto flex w-full max-w-xl flex-col gap-4 px-8 py-10">
          <h2 className="text-ink text-base font-medium">Start a timeline from a video</h2>
          <UploadDropzone
            compact
            projectId={projectId}
            accept=".mp4,.mov,.webm"
            onUploaded={(asset) => setSourceId(asset.id)}
          />
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="studio-source">Source video</Label>
            <Select
              id="studio-source"
              value={sourceId}
              onChange={(e) => setSourceId(e.target.value)}
            >
              <option value="">Choose video…</option>
              {videos.data?.items.map((asset) => (
                <option key={asset.id} value={asset.id}>
                  {asset.original_filename} · {String(asset.media_info.width)}×
                  {String(asset.media_info.height)}
                </option>
              ))}
            </Select>
          </div>
          {create.error instanceof ApiError ? (
            <Notice tone="danger">{create.error.message}</Notice>
          ) : null}
          <Button
            disabled={!sourceId}
            loading={create.isPending}
            onClick={() =>
              create.mutate(
                { project_id: projectId, source_asset_id: sourceId, name: "Main timeline" },
                { onSuccess: (created) => setTimelineId(created.id) },
              )
            }
          >
            <Plus /> Create timeline
          </Button>
        </div>
      )}
    </div>
  );
}
