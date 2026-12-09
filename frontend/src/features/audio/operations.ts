import type { AudioOperation } from "@/lib/api/types";

export interface FieldSpec {
  key: string;
  label: string;
  kind: "number" | "select" | "boolean" | "asset";
  min?: number;
  max?: number;
  step?: number;
  options?: (string | number)[];
}

export interface OperationSpec {
  type: AudioOperation["type"];
  label: string;
  description: string;
  defaults: Record<string, unknown>;
  fields: FieldSpec[];
}

const num = (key: string, label: string, min: number, max: number, step = 0.1): FieldSpec => ({
  key,
  label,
  kind: "number",
  min,
  max,
  step,
});

export const OPERATION_SPECS: OperationSpec[] = [
  {
    type: "trim",
    label: "Trim",
    description: "Keep only a time range",
    defaults: { start: 0, end: null },
    fields: [num("start", "Start (s)", 0, 36000), num("end", "End (s)", 0, 36000)],
  },
  {
    type: "cut",
    label: "Cut range",
    description: "Remove a time range",
    defaults: { start: 0, end: 1 },
    fields: [num("start", "Start (s)", 0, 36000), num("end", "End (s)", 0, 36000)],
  },
  {
    type: "fade_in",
    label: "Fade in",
    description: "Gradual start",
    defaults: { seconds: 0.5 },
    fields: [num("seconds", "Seconds", 0.1, 30)],
  },
  {
    type: "fade_out",
    label: "Fade out",
    description: "Gradual ending",
    defaults: { seconds: 1 },
    fields: [num("seconds", "Seconds", 0.1, 30)],
  },
  {
    type: "gain",
    label: "Volume",
    description: "Gain in decibels",
    defaults: { db: 0 },
    fields: [num("db", "Gain (dB)", -30, 20, 0.5)],
  },
  {
    type: "highpass",
    label: "High-pass",
    description: "Remove low rumble",
    defaults: { frequency: 80 },
    fields: [num("frequency", "Cutoff (Hz)", 20, 400, 5)],
  },
  {
    type: "equalizer",
    label: "Equalizer band",
    description: "Boost or cut a frequency band",
    defaults: { bands: [{ frequency: 3000, gain_db: 2, q: 1 }] },
    fields: [],
  },
  {
    type: "denoise",
    label: "Noise reduction",
    description: "FFT spectral denoise (afftdn)",
    defaults: { strength: "light" },
    fields: [
      {
        key: "strength",
        label: "Strength",
        kind: "select",
        options: ["light", "medium", "strong"],
      },
    ],
  },
  {
    type: "breath_attenuation",
    label: "Breath attenuation",
    description: "Gate-based: lowers quiet sounds between phrases; breaths within speech are kept",
    defaults: { reduction_db: 8, threshold_db: -38 },
    fields: [
      num("reduction_db", "Reduction (dB)", 2, 20, 1),
      num("threshold_db", "Threshold (dBFS)", -60, -20, 1),
    ],
  },
  {
    type: "compress",
    label: "Compression",
    description: "Even out level differences",
    defaults: { threshold_db: -20, ratio: 2.5, attack_ms: 15, release_ms: 200, makeup_db: 0 },
    fields: [
      num("threshold_db", "Threshold (dB)", -50, 0, 1),
      num("ratio", "Ratio", 1, 20, 0.5),
      num("attack_ms", "Attack (ms)", 0.1, 500, 1),
      num("release_ms", "Release (ms)", 10, 3000, 10),
      num("makeup_db", "Makeup (dB)", 0, 18, 0.5),
    ],
  },
  {
    type: "speed",
    label: "Speed",
    description: "Pitch-preserving tempo change (atempo)",
    defaults: { factor: 1 },
    fields: [num("factor", "Factor", 0.5, 2, 0.01)],
  },
  {
    type: "silence_removal",
    label: "Silence removal",
    description: "Shorten long pauses",
    defaults: { threshold_db: -45, min_silence_seconds: 0.6, keep_seconds: 0.25 },
    fields: [
      num("threshold_db", "Threshold (dB)", -80, -20, 1),
      num("min_silence_seconds", "Min silence (s)", 0.1, 10),
      num("keep_seconds", "Keep (s)", 0, 2, 0.05),
    ],
  },
  {
    type: "normalize",
    label: "Loudness normalize",
    description: "Two-pass EBU R128 loudness",
    defaults: { target_lufs: -18, true_peak_db: -1.5 },
    fields: [
      num("target_lufs", "Target (LUFS)", -30, -9, 0.5),
      num("true_peak_db", "True peak (dBTP)", -6, -0.1, 0.1),
    ],
  },
  {
    type: "resample",
    label: "Sample rate",
    description: "Convert sample rate",
    defaults: { sample_rate: 48000 },
    fields: [
      {
        key: "sample_rate",
        label: "Rate",
        kind: "select",
        options: [16000, 22050, 24000, 32000, 44100, 48000],
      },
    ],
  },
  {
    type: "channels",
    label: "Channels",
    description: "Mono or stereo",
    defaults: { count: 1 },
    fields: [{ key: "count", label: "Channels", kind: "select", options: [1, 2] }],
  },
  {
    type: "background_music",
    label: "Background music",
    description: "Mix a music bed with optional ducking",
    defaults: { asset_id: "", volume_db: -18, ducking: true, duck_ratio: 6 },
    fields: [
      { key: "asset_id", label: "Music", kind: "asset" },
      num("volume_db", "Music level (dB)", -40, 0, 1),
      { key: "ducking", label: "Duck under voice", kind: "boolean" },
      num("duck_ratio", "Duck ratio", 1, 20, 0.5),
    ],
  },
  {
    type: "append",
    label: "Append clip",
    description: "Merge another clip at the end",
    defaults: { asset_id: "" },
    fields: [{ key: "asset_id", label: "Clip", kind: "asset" }],
  },
];

export const SPECS_BY_TYPE = Object.fromEntries(OPERATION_SPECS.map((spec) => [spec.type, spec]));

export function createOperation(type: string): AudioOperation {
  const spec = SPECS_BY_TYPE[type];
  return { type, ...structuredClone(spec?.defaults ?? {}) } as AudioOperation;
}
