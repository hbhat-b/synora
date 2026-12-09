"use client";

import { FolderKanban, Plus, Search } from "lucide-react";
import { useDeferredValue, useState } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState, Notice } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { useCreateProject, useProjects } from "@/features/projects/api";
import { ProjectRow } from "@/features/projects/project-row";
import { ApiError } from "@/lib/api/client";

export default function ProjectsPage() {
  const [search, setSearch] = useState("");
  const [showArchived, setShowArchived] = useState(false);
  const [newName, setNewName] = useState("");
  const deferredSearch = useDeferredValue(search);
  const projects = useProjects({ search: deferredSearch, include_archived: showArchived });
  const create = useCreateProject();

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const name = newName.trim();
    if (!name) return;
    create.mutate({ name, description: "" }, { onSuccess: () => setNewName("") });
  };

  return (
    <div>
      <PageHeader
        title="Projects"
        description="Group scripts, recordings, timelines and exports."
      />
      <div className="flex flex-col gap-6 px-8 py-6">
        <div className="flex flex-wrap items-center gap-3">
          <form onSubmit={submit} className="flex items-center gap-2">
            <Input
              placeholder="New project name"
              aria-label="New project name"
              value={newName}
              onChange={(event) => setNewName(event.target.value)}
              className="w-64"
              maxLength={200}
            />
            <Button type="submit" loading={create.isPending} disabled={!newName.trim()}>
              <Plus /> Create
            </Button>
          </form>
          <div className="relative ml-auto">
            <Search className="text-ink-subtle pointer-events-none absolute top-2.5 left-2.5 size-4" />
            <Input
              placeholder="Search projects"
              aria-label="Search projects"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              className="w-64 pl-8"
            />
          </div>
          <label className="text-ink-muted flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={showArchived}
              onChange={(event) => setShowArchived(event.target.checked)}
              className="accent-primary"
            />
            Show archived
          </label>
        </div>
        {create.error instanceof ApiError ? (
          <Notice tone="danger">{create.error.message}</Notice>
        ) : null}
        <div className="border-line overflow-hidden rounded-lg border">
          {projects.isPending ? (
            <div className="text-ink-muted flex justify-center py-16">
              <Spinner label="Loading projects" />
            </div>
          ) : projects.isError ? (
            <div className="p-4">
              <Notice tone="danger">Projects could not be loaded.</Notice>
            </div>
          ) : projects.data.items.length === 0 ? (
            <EmptyState
              icon={<FolderKanban />}
              title={search ? "No matching projects" : "No projects yet"}
              description={
                search ? "Try a different search." : "Create a project to organize your media."
              }
            />
          ) : (
            <table className="w-full text-sm">
              <thead className="border-line bg-surface text-ink-subtle border-b text-left text-xs">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Name</th>
                  <th className="px-4 py-2.5 font-medium">Updated</th>
                  <th className="px-4 py-2.5 font-medium">Created</th>
                  <th className="px-4 py-2.5" aria-label="Actions" />
                </tr>
              </thead>
              <tbody>
                {projects.data.items.map((project) => (
                  <ProjectRow key={project.id} project={project} />
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
