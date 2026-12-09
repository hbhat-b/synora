"use client";

import { AudioLines } from "lucide-react";

import { PageHeader, Section } from "@/components/shared/page-header";
import { EmptyState } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { GenerationPanel } from "@/features/voice/generation-panel";
import { useProfiles } from "@/features/voice-lab/api";
import { ProfileCard } from "@/features/voice-lab/profile-card";
import { ProfileForm } from "@/features/voice-lab/profile-form";
import { VoiceLibrary } from "@/features/voice-lab/voice-library";

export default function VoiceLabPage() {
  const profiles = useProfiles();
  const list = profiles.data;

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="Voice Lab"
        description="Built-in voices, and consent-based voice profiles from your own recordings."
      />
      <div className="flex min-h-0 flex-1">
        <div className="flex min-w-0 flex-1 flex-col gap-10 overflow-y-auto px-8 py-6">
          <Section title="Preview">
            <GenerationPanel />
          </Section>
          <Section title="Voice profiles">
            {profiles.isPending ? (
              <Spinner />
            ) : !list?.length ? (
              <EmptyState
                icon={<AudioLines />}
                title="No voice profiles"
                description="Create a profile from a consented reference recording."
              />
            ) : (
              <ul className="divide-line border-line divide-y rounded-lg border">
                {list.map((profile) => (
                  <ProfileCard key={profile.id} profile={profile} />
                ))}
              </ul>
            )}
          </Section>
          <Section title="Voice library">
            <VoiceLibrary />
          </Section>
        </div>
        <aside className="border-line bg-surface w-96 shrink-0 overflow-y-auto border-l px-6 py-6">
          <Section title="New voice profile">
            <ProfileForm />
          </Section>
        </aside>
      </div>
    </div>
  );
}
