import Link from "next/link";
import type { ReactNode } from "react";

import { Wordmark } from "@/components/shared/logo";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="syn-grid-bg relative flex min-h-dvh flex-col">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-80"
        style={{ background: "var(--syn-gradient-subtle)" }}
      />
      <header className="relative flex h-16 items-center px-8">
        <Link href="/" aria-label="Synora home">
          <Wordmark />
        </Link>
      </header>
      <main className="relative flex flex-1 items-start justify-center px-6 pt-16 pb-24">
        <div className="w-full max-w-sm">{children}</div>
      </main>
    </div>
  );
}
