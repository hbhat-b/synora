"use client";

import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { LogOut, Moon, Sun } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";

import { ActiveJobsIndicator } from "@/components/layout/active-jobs";
import { Button } from "@/components/ui/button";
import { findNavItem } from "@/config/navigation";
import { useSession, useSignOut } from "@/features/auth/api";
import { useThemeStore } from "@/stores/theme-store";

export function Topbar() {
  const pathname = usePathname();
  const router = useRouter();
  const current = findNavItem(pathname);
  const { data: user } = useSession();
  const signOut = useSignOut();
  const theme = useThemeStore((state) => state.theme);
  const toggleTheme = useThemeStore((state) => state.toggle);

  const initials = (user?.display_name ?? "?")
    .split(/\s+/)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <header className="border-line flex h-14 shrink-0 items-center gap-3 border-b px-6">
      <nav aria-label="Breadcrumb" className="flex min-w-0 flex-1 items-center gap-2 text-sm">
        <span className="text-ink-subtle">{user?.workspace.name ?? "Workspace"}</span>
        <span className="text-ink-subtle">/</span>
        <span className="text-ink truncate font-medium">{current?.label ?? "Synora"}</span>
      </nav>
      <ActiveJobsIndicator />
      <Button
        variant="ghost"
        size="icon"
        onClick={toggleTheme}
        aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
      >
        {theme === "dark" ? <Sun /> : <Moon />}
      </Button>
      <DropdownMenu.Root>
        <DropdownMenu.Trigger asChild>
          <button
            type="button"
            className="bg-primary-soft text-primary-strong flex size-8 items-center justify-center rounded-full text-xs font-semibold"
            aria-label="Account menu"
          >
            {initials}
          </button>
        </DropdownMenu.Trigger>
        <DropdownMenu.Portal>
          <DropdownMenu.Content
            align="end"
            sideOffset={8}
            className="border-line bg-surface-raised z-50 min-w-56 rounded-md border p-1 text-sm shadow-xl shadow-black/30"
          >
            <div className="px-2.5 py-2">
              <p className="text-ink font-medium">{user?.display_name}</p>
              <p className="text-ink-muted text-xs">{user?.email}</p>
              <p className="text-ink-subtle mt-1 text-xs capitalize">{user?.workspace.role}</p>
            </div>
            <DropdownMenu.Separator className="bg-line my-1 h-px" />
            <DropdownMenu.Item
              onSelect={() =>
                signOut.mutate(undefined, { onSettled: () => router.replace("/auth/sign-in") })
              }
              className="text-ink-muted data-highlighted:bg-line data-highlighted:text-ink flex cursor-pointer items-center gap-2 rounded-sm px-2.5 py-1.5 outline-none"
            >
              <LogOut className="size-4" /> Sign out
            </DropdownMenu.Item>
          </DropdownMenu.Content>
        </DropdownMenu.Portal>
      </DropdownMenu.Root>
    </header>
  );
}
