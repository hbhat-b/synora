"use client";

import { CheckCircle2, CircleAlert, Info, X } from "lucide-react";
import Link from "next/link";

import { cn } from "@/lib/utils";
import { useToastStore, type ToastTone } from "@/stores/toast-store";

const icons: Record<ToastTone, typeof Info> = {
  info: Info,
  success: CheckCircle2,
  danger: CircleAlert,
};
const tones: Record<ToastTone, string> = {
  info: "text-primary-strong",
  success: "text-teal",
  danger: "text-danger",
};

export function Toaster() {
  const toasts = useToastStore((state) => state.toasts);
  const dismiss = useToastStore((state) => state.dismiss);
  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-80 flex-col gap-2"
    >
      {toasts.map((toast) => {
        const Icon = icons[toast.tone];
        return (
          <div
            key={toast.id}
            className="border-line bg-surface-raised pointer-events-auto flex gap-3 rounded-md border px-3.5 py-3 shadow-lg shadow-black/20"
          >
            <Icon className={cn("mt-0.5 size-4 shrink-0", tones[toast.tone])} aria-hidden />
            <div className="flex min-w-0 flex-1 flex-col gap-0.5 text-sm">
              <p className="text-ink font-medium">{toast.title}</p>
              {toast.description ? (
                <p className="text-ink-muted truncate">{toast.description}</p>
              ) : null}
              {toast.href ? (
                <Link href={toast.href} className="text-primary-strong text-xs hover:underline">
                  Open
                </Link>
              ) : null}
            </div>
            <button
              type="button"
              onClick={() => dismiss(toast.id)}
              className="text-ink-subtle hover:text-ink"
              aria-label="Dismiss notification"
            >
              <X className="size-4" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
