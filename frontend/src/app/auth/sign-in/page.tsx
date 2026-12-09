"use client";

import Link from "next/link";
import { Suspense } from "react";

import { Spinner } from "@/components/ui/spinner";
import { useSetupStatus } from "@/features/auth/api";
import { SignInForm } from "@/features/auth/sign-in-form";

export default function SignInPage() {
  const setup = useSetupStatus();
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
        <p className="text-ink-muted text-sm">Access your Synora workspace.</p>
      </div>
      <Suspense fallback={<Spinner />}>
        <SignInForm />
      </Suspense>
      {setup.data?.setup_required ? (
        <p className="text-ink-muted text-sm">
          No accounts exist yet.{" "}
          <Link href="/auth/setup" className="text-primary-strong hover:underline">
            Set up the owner account
          </Link>
        </p>
      ) : null}
    </div>
  );
}
