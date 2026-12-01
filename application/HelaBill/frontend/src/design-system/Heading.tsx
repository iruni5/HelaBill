import type { ReactNode } from "react";
import { cn } from "./cn";

interface TwoWeightHeadingProps {
  light: ReactNode;
  bold: ReactNode;
  as?: "h1" | "h2" | "h3";
  size?: "h1" | "h2" | "display";
  className?: string;
  id?: string;
}

const SIZE_CLASS = { display: "t-display", h1: "t-h1", h2: "t-h2" } as const;

/** The reference's two-weight heading: a light word plus a bold word ("Bill **Overview**"). */
export function TwoWeightHeading({
  light,
  bold,
  as: Tag = "h1",
  size = "h1",
  className,
  id,
}: TwoWeightHeadingProps) {
  return (
    <Tag id={id} className={cn(SIZE_CLASS[size], className)}>
      <span className="font-light text-text-1">{light}</span>{" "}
      <span className="font-semibold text-text-1">{bold}</span>
    </Tag>
  );
}
