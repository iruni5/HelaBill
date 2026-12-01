import { cn } from "./cn";

interface KpiValueProps {
  value: string;
  unit?: string;
  /** Unit placed before the value (currency), set smaller and muted. */
  prefix?: string;
  accent?: boolean;
  size?: "kpi" | "h1" | "h2";
  label?: string;
  className?: string;
}

const SIZE_CLASS = { kpi: "t-kpi", h1: "t-h1 font-medium", h2: "t-h2" } as const;

/** Huge KPI number with a small muted unit ("145 kWh", "Rs 4,512.37"). */
export function KpiValue({
  value,
  unit,
  prefix,
  accent,
  size = "kpi",
  label,
  className,
}: KpiValueProps) {
  return (
    <p className={cn("flex flex-wrap items-baseline gap-1.5", className)} aria-label={label}>
      {prefix ? (
        <span className="t-small font-medium text-text-2" translate="no">
          {prefix}
        </span>
      ) : null}
      <span
        translate="no"
        className={cn(SIZE_CLASS[size], "tabular", accent ? "text-accent-text" : "text-text-1")}
      >
        {value}
      </span>
      {unit ? (
        <span className="t-small font-medium text-text-2" translate="no">
          {unit}
        </span>
      ) : null}
    </p>
  );
}
