import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "react-router";
import { ArrowUpRight } from "lucide-react";
import { cn } from "./cn";

interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  label: string;
  children: ReactNode;
  tone?: "default" | "accent";
}

/** Square icon button (at least 44px touch target). `label` is required for screen readers. */
export function IconButton({
  label,
  children,
  tone = "default",
  className,
  type = "button",
  ...rest
}: IconButtonProps) {
  return (
    <button
      type={type}
      aria-label={label}
      title={label}
      className={cn(
        "transition-std inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-icon border border-border transition-colors",
        tone === "accent"
          ? "bg-accent text-white hover:brightness-110"
          : "bg-panel-strong text-text-1 hover:bg-white/15",
        className,
      )}
      {...rest}
    >
      {children}
    </button>
  );
}

/** The reference's square arrow in a card's top-right: the only drill-down affordance. */
export function ArrowLink({ to, label }: { to: string; label: string }) {
  return (
    <Link
      to={to}
      aria-label={label}
      title={label}
      className="transition-std inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-icon border border-border bg-panel-strong text-text-1 transition-colors hover:bg-white/15"
    >
      <ArrowUpRight size={18} aria-hidden />
    </Link>
  );
}
