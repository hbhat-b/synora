import { create } from "zustand";
import { persist } from "zustand/middleware";

export interface VoiceSettings {
  providerId: string;
  language: string;
  voice: string;
  parameters: Record<string, number>;
  sentencePauseMs: number;
  paragraphPauseMs: number;
  projectId: string;
}

interface VoiceEditorState {
  script: string;
  title: string;
  settings: VoiceSettings;
  activeGenerationId: string | null;
  activeJobId: string | null;
  setScript: (script: string) => void;
  setTitle: (title: string) => void;
  updateSettings: (patch: Partial<VoiceSettings>) => void;
  setParameter: (name: string, value: number) => void;
  setActive: (generationId: string | null, jobId: string | null) => void;
}

export const DEFAULT_SETTINGS: VoiceSettings = {
  providerId: "",
  language: "",
  voice: "",
  parameters: {},
  sentencePauseMs: 350,
  paragraphPauseMs: 800,
  projectId: "",
};

export const useVoiceEditor = create<VoiceEditorState>()(
  persist(
    (set) => ({
      script: "",
      title: "",
      settings: DEFAULT_SETTINGS,
      activeGenerationId: null,
      activeJobId: null,
      setScript: (script) => set({ script }),
      setTitle: (title) => set({ title }),
      updateSettings: (patch) => set((state) => ({ settings: { ...state.settings, ...patch } })),
      setParameter: (name, value) =>
        set((state) => ({
          settings: {
            ...state.settings,
            parameters: { ...state.settings.parameters, [name]: value },
          },
        })),
      setActive: (activeGenerationId, activeJobId) => set({ activeGenerationId, activeJobId }),
    }),
    { name: "synora.voice-editor", version: 1 },
  ),
);
