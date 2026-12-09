"use client";

import { usePathname } from "next/navigation";

import { PageHeader } from "@/components/shared/page-header";
import { Notice } from "@/components/ui/feedback";
import { findNavItem } from "@/config/navigation";

/** Honest placeholder for modules whose implementation phase has not been delivered yet. */
export function PlannedModule() {
  const item = findNavItem(usePathname());
  const title = item?.label ?? "Module";
  return (
    <div>
      <PageHeader title={title} description={item?.description} />
      <div className="max-w-2xl px-8 py-8">
        <Notice tone="info" title="Not available yet">
          {title} is scheduled for implementation phase {item?.phase ?? "—"}. No controls are shown
          until the feature works end to end. Progress is tracked in IMPLEMENTATION_PLAN.md.
        </Notice>
      </div>
    </div>
  );
}
