import type { ReactNode } from "react";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { ChevronLeft } from "lucide-react";
import { TwoWeightHeading } from "@/design-system/Heading";

interface PageHeaderProps {
  light: string;
  bold: string;
  sub?: ReactNode;
  backTo?: string;
  actions?: ReactNode;
}

/** Screen heading: two-weight title, muted sub-line, optional back link and actions. */
export function PageHeader({ light, bold, sub, backTo, actions }: PageHeaderProps) {
  const { t } = useTranslation();
  return (
    <div className="mb-5 flex flex-col gap-3 md:mb-6">
      {backTo ? (
        <Link
          to={backTo}
          className="t-small inline-flex min-h-11 w-fit items-center gap-1 text-text-2 hover:text-text-1"
        >
          <ChevronLeft size={16} aria-hidden />
          {t("nav.back")}
        </Link>
      ) : null}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0">
          <TwoWeightHeading light={light} bold={bold} />
          {sub ? <p className="t-small mt-1 text-text-2">{sub}</p> : null}
        </div>
        {actions ? <div className="flex flex-wrap gap-2">{actions}</div> : null}
      </div>
    </div>
  );
}
