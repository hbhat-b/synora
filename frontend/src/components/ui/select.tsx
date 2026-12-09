import { ChevronDown } from "lucide-react";
import { forwardRef, type InputHTMLAttributes, type SelectHTMLAttributes } from "react";

import { cn } from "@/lib/utils";

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, children, ...props }, ref) => (
    <div className="relative">
      <select
        ref={ref}
        className={cn(
          "border-line bg-surface-sunken text-ink focus-visible:border-primary h-9 w-full appearance-none rounded-md border pr-8 pl-3 text-sm focus-visible:outline-none disabled:opacity-60",
          className,
        )}
        {...props}
      >
        {children}
      </select>
      <ChevronDown
        className="text-ink-subtle pointer-events-none absolute top-2.5 right-2.5 size-4"
        aria-hidden
      />
    </div>
  ),
);
Select.displayName = "Select";

export function Slider({
  value,
  onValueChange,
  min,
  max,
  step,
  formatValue = (current) => String(current),
  className,
  ...props
}: Omit<InputHTMLAttributes<HTMLInputElement>, "value" | "onChange" | "type"> & {
  value: number;
  onValueChange: (value: number) => void;
  min: number;
  max: number;
  step: number;
  formatValue?: (value: number) => string;
}) {
  return (
    <div className={cn("flex items-center gap-3", className)}>
      <input
        type="range"
        value={value}
        min={min}
        max={max}
        step={step}
        onChange={(event) => onValueChange(Number(event.target.value))}
        className="accent-primary h-1 flex-1 cursor-pointer"
        {...props}
      />
      <span className="text-ink-muted w-14 text-right font-mono text-xs tabular-nums">
        {formatValue(value)}
      </span>
    </div>
  );
}
