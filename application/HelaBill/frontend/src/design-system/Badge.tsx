import type { ReactNode } from "react";
import {
  AlertTriangle,
  Calculator,
  CheckCircle2,
  CircleHelp,
  FileText,
  Pencil,
  Sparkles,
} from "lucide-react";
import { cn } from "./cn";

export type Tone = "neutral" | "ok" | "warn" | "danger" | "accent";

const TONES: Record<Tone, string> = {
  neutral: "border-border bg-panel-strong text-text-2",
  ok: "border-ok/40 bg-ok/10 text-ok",
  warn: "border-warn/40 bg-warn/10 text-warn",
  danger: "border-danger/40 bg-danger/10 text-danger",
  accent: "border-accent/50 bg-transparent text-accent-text",
};

interface BadgeProps {
  tone?: Tone;
  icon?: ReactNode;
  children: ReactNode;
  className?: string;
}

/** Status chip. Status colour is always paired with an icon and words (§8). */
export function Badge({ tone = "neutral", icon, children, className }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-pill border px-2.5 py-0.5 text-xs font-medium",
        TONES[tone],
        className,
      )}
    >
      {icon}
      {children}
    </span>
  );
}

export type Provenance = "bill" | "calculated" | "ai" | "estimate" | "demo";

const PROVENANCE: Record<Provenance, { tone: Tone; icon: ReactNode; className?: string }> = {
  bill: { tone: "neutral", icon: <FileText size={12} aria-hidden /> },
  calculated: { tone: "accent", icon: <Calculator size={12} aria-hidden /> },
  ai: { tone: "neutral", icon: <Sparkles size={12} aria-hidden />, className: "italic" },
  estimate: { tone: "warn", icon: <AlertTriangle size={12} aria-hidden /> },
  demo: { tone: "neutral", icon: <CircleHelp size={12} aria-hidden /> },
};

/**
 * Provenance labels keep the three kinds of information visibly separate (§1, §8):
 * "From your bill" (grey), "Calculated by HelaBill" (accent outline), "AI explanation"
 * (italic), "Estimate" (warn).
 */
export function ProvenanceLabel({ kind, children }: { kind: Provenance; children: ReactNode }) {
  const p = PROVENANCE[kind];
  return (
    <Badge tone={p.tone} icon={p.icon} className={p.className}>
      {children}
    </Badge>
  );
}

export type FieldStatus = "ok" | "needs_review" | "missing" | "corrected";

const STATUS_STYLE: Record<FieldStatus, { tone: Tone; icon: ReactNode }> = {
  ok: { tone: "ok", icon: <CheckCircle2 size={12} aria-hidden /> },
  needs_review: { tone: "warn", icon: <AlertTriangle size={12} aria-hidden /> },
  missing: { tone: "danger", icon: <CircleHelp size={12} aria-hidden /> },
  corrected: { tone: "neutral", icon: <Pencil size={12} aria-hidden /> },
};

export function FieldStatusChip({
  status,
  children,
}: {
  status: FieldStatus;
  children: ReactNode;
}) {
  const s = STATUS_STYLE[status];
  return (
    <Badge tone={s.tone} icon={s.icon}>
      {children}
    </Badge>
  );
}
