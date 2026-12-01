import type { ReactNode } from "react";
import { cn } from "./cn";

/** Content-shaped placeholder; never a spinner alone (§8 loading pattern). */
export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn("animate-pulse rounded-control bg-white/8", className)} />;
}

/** Card-shaped skeleton with a heading, a KPI line and N text lines. */
export function SkeletonCard({ lines = 2, kpi = true }: { lines?: number; kpi?: boolean }) {
  return (
    <div className="surface p-4 lg:p-5" aria-hidden>
      <Skeleton className="h-5 w-1/3" />
      <Skeleton className="mt-2 h-3 w-1/2" />
      {kpi ? <Skeleton className="mt-5 h-11 w-2/3" /> : null}
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} className="mt-3 h-3 w-full" />
      ))}
    </div>
  );
}

export function LoadingRegion({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="status" aria-live="polite" aria-busy="true">
      <span className="sr-only">{label}</span>
      {children}
    </div>
  );
}
