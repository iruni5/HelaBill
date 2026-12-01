import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Card } from "@/design-system/Card";
import { TwoWeightHeading } from "@/design-system/Heading";
import { Notice } from "@/design-system/States";
import { useAuth } from "../context";

interface AuthLayoutProps {
  light: string;
  bold: string;
  children: ReactNode;
  footer?: ReactNode;
}

/** Full-height form layout for register/login/reset, with keyboard-safe padding. */
export function AuthLayout({ light, bold, children, footer }: AuthLayoutProps) {
  const { t } = useTranslation();
  const { mode } = useAuth();
  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-4 pt-4 pb-16 md:pt-10">
      <TwoWeightHeading light={light} bold={bold} />
      {mode === "local" ? <Notice>{t("auth.localModeNote")}</Notice> : null}
      <Card>{children}</Card>
      {footer ? <div className="t-small text-center text-text-2">{footer}</div> : null}
    </div>
  );
}
