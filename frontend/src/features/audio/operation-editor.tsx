"use client";

import { ArrowDown, ArrowUp, Plus, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import {
  createOperation,
  OPERATION_SPECS,
  SPECS_BY_TYPE,
  type FieldSpec,
} from "@/features/audio/operations";
import type { Asset, AudioOperation } from "@/lib/api/types";

type Values = Record<string, unknown>;

function FieldInput({
  field,
  value,
  onChange,
  assets,
  id,
}: {
  field: FieldSpec;
  value: unknown;
  onChange: (value: unknown) => void;
  assets: Asset[];
  id: string;
}) {
  if (field.kind === "boolean") {
    return (
      <input
        id={id}
        type="checkbox"
        className="accent-primary"
        checked={Boolean(value)}
        onChange={(e) => onChange(e.target.checked)}
      />
    );
  }
  if (field.kind === "select") {
    return (
      <Select
        id={id}
        className="h-8 text-xs"
        value={String(value)}
        onChange={(e) =>
          onChange(typeof field.options?.[0] === "number" ? Number(e.target.value) : e.target.value)
        }
      >
        {field.options?.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </Select>
    );
  }
  if (field.kind === "asset") {
    return (
      <Select
        id={id}
        className="h-8 text-xs"
        value={String(value ?? "")}
        onChange={(e) => onChange(e.target.value)}
      >
        <option value="">Choose audio…</option>
        {assets.map((asset) => (
          <option key={asset.id} value={asset.id}>
            {asset.original_filename}
          </option>
        ))}
      </Select>
    );
  }
  return (
    <Input
      id={id}
      type="number"
      className="h-8 text-xs"
      min={field.min}
      max={field.max}
      step={field.step}
      value={value === null || value === undefined ? "" : String(value)}
      onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))}
    />
  );
}

export function OperationEditor({
  operations,
  onChange,
  assets,
}: {
  operations: AudioOperation[];
  onChange: (operations: AudioOperation[]) => void;
  assets: Asset[];
}) {
  const update = (index: number, patch: Values) =>
    onChange(
      operations.map((op, i) => (i === index ? ({ ...op, ...patch } as AudioOperation) : op)),
    );
  const move = (index: number, delta: number) => {
    const next = [...operations];
    const [item] = next.splice(index, 1);
    if (item) next.splice(index + delta, 0, item);
    onChange(next);
  };

  return (
    <div className="flex flex-col gap-3">
      <ol className="flex flex-col gap-2">
        {operations.map((op, index) => {
          const spec = SPECS_BY_TYPE[op.type];
          const values = op as unknown as Values;
          return (
            <li key={index} className="border-line rounded-md border px-3 py-2.5">
              <div className="flex items-center gap-1">
                <span className="text-ink flex-1 text-sm font-medium">
                  {spec?.label ?? op.type}
                </span>
                <Button
                  size="icon"
                  variant="ghost"
                  aria-label="Move up"
                  disabled={index === 0}
                  onClick={() => move(index, -1)}
                >
                  <ArrowUp />
                </Button>
                <Button
                  size="icon"
                  variant="ghost"
                  aria-label="Move down"
                  disabled={index === operations.length - 1}
                  onClick={() => move(index, 1)}
                >
                  <ArrowDown />
                </Button>
                <Button
                  size="icon"
                  variant="ghost"
                  aria-label={`Remove ${spec?.label}`}
                  onClick={() => onChange(operations.filter((_, i) => i !== index))}
                >
                  <X />
                </Button>
              </div>
              <p className="text-ink-subtle text-xs">{spec?.description}</p>
              {op.type === "equalizer" ? (
                <div className="mt-2 grid grid-cols-3 gap-2">
                  {(["frequency", "gain_db", "q"] as const).map((key) => (
                    <div key={key} className="flex flex-col gap-1">
                      <Label htmlFor={`op-${index}-${key}`}>
                        {key === "gain_db" ? "Gain (dB)" : key === "q" ? "Q" : "Freq (Hz)"}
                      </Label>
                      <Input
                        id={`op-${index}-${key}`}
                        type="number"
                        className="h-8 text-xs"
                        value={String(op.bands[0]?.[key] ?? "")}
                        onChange={(e) =>
                          update(index, {
                            bands: [{ ...op.bands[0], [key]: Number(e.target.value) }],
                          })
                        }
                      />
                    </div>
                  ))}
                </div>
              ) : spec?.fields.length ? (
                <div className="mt-2 grid grid-cols-2 gap-2">
                  {spec.fields.map((field) => (
                    <div key={field.key} className="flex flex-col gap-1">
                      <Label htmlFor={`op-${index}-${field.key}`}>{field.label}</Label>
                      <FieldInput
                        id={`op-${index}-${field.key}`}
                        field={field}
                        value={values[field.key]}
                        assets={assets}
                        onChange={(value) => update(index, { [field.key]: value })}
                      />
                    </div>
                  ))}
                </div>
              ) : null}
            </li>
          );
        })}
      </ol>
      <div className="flex items-center gap-2">
        <Select
          aria-label="Add operation"
          className="h-8 text-xs"
          value=""
          onChange={(e) => {
            if (e.target.value) onChange([...operations, createOperation(e.target.value)]);
          }}
        >
          <option value="">Add operation…</option>
          {OPERATION_SPECS.map((spec) => (
            <option key={spec.type} value={spec.type}>
              {spec.label}
            </option>
          ))}
        </Select>
        <Plus className="text-ink-subtle size-4" aria-hidden />
      </div>
    </div>
  );
}
