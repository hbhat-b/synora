"use client";

import Link from "next/link";

import { Notice } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { useSetupStatus } from "@/features/auth/api";
import { SetupForm } from "@/features/auth/setup-form";

export default function SetupPage() {
  const setup = useSetupStatus();
  if (setup.isPending) return <Spinner label="Checking setup status" />;
  if (setup.isError) {
    return (
      <Notice tone="danger" title="Synora API unreachable">
        Start the backend and reload.
      </Notice>
    );
  }
  if (!setup.data.setup_required) {
    return (
      <Notice title="Setup already completed">
        An owner account exists.{" "}
        <Link href="/auth/sign-in" className="text-primary-strong hover:underline">
          Sign in
        </Link>{" "}
        instead. Additional members are invited by an administrator.
      </Notice>
    );
  }
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold tracking-tight">Set up Synora</h1>
        <p className="text-ink-muted text-sm">
          Create the owner account for this deployment. Public registration closes afterwards.
        </p>
      </div>
      <SetupForm />
    </div>
  );
}
