import type { components } from "@/lib/api/generated/schema";

type Schemas = components["schemas"];

export type CurrentUser = Schemas["CurrentUser"];
export type SessionResponse = Schemas["SessionResponse"];
export type SetupStatus = Schemas["SetupStatus"];
export type Project = Schemas["ProjectRead"];
export type ProjectCreate = Schemas["ProjectCreate"];
export type ProjectUpdate = Schemas["ProjectUpdate"];
export type Folder = Schemas["FolderRead"];
export type Asset = Schemas["AssetRead"];
export type Job = Schemas["JobRead"];
export type JobEvent = Schemas["JobEventRead"];
export type ReadinessReport = Schemas["ReadinessReport"];
export type UsageSummary = Schemas["UsageSummary"];

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export type JobStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export const TERMINAL_JOB_STATUSES: ReadonlySet<string> = new Set([
  "completed",
  "failed",
  "cancelled",
]);
