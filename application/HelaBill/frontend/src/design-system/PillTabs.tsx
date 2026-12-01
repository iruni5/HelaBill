import type { KeyboardEvent } from "react";
import { cn } from "./cn";

export interface PillTab<T extends string> {
  value: T;
  label: string;
  count?: number;
}

interface PillTabsProps<T extends string> {
  tabs: PillTab<T>[];
  value: T;
  onChange: (value: T) => void;
  label: string;
}

/** Pill tabs with counts ("Bills 12"), keyboard navigable with arrow keys. */
export function PillTabs<T extends string>({ tabs, value, onChange, label }: PillTabsProps<T>) {
  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    const index = tabs.findIndex((t) => t.value === value);
    const next = event.key === "ArrowRight" ? index + 1 : index - 1;
    const tab = tabs[(next + tabs.length) % tabs.length];
    if (tab) onChange(tab.value);
  }
  return (
    <div role="tablist" aria-label={label} className="flex flex-wrap gap-2" onKeyDown={onKeyDown}>
      {tabs.map((tab) => {
        const selected = tab.value === value;
        return (
          <button
            key={tab.value}
            type="button"
            role="tab"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(tab.value)}
            className={cn(
              "transition-std inline-flex min-h-11 items-center gap-2 rounded-pill border px-4 text-sm font-medium transition-colors",
              selected
                ? "border-accent/40 bg-accent-soft text-text-1"
                : "border-border bg-panel-strong text-text-2 hover:text-text-1",
            )}
          >
            {tab.label}
            {tab.count !== undefined ? (
              <span translate="no" className="tabular text-xs text-text-2">
                {tab.count}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
