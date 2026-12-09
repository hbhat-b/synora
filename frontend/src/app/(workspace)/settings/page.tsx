"use client";

import { Moon, Sun } from "lucide-react";

import { PageHeader, Section } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/feedback";
import { useSession } from "@/features/auth/api";
import { useThemeStore } from "@/stores/theme-store";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="border-line flex items-center justify-between border-b py-3 text-sm last:border-0">
      <span className="text-ink-muted">{label}</span>
      <span className="text-ink">{children}</span>
    </div>
  );
}

export default function SettingsPage() {
  const { data: user } = useSession();
  const theme = useThemeStore((state) => state.theme);
  const setTheme = useThemeStore((state) => state.setTheme);

  return (
    <div>
      <PageHeader title="Settings" description="Account, workspace and interface preferences." />
      <div className="flex max-w-2xl flex-col gap-10 px-8 py-8">
        <Section title="Account">
          <div className="border-line rounded-lg border px-4">
            <Row label="Name">{user?.display_name}</Row>
            <Row label="Email">{user?.email}</Row>
            <Row label="Role">
              <Badge tone="primary">{user?.workspace.role}</Badge>
            </Row>
          </div>
        </Section>
        <Section title="Workspace">
          <div className="border-line rounded-lg border px-4">
            <Row label="Name">{user?.workspace.name}</Row>
            <Row label="Identifier">
              <span className="font-mono text-xs">{user?.workspace.slug}</span>
            </Row>
          </div>
        </Section>
        <Section title="Appearance">
          <div className="flex gap-2" role="radiogroup" aria-label="Theme">
            <Button
              variant={theme === "dark" ? "primary" : "secondary"}
              role="radio"
              aria-checked={theme === "dark"}
              onClick={() => setTheme("dark")}
            >
              <Moon /> Dark
            </Button>
            <Button
              variant={theme === "light" ? "primary" : "secondary"}
              role="radio"
              aria-checked={theme === "light"}
              onClick={() => setTheme("light")}
            >
              <Sun /> Light
            </Button>
          </div>
        </Section>
      </div>
    </div>
  );
}
