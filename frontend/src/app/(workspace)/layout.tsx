"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Sidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { Notice } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { useSession } from "@/features/auth/api";

export default function WorkspaceLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const session = useSession();

  useEffect(() => {
    if (session.isSuccess && session.data === null) {
      router.replace(`/auth/sign-in?next=${encodeURIComponent(pathname)}`);
    }
  }, [session.isSuccess, session.data, pathname, router]);

  if (session.isError) {
    return (
      <div className="mx-auto max-w-md pt-32">
        <Notice tone="danger" title="Synora API unreachable">
          The backend did not respond. Check that the API is running and reload this page.
        </Notice>
      </div>
    );
  }
  if (!session.data) {
    return (
      <div className="text-ink-muted flex h-dvh items-center justify-center">
        <Spinner label="Loading workspace" />
      </div>
    );
  }
  return (
    <div className="flex h-dvh overflow-hidden">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar />
        <main className="min-h-0 flex-1 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
