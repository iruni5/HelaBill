import { cn } from "./cn";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";

const VARIANTS: Record<ButtonVariant, string> = {
  primary: "bg-accent text-white border-transparent hover:brightness-110",
  secondary: "bg-panel-strong text-text-1 border-border hover:bg-white/15",
  ghost: "bg-transparent text-text-2 border-transparent hover:text-text-1 hover:bg-white/5",
  danger: "bg-transparent text-danger border-danger/60 hover:bg-danger/10",
};

export function buttonClass(variant: ButtonVariant = "primary", block = false): string {
  return cn(
    "transition-std inline-flex min-h-11 items-center justify-center gap-2 rounded-control border px-4 py-2.5 font-medium transition-colors disabled:opacity-50",
    VARIANTS[variant],
    block && "w-full",
  );
}
