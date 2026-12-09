import { useId } from "react";

import { cn } from "@/lib/utils";

export function LogoMark({ className, title = "Synora" }: { className?: string; title?: string }) {
  const gradientId = useId();
  return (
    <svg
      viewBox="0 0 32 32"
      fill="none"
      role="img"
      aria-label={title}
      className={cn("size-7", className)}
    >
      <defs>
        <linearGradient
          id={gradientId}
          x1="2"
          y1="16"
          x2="30"
          y2="16"
          gradientUnits="userSpaceOnUse"
        >
          <stop offset="0" stopColor="#6366F1" />
          <stop offset="0.55" stopColor="#A78BFA" />
          <stop offset="1" stopColor="#2DD4BF" />
        </linearGradient>
      </defs>
      <g fill={`url(#${gradientId})`}>
        <rect x="2" y="13" width="2.6" height="6" rx="1.3" />
        <rect x="6.6" y="9" width="2.6" height="14" rx="1.3" />
        <rect x="22.8" y="9" width="2.6" height="14" rx="1.3" />
        <rect x="27.4" y="13" width="2.6" height="6" rx="1.3" />
      </g>
      <circle cx="16" cy="16" r="5.2" stroke={`url(#${gradientId})`} strokeWidth="2.6" />
      <circle cx="16" cy="16" r="1.4" fill="#2DD4BF" />
    </svg>
  );
}

export function Wordmark({
  className,
  compact = false,
}: {
  className?: string;
  compact?: boolean;
}) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <LogoMark />
      {compact ? null : (
        <span className="text-ink text-[17px] font-semibold tracking-[-0.02em]">Synora</span>
      )}
    </span>
  );
}
