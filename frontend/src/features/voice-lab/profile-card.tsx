"use client";

import { ShieldOff, Trash2 } from "lucide-react";

import { MediaPlayer } from "@/components/shared/media-player";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/feedback";
import { useDeleteProfile, useRevokeConsent } from "@/features/voice-lab/api";
import type { VoiceProfile } from "@/lib/api/types";
import { formatRelative } from "@/lib/utils";

interface Check {
  name: string;
  status: string;
  value: number | string | null;
  message: string;
}

const TONES = {
  pass: "success",
  warn: "warning",
  fail: "danger",
  not_assessed: "neutral",
} as const;

export function ProfileCard({ profile }: { profile: VoiceProfile }) {
  const revoke = useRevokeConsent();
  const remove = useDeleteProfile();
  const report = profile.quality_report as {
    checks?: Check[];
    registration?: string;
    passed?: boolean;
  };
  const consent = profile.consents?.[0];
  const analyzing = !report.checks;

  return (
    <li className="flex flex-col gap-3 px-5 py-4">
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <span className="text-ink font-medium">{profile.name}</span>
            <Badge>v{profile.version}</Badge>
            <Badge>{profile.language}</Badge>
            {profile.consent_active ? (
              <Badge tone="success">consent active</Badge>
            ) : (
              <Badge tone="danger">consent revoked</Badge>
            )}
          </div>
          {consent ? (
            <p className="text-ink-subtle mt-1 text-xs">
              Speaker {consent.speaker_name} · {consent.scope} scope · recorded{" "}
              {formatRelative(consent.consented_at)}
              {consent.revoked_at ? ` · revoked ${formatRelative(consent.revoked_at)}` : ""}
            </p>
          ) : null}
        </div>
        {profile.consent_active ? (
          <Button
            size="sm"
            variant="ghost"
            loading={revoke.isPending}
            onClick={() => {
              const deleteReference = window.confirm(
                "Revoke consent? Generation with this voice will stop immediately.\n\nPress OK to also delete the reference recording, or Cancel to keep it.",
              );
              revoke.mutate({ id: profile.id, deleteReference });
            }}
          >
            <ShieldOff /> Revoke consent
          </Button>
        ) : null}
        <Button
          size="sm"
          variant="ghost"
          aria-label={`Delete ${profile.name}`}
          onClick={() => {
            if (
              window.confirm(
                `Delete ${profile.name}? Consent is revoked and the reference is removed.`,
              )
            )
              remove.mutate(profile.id);
          }}
        >
          <Trash2 />
        </Button>
      </div>
      {profile.reference_asset_id ? (
        <MediaPlayer assetId={profile.reference_asset_id} kind="audio" />
      ) : (
        <p className="text-ink-subtle text-xs">Reference recording deleted.</p>
      )}
      {analyzing ? (
        <p className="text-ink-subtle text-xs">Analyzing reference quality…</p>
      ) : (
        <div className="flex flex-col gap-1.5">
          <ul className="grid grid-cols-2 gap-x-6 gap-y-1">
            {report.checks?.map((check) => (
              <li
                key={check.name}
                className="flex items-center justify-between gap-2 text-xs"
                title={check.message}
              >
                <span className="text-ink-muted capitalize">{check.name.replace(/_/g, " ")}</span>
                <Badge tone={TONES[check.status as keyof typeof TONES] ?? "neutral"}>
                  {check.status.replace("_", " ")}
                  {check.value !== null ? ` · ${check.value}` : ""}
                </Badge>
              </li>
            ))}
          </ul>
          {report.registration ? (
            <p className="text-ink-subtle text-xs">{report.registration}</p>
          ) : null}
        </div>
      )}
    </li>
  );
}
