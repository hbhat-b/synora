import type { ReactNode } from "react";

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="border-line flex items-end justify-between gap-6 border-b px-8 pt-8 pb-6">
      <div className="flex min-w-0 flex-col gap-1">
        <h1 className="text-ink text-xl font-semibold tracking-tight">{title}</h1>
        {description ? <p className="text-ink-muted text-sm">{description}</p> : null}
      </div>
      {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function Section({
  title,
  action,
  children,
  className,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={className}>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-ink-subtle text-xs font-medium tracking-[0.08em] uppercase">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
