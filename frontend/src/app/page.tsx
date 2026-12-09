import { ArrowRight, Lock, Server, ShieldCheck } from "lucide-react";
import Link from "next/link";

import { Wordmark } from "@/components/shared/logo";
import { HeroSignal } from "@/components/shared/hero-signal";
import { Button } from "@/components/ui/button";

const MODULES = [
  ["Voice", "Natural multilingual narration with pronunciation control."],
  ["Listen", "Transcription with word-level timestamps and editable transcripts."],
  ["Voice Lab", "Voice profiles and cloning, gated by recorded consent."],
  ["Lexicon", "Dictionaries that fix pronunciation while keeping captions correct."],
  ["Audio", "Non-destructive cleanup, loudness, ducking and enhancement."],
  ["Studio", "Multi-track video editing on an explicit timeline."],
  ["Sync", "Scene-aware mapping of new narration onto existing footage."],
  ["Captions", "Subtitle generation, styling, burn-in and removal."],
] as const;

const PRINCIPLES = [
  {
    icon: Server,
    title: "Runs on your hardware",
    body: "Inference and media processing stay inside your deployment. No mandatory cloud AI services.",
  },
  {
    icon: ShieldCheck,
    title: "Consent before cloning",
    body: "Every cloned voice carries a consent record. Revoking it blocks further generation.",
  },
  {
    icon: Lock,
    title: "Isolated workspaces",
    body: "Tenant-scoped data, role-based access, audit trails and scoped API keys.",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-dvh">
      <header className="mx-auto flex h-16 max-w-6xl items-center justify-between px-8">
        <Wordmark />
        <nav className="flex items-center gap-2">
          <Button variant="ghost" asChild>
            <Link href="/auth/sign-in">Sign in</Link>
          </Button>
        </nav>
      </header>

      <section className="relative overflow-hidden">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0"
          style={{ background: "var(--syn-gradient-subtle)" }}
        />
        <div className="relative mx-auto grid max-w-6xl grid-cols-1 items-center gap-16 px-8 pt-20 pb-24 lg:grid-cols-[1.1fr_1fr]">
          <div className="flex flex-col gap-7">
            <p className="text-ink-subtle text-xs font-medium tracking-[0.2em] uppercase">
              Voice · Vision · Intelligence
            </p>
            <h1 className="text-ink text-5xl leading-[1.05] font-semibold tracking-[-0.035em]">
              Where voice <span className="syn-gradient-text">meets vision.</span>
            </h1>
            <p className="text-ink-muted max-w-lg text-base leading-relaxed">
              Synora is a self-hosted media production platform. Generate narration, transcribe
              recordings, engineer audio and synchronize new voice-over with existing video, scene
              by scene.
            </p>
            <div className="flex gap-3">
              <Button size="lg" asChild>
                <Link href="/auth/sign-in">
                  Open workspace <ArrowRight />
                </Link>
              </Button>
              <Button size="lg" variant="outline" asChild>
                <Link href="/auth/setup">Set up a deployment</Link>
              </Button>
            </div>
          </div>
          <HeroSignal />
        </div>
      </section>

      <section className="border-line border-t">
        <div className="mx-auto max-w-6xl px-8 py-20">
          <h2 className="text-ink max-w-xl text-2xl font-semibold tracking-tight">
            More than a voice generator — an end-to-end production pipeline.
          </h2>
          <dl className="mt-12 grid grid-cols-1 gap-x-12 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
            {MODULES.map(([name, body]) => (
              <div key={name} className="border-line flex flex-col gap-1.5 border-t pt-4">
                <dt className="text-ink text-sm font-medium">Synora {name}</dt>
                <dd className="text-ink-muted text-sm leading-relaxed">{body}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className="border-line bg-surface border-t">
        <div className="mx-auto grid max-w-6xl grid-cols-1 gap-10 px-8 py-20 md:grid-cols-3">
          {PRINCIPLES.map(({ icon: Icon, title, body }) => (
            <div key={title} className="flex flex-col gap-3">
              <Icon className="text-teal size-5" aria-hidden />
              <h3 className="text-ink text-sm font-medium">{title}</h3>
              <p className="text-ink-muted text-sm leading-relaxed">{body}</p>
            </div>
          ))}
        </div>
      </section>

      <footer className="border-line border-t">
        <div className="text-ink-subtle mx-auto flex max-w-6xl items-center justify-between px-8 py-8 text-xs">
          <span>Synora — Where voice meets vision.</span>
          <span>Self-hosted media intelligence</span>
        </div>
      </footer>
    </div>
  );
}
