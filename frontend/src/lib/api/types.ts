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

export type TTSModel = Schemas["TTSModelRead"];
export type TTSVoice = Schemas["VoiceRead"];
export type TTSParameter = Schemas["ParameterRead"];
export type GenerateRequest = Schemas["GenerateRequest"];
export type TTSPreviewRequest = Schemas["PreviewRequest"];
export type Generation = Schemas["GenerationRead"];
export type GenerationAccepted = Schemas["GenerationAccepted"];
export type GenerationSegment = Schemas["SegmentRead"];
export type Dictionary = Schemas["DictionaryRead"];
export type LexiconEntry = Schemas["EntryRead"];
export type NormalizationPreview = Schemas["NormalizationPreview"];
export type ImportResult = Schemas["ImportResult"];
export type ModelInfo = Schemas["ModelRead"];

export type STTModel = Schemas["STTModelRead"];
export type Transcription = Schemas["TranscriptionRead"];
export type TranscriptSegment = Schemas["TranscriptSegmentRead"];
export type TranscriptWord = Schemas["WordRead"];
export type TranscribeRequest = Schemas["TranscribeRequest"];
export type TranscriptionAccepted = Schemas["TranscriptionAccepted"];
export type TranscriptVersion = Schemas["VersionRead"];

export type LibraryVoice = Schemas["LibraryVoice"];
export type VoiceProfile = Schemas["VoiceProfileRead"];
export type VoiceProfileAccepted = Schemas["VoiceProfileAccepted"];
export type AudioPreset = Schemas["PresetRead"];
export type AudioRenderRequest = Schemas["RenderRequest"];
export type AudioRenderAccepted = Schemas["RenderAccepted"];
export type AudioOperation = NonNullable<Schemas["RenderRequest"]["operations"]>[number];

export type Timeline = Schemas["TimelineRead"];
export type TimelineVersion = Schemas["TimelineVersionRead"];
export type TimelineDocument = Schemas["TimelineDocument"];
export type TimelineTrack = Schemas["Track"];
export type TimelineClip = NonNullable<TimelineTrack["clips"]>[number];
export type MediaClip = Schemas["MediaClip"];
export type SubtitleTrack = Schemas["SubtitleTrackRead"];
export type SubtitleCue = Schemas["CueRead"];
export type SubtitleStyle = Schemas["SubtitleStyle"];

export type SyncPlan = Schemas["SyncPlanRead"];
export type NarrationMapping = Schemas["MappingRead"];
export type VideoScene = Schemas["SceneRead"];
export type MapNarrationRequest = Schemas["MapNarrationRequest"];
