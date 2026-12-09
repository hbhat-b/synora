"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { PageHeader, Section } from "@/components/shared/page-header";
import { Badge, EmptyState, Notice, ProgressBar } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { useSession } from "@/features/auth/api";
import { useAssets } from "@/features/assets/api";
import { JobList } from "@/features/jobs/job-list";
import { useProjects } from "@/features/projects/api";
import { api } from "@/lib/api/client";
import type { ReadinessReport, UsageSummary } from "@/lib/api/types";
import { formatBytes, formatRelative } from "@/lib/utils";

function useReadiness() {
  return useQuery({
    queryKey: ["system", "ready"],
    queryFn: async () => {
      const response = await fetch("/api/v1/ready", { credentials: "include" });
      return (await response.json()) as ReadinessReport;
    },
    refetchInterval: 30_000,
  });
}

function Stat({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="border-line flex flex-col gap-1 border-l pl-4 first:border-0 first:pl-0">
      <span className="text-ink-subtle text-xs">{label}</span>
      <span className="text-ink text-2xl font-semibold tracking-tight tabular-nums">{value}</span>
      {detail ? <span className="text-ink-muted text-xs">{detail}</span> : null}
    </div>
  );
}

export default function DashboardPage() {
  const { data: user } = useSession();
  const usage = useQuery({ queryKey: ["usage"], queryFn: () => api.get<UsageSummary>("/usage") });
  const readiness = useReadiness();
  const projects = useProjects({ limit: 6 });
  const assets = useAssets({ limit: 6 });
  const jobs = usage.data?.jobs_by_status ?? {};

  return (
    <div>
      <PageHeader
        title={`Welcome${user ? `, ${user.display_name.split(" ")[0]}` : ""}`}
        description="Your production workspace at a glance."
      />
      <div className="grid grid-cols-1 gap-10 px-8 py-8 xl:grid-cols-[1fr_340px]">
        <div className="flex flex-col gap-10">
          {usage.isPending ? (
            <Spinner />
          ) : usage.data ? (
            <div className="grid grid-cols-4 gap-4">
              <Stat
                label="Active projects"
                value={String(usage.data.projects_active)}
                detail={`${usage.data.projects_archived} archived`}
              />
              <Stat
                label="Media assets"
                value={String(usage.data.assets_by_kind.reduce((sum, item) => sum + item.count, 0))}
                detail={
                  usage.data.assets_by_kind
                    .map((item) => `${item.count} ${item.kind}`)
                    .join(" · ") || "None yet"
                }
              />
              <Stat
                label="Running jobs"
                value={String((jobs.running ?? 0) + (jobs.queued ?? 0))}
                detail={`${jobs.completed ?? 0} completed · ${jobs.failed ?? 0} failed`}
              />
              <div className="border-line flex flex-col gap-2 border-l pl-4">
                <span className="text-ink-subtle text-xs">Storage</span>
                <span className="text-ink text-2xl font-semibold tracking-tight tabular-nums">
                  {formatBytes(usage.data.storage_bytes)}
                </span>
                <ProgressBar value={usage.data.storage_bytes / usage.data.quota_bytes} />
                <span className="text-ink-muted text-xs">
                  of {formatBytes(usage.data.quota_bytes)} quota
                </span>
              </div>
            </div>
          ) : (
            <Notice tone="danger">Usage could not be loaded.</Notice>
          )}
          <Section
            title="Recent projects"
            action={
              <Link href="/projects" className="text-primary-strong text-xs hover:underline">
                All projects
              </Link>
            }
          >
            {projects.data?.items.length ? (
              <ul className="divide-line border-line divide-y rounded-lg border">
                {projects.data.items.map((project) => (
                  <li
                    key={project.id}
                    className="flex items-center justify-between px-4 py-3 text-sm"
                  >
                    <span className="text-ink">{project.name}</span>
                    <span className="text-ink-subtle text-xs">
                      {formatRelative(project.updated_at)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState
                title="No projects yet"
                action={
                  <Link href="/projects" className="text-primary-strong text-sm hover:underline">
                    Create a project
                  </Link>
                }
              />
            )}
          </Section>
          <Section title="Recent media">
            {assets.data?.items.length ? (
              <ul className="divide-line border-line divide-y rounded-lg border">
                {assets.data.items.map((asset) => (
                  <li key={asset.id} className="flex items-center gap-3 px-4 py-3 text-sm">
                    <Badge>{asset.kind}</Badge>
                    <span className="text-ink min-w-0 flex-1 truncate">
                      {asset.original_filename}
                    </span>
                    <span className="text-ink-subtle text-xs">
                      {formatRelative(asset.created_at)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState
                title="No media yet"
                action={
                  <Link href="/assets" className="text-primary-strong text-sm hover:underline">
                    Upload media
                  </Link>
                }
              />
            )}
          </Section>
        </div>
        <div className="flex flex-col gap-10">
          <Section title="System health">
            {readiness.data ? (
              <ul className="flex flex-col gap-2 text-sm">
                {readiness.data.components.map((component) => (
                  <li key={component.name} className="flex items-center justify-between">
                    <span className="text-ink-muted capitalize">{component.name}</span>
                    <Badge tone={component.healthy ? "success" : "danger"}>
                      {component.healthy ? "Healthy" : component.detail || "Unavailable"}
                    </Badge>
                  </li>
                ))}
              </ul>
            ) : (
              <Spinner />
            )}
          </Section>
          <Section title="Active jobs">
            <JobList filters={{ status: "running", limit: 5 }} compact />
          </Section>
        </div>
      </div>
    </div>
  );
}
