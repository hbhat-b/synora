"use client";

import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { Archive, ArchiveRestore, Copy, MoreHorizontal, Pencil, Trash2 } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import { useDeleteProject, useDuplicateProject, useUpdateProject } from "@/features/projects/api";
import type { Project } from "@/lib/api/types";
import { formatRelative } from "@/lib/utils";

const itemClass =
  "flex cursor-pointer items-center gap-2 rounded-sm px-2.5 py-1.5 text-ink-muted outline-none data-highlighted:bg-line data-highlighted:text-ink";

export function ProjectRow({ project }: { project: Project }) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(project.name);
  const update = useUpdateProject();
  const duplicate = useDuplicateProject();
  const remove = useDeleteProject();

  const commitRename = () => {
    setEditing(false);
    const trimmed = name.trim();
    if (trimmed && trimmed !== project.name) update.mutate({ id: project.id, name: trimmed });
    else setName(project.name);
  };

  return (
    <tr className="group border-line hover:bg-surface border-b last:border-0">
      <td className="px-4 py-3">
        {editing ? (
          <Input
            autoFocus
            value={name}
            aria-label="Project name"
            onChange={(event) => setName(event.target.value)}
            onBlur={commitRename}
            onKeyDown={(event) => {
              if (event.key === "Enter") commitRename();
              if (event.key === "Escape") {
                setName(project.name);
                setEditing(false);
              }
            }}
            className="h-8 max-w-sm"
          />
        ) : (
          <div className="flex items-center gap-2">
            <span className="text-ink font-medium">{project.name}</span>
            {project.archived_at ? <Badge>Archived</Badge> : null}
          </div>
        )}
        {project.description ? (
          <p className="text-ink-muted mt-0.5 line-clamp-1 text-xs">{project.description}</p>
        ) : null}
      </td>
      <td className="text-ink-muted px-4 py-3 text-xs">{formatRelative(project.updated_at)}</td>
      <td className="text-ink-muted px-4 py-3 text-xs">{formatRelative(project.created_at)}</td>
      <td className="w-12 px-2 py-3 text-right">
        <DropdownMenu.Root>
          <DropdownMenu.Trigger
            className="text-ink-subtle hover:bg-surface-raised hover:text-ink rounded-md p-1.5"
            aria-label={`Actions for ${project.name}`}
          >
            <MoreHorizontal className="size-4" />
          </DropdownMenu.Trigger>
          <DropdownMenu.Portal>
            <DropdownMenu.Content
              align="end"
              className="border-line bg-surface-raised z-50 min-w-44 rounded-md border p-1 text-sm shadow-xl shadow-black/30"
            >
              <DropdownMenu.Item className={itemClass} onSelect={() => setEditing(true)}>
                <Pencil className="size-4" /> Rename
              </DropdownMenu.Item>
              <DropdownMenu.Item
                className={itemClass}
                onSelect={() => duplicate.mutate(project.id)}
              >
                <Copy className="size-4" /> Duplicate
              </DropdownMenu.Item>
              <DropdownMenu.Item
                className={itemClass}
                onSelect={() => update.mutate({ id: project.id, archived: !project.archived_at })}
              >
                {project.archived_at ? (
                  <ArchiveRestore className="size-4" />
                ) : (
                  <Archive className="size-4" />
                )}
                {project.archived_at ? "Restore" : "Archive"}
              </DropdownMenu.Item>
              <DropdownMenu.Separator className="bg-line my-1 h-px" />
              <DropdownMenu.Item
                className={`${itemClass} data-highlighted:text-danger`}
                onSelect={() => {
                  if (window.confirm(`Delete "${project.name}"? Media assets are kept.`)) {
                    remove.mutate(project.id);
                  }
                }}
              >
                <Trash2 className="size-4" /> Delete
              </DropdownMenu.Item>
            </DropdownMenu.Content>
          </DropdownMenu.Portal>
        </DropdownMenu.Root>
      </td>
    </tr>
  );
}
