import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "./cn";

interface CardProps extends HTMLAttributes<HTMLElement> {
  as?: "section" | "div" | "article";
  glow?: boolean;
  padded?: boolean;
}

/** A top-level card. Cards group things the user acts on together; never nest cards. */
export function Card({
  as: Tag = "section",
  glow,
  padded = true,
  className,
  children,
  ...rest
}: CardProps) {
  return (
    <Tag className={cn("surface", padded && "p-4 lg:p-5", glow && "glow", className)} {...rest}>
      {children}
    </Tag>
  );
}

interface CardHeaderProps {
  title: ReactNode;
  /** Tiny muted sub-label stating period and provenance. */
  sublabel?: ReactNode;
  action?: ReactNode;
  titleId?: string;
}

export function CardHeader({ title, sublabel, action, titleId }: CardHeaderProps) {
  return (
    <div className="mb-3 flex items-start justify-between gap-3">
      <div className="min-w-0">
        <h2 id={titleId} className="t-h2 text-text-1">
          {title}
        </h2>
        {sublabel ? <p className="t-small mt-0.5 text-text-2">{sublabel}</p> : null}
      </div>
      {action}
    </div>
  );
}
