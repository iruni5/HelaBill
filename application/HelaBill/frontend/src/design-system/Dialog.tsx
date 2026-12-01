import type { ReactNode } from "react";
import * as RadixDialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { cn } from "./cn";

interface DialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: ReactNode;
  description?: ReactNode;
  children?: ReactNode;
  footer?: ReactNode;
  closeLabel: string;
  /** "sheet" slides from the bottom on phones; "dialog" is centred. */
  variant?: "dialog" | "sheet";
}

/** Accessible dialog / bottom sheet built on Radix (focus trap, Escape, aria). */
export function Dialog({
  open,
  onOpenChange,
  title,
  description,
  children,
  footer,
  closeLabel,
  variant = "dialog",
}: DialogProps) {
  return (
    <RadixDialog.Root open={open} onOpenChange={onOpenChange}>
      <RadixDialog.Portal>
        <RadixDialog.Overlay className="fixed inset-0 z-40 bg-black/60" />
        <RadixDialog.Content
          className={cn(
            "fixed z-50 max-h-[85dvh] overflow-y-auto border border-border bg-panel-solid p-5 text-text-1 focus:outline-none",
            variant === "sheet"
              ? "inset-x-0 bottom-0 rounded-t-[22px] md:inset-x-auto md:top-1/2 md:left-1/2 md:bottom-auto md:w-[min(560px,92vw)] md:-translate-x-1/2 md:-translate-y-1/2 md:rounded-card"
              : "top-1/2 left-1/2 w-[min(480px,92vw)] -translate-x-1/2 -translate-y-1/2 rounded-card",
          )}
        >
          <div className="mb-3 flex items-start justify-between gap-3">
            <RadixDialog.Title className="t-h2">{title}</RadixDialog.Title>
            <RadixDialog.Close
              aria-label={closeLabel}
              className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-icon bg-panel-strong text-text-1"
            >
              <X size={18} aria-hidden />
            </RadixDialog.Close>
          </div>
          {description ? (
            <RadixDialog.Description className="t-small mb-3 text-text-2">
              {description}
            </RadixDialog.Description>
          ) : (
            <RadixDialog.Description className="sr-only">{title}</RadixDialog.Description>
          )}
          {children}
          {footer ? <div className="mt-5 flex flex-wrap justify-end gap-2">{footer}</div> : null}
        </RadixDialog.Content>
      </RadixDialog.Portal>
    </RadixDialog.Root>
  );
}
