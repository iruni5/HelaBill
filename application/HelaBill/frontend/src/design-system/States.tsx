import type { ReactNode } from "react";
import { AlertOctagon, CheckCircle2, Inbox } from "lucide-react";
import { Button } from "./Button";
import { cn } from "./cn";

interface EmptyStateProps {
  /** One sentence. */
  message: ReactNode;
  /** One action. */
  action?: ReactNode;
  icon?: ReactNode;
  className?: string;
}

export function EmptyState({ message, action, icon, className }: EmptyStateProps) {
  return (
    <div className={cn("flex flex-col items-center gap-4 px-4 py-10 text-center", className)}>
      <span className="flex h-12 w-12 items-center justify-center rounded-icon bg-panel-strong text-text-2">
        {icon ?? <Inbox size={22} aria-hidden />}
      </span>
      <p className="max-w-sm text-text-2">{message}</p>
      {action}
    </div>
  );
}

interface ErrorStateProps {
  title: ReactNode;
  message?: ReactNode;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
}

/** What happened, what to do, and a retry button (§8 error pattern). */
export function ErrorState({ title, message, onRetry, retryLabel, className }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-start gap-3 rounded-control border border-danger/40 bg-danger/5 p-4",
        className,
      )}
    >
      <p className="flex items-center gap-2 font-medium text-text-1">
        <AlertOctagon size={18} className="text-danger" aria-hidden />
        {title}
      </p>
      {message ? <p className="t-small text-text-2">{message}</p> : null}
      {onRetry ? (
        <Button variant="secondary" onClick={onRetry}>
          {retryLabel ?? "Retry"}
        </Button>
      ) : null}
    </div>
  );
}

/** Inline confirmation plus the next step ("Bill saved. See breakdown →"). */
export function SuccessNotice({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div
      role="status"
      className="flex flex-wrap items-center gap-3 rounded-control border border-ok/40 bg-ok/5 p-3"
    >
      <CheckCircle2 size={18} className="text-ok" aria-hidden />
      <span className="text-text-1">{children}</span>
      {action}
    </div>
  );
}

interface NoticeProps {
  tone?: "warn" | "info";
  title?: ReactNode;
  children: ReactNode;
  icon?: ReactNode;
}

export function Notice({ tone = "info", title, children, icon }: NoticeProps) {
  return (
    <div
      className={cn(
        "rounded-control border p-3",
        tone === "warn" ? "border-warn/40 bg-warn/5" : "border-border bg-panel-strong",
      )}
    >
      <div className="flex gap-2">
        {icon ? (
          <span className={tone === "warn" ? "text-warn" : "text-text-2"}>{icon}</span>
        ) : null}
        <div className="min-w-0">
          {title ? <p className="font-medium text-text-1">{title}</p> : null}
          <div className="t-small text-text-2">{children}</div>
        </div>
      </div>
    </div>
  );
}
