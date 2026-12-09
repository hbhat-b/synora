"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { Wordmark } from "@/components/shared/logo";
import { NAVIGATION, findNavItem } from "@/config/navigation";
import { hasPermission, useSession } from "@/features/auth/api";
import { cn } from "@/lib/utils";

export function Sidebar() {
  const pathname = usePathname();
  const active = findNavItem(pathname);
  const { data: user } = useSession();

  return (
    <aside className="border-line bg-surface flex h-dvh w-60 shrink-0 flex-col border-r">
      <div className="flex h-14 items-center px-4">
        <Link href="/dashboard" aria-label="Synora overview">
          <Wordmark />
        </Link>
      </div>
      <nav aria-label="Primary" className="flex-1 overflow-y-auto px-2.5 pb-6">
        {NAVIGATION.map((section) => (
          <div key={section.title} className="mt-5 first:mt-2">
            <p className="text-ink-subtle px-2 pb-1.5 text-[11px] font-medium tracking-[0.08em] uppercase">
              {section.title}
            </p>
            <ul className="flex flex-col gap-px">
              {section.items
                .filter((item) => !item.permission || hasPermission(user, item.permission))
                .map((item) => {
                  const isActive = active?.href === item.href;
                  const Icon = item.icon;
                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        aria-current={isActive ? "page" : undefined}
                        className={cn(
                          "group flex h-8 items-center gap-2.5 rounded-md px-2 text-[13px] transition-colors",
                          isActive
                            ? "bg-primary-soft text-ink"
                            : "text-ink-muted hover:bg-surface-raised hover:text-ink",
                        )}
                      >
                        <Icon
                          className={cn(
                            "size-4",
                            isActive ? "text-primary-strong" : "text-ink-subtle",
                          )}
                          aria-hidden
                        />
                        <span className="flex-1 truncate">{item.label}</span>
                        {item.status === "planned" ? (
                          <span
                            className="text-ink-subtle text-[10px]"
                            title={`Planned for phase ${item.phase}`}
                          >
                            Planned
                          </span>
                        ) : null}
                      </Link>
                    </li>
                  );
                })}
            </ul>
          </div>
        ))}
      </nav>
      <div className="border-line text-ink-subtle border-t px-4 py-3 text-[11px]">
        Where voice meets vision.
      </div>
    </aside>
  );
}
