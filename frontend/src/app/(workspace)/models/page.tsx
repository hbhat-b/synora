"use client";

import { Download, Trash2 } from "lucide-react";

import { PageHeader, Section } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Badge, Notice, ProgressBar } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { hasPermission, useSession } from "@/features/auth/api";
import { useJobs } from "@/features/jobs/api";
import { useHardware, useInstallModel, useModels, useRemoveModel } from "@/features/models/api";
import { ApiError } from "@/lib/api/client";
import type { ModelInfo } from "@/lib/api/types";
import { formatBytes } from "@/lib/utils";

const STATUS_TONE = {
  installed: "success",
  available: "success",
  not_installed: "neutral",
  unavailable: "warning",
} as const;

function HardwarePanel() {
  const hardware = useHardware();
  if (!hardware.data) return <Spinner label="Detecting hardware" />;
  const report = hardware.data;
  const rows: [string, string][] = [
    ["System", report.operating_system],
    ["CPU", `${report.cpu} · ${report.cpu_cores} threads`],
    ["Memory", `${report.ram_available_gb} GB free of ${report.ram_total_gb} GB`],
    [
      "GPU",
      report.gpus.length
        ? report.gpus
            .map((gpu) => `${gpu.name} (${Math.round(gpu.memory_total_mb / 1024)} GB)`)
            .join(", ")
        : "No NVIDIA GPU",
    ],
    ["CUDA", report.cuda_available ? "Available" : "Not available"],
    ["PyTorch", report.torch_version ?? "Not installed"],
    ["FFmpeg", report.ffmpeg ?? "Not installed"],
    ["Model disk free", `${report.disk_free_gb} GB`],
  ];
  return (
    <div className="flex flex-col gap-3">
      <dl className="border-line rounded-lg border px-4">
        {rows.map(([label, value]) => (
          <div
            key={label}
            className="border-line flex justify-between gap-4 border-b py-2 text-xs last:border-0"
          >
            <dt className="text-ink-subtle">{label}</dt>
            <dd className="text-ink text-right">{value}</dd>
          </div>
        ))}
      </dl>
      {report.notes.map((note) => (
        <Notice key={note} tone="warning">
          {note}
        </Notice>
      ))}
    </div>
  );
}

function ModelRow({
  model,
  job,
  canManage,
}: {
  model: ModelInfo;
  job?: { progress: number; stage: string };
  canManage: boolean;
}) {
  const install = useInstallModel();
  const remove = useRemoveModel();
  const error = install.error ?? remove.error;
  return (
    <li className="flex flex-col gap-3 px-5 py-4">
      <div className="flex items-start gap-4">
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <div className="flex items-center gap-2">
            <span className="text-ink font-medium">{model.name}</span>
            <Badge tone={STATUS_TONE[model.status as keyof typeof STATUS_TONE] ?? "neutral"}>
              {model.status.replace("_", " ")}
            </Badge>
            <Badge>{model.kind}</Badge>
            {model.gpu_required ? (
              <Badge tone="warning">GPU required</Badge>
            ) : (
              <Badge>CPU capable</Badge>
            )}
          </div>
          <p className="text-ink-muted text-sm">{model.description}</p>
          <p className="text-ink-subtle text-xs">
            {model.license} · version {model.version}
            {model.approximate_bytes ? ` · ≈ ${formatBytes(model.approximate_bytes)} download` : ""}
            {model.installed_bytes ? ` · ${formatBytes(model.installed_bytes)} on disk` : ""}
          </p>
          {model.status_detail ? (
            <p className="text-warning text-xs">{model.status_detail}</p>
          ) : null}
        </div>
        {canManage && model.deployment === "local" ? (
          model.status === "installed" ? (
            <Button
              variant="ghost"
              size="sm"
              loading={remove.isPending}
              onClick={() => {
                if (window.confirm(`Remove ${model.name} weights from disk?`))
                  remove.mutate(model.id);
              }}
            >
              <Trash2 /> Remove
            </Button>
          ) : (
            <Button
              size="sm"
              loading={install.isPending}
              disabled={Boolean(job)}
              onClick={() => {
                if (
                  window.confirm(
                    `Download ${model.name} (≈ ${formatBytes(model.approximate_bytes)}) from Hugging Face?`,
                  )
                ) {
                  install.mutate(model.id);
                }
              }}
            >
              <Download /> Install
            </Button>
          )
        ) : null}
      </div>
      {job ? (
        <div className="flex items-center gap-3">
          <ProgressBar value={job.progress} className="flex-1" />
          <span className="text-ink-muted w-24 text-right text-xs tabular-nums">
            {Math.round(job.progress * 100)}% downloaded
          </span>
        </div>
      ) : null}
      {error instanceof ApiError ? <Notice tone="danger">{error.message}</Notice> : null}
    </li>
  );
}

export default function ModelsPage() {
  const { data: user } = useSession();
  const running = useJobs({ kind: "model.install", status: "running" }, { poll: true });
  const active = running.data?.items ?? [];
  const models = useModels(active.length > 0);
  const canManage = hasPermission(user, "manage_models");

  return (
    <div>
      <PageHeader
        title="Model Manager"
        description="Models are only downloaded when an administrator installs them."
      />
      <div className="grid grid-cols-1 gap-10 px-8 py-8 xl:grid-cols-[1fr_360px]">
        <Section title="Models">
          {models.isPending ? (
            <Spinner />
          ) : (
            <ul className="divide-line border-line divide-y rounded-lg border">
              {models.data?.map((model) => {
                const job = active.find((item) => item.parameters.model_id === model.id);
                return <ModelRow key={model.id} model={model} job={job} canManage={canManage} />;
              })}
            </ul>
          )}
        </Section>
        <Section title="Hardware">
          <HardwarePanel />
        </Section>
      </div>
    </div>
  );
}
