import { useTranslation } from "react-i18next";
import { Calculator, FileSearch, TrendingUp } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { ButtonLink } from "@/design-system/Button";
import { Card } from "@/design-system/Card";
import { TwoWeightHeading } from "@/design-system/Heading";
import { Notice } from "@/design-system/States";
import { CalculatorForm } from "@/features/calculator/components/CalculatorForm";

function ValuePoint({
  icon: Icon,
  title,
  body,
}: {
  icon: LucideIcon;
  title: string;
  body: string;
}) {
  return (
    <li className="flex gap-3">
      <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-icon bg-panel-strong text-text-1">
        <Icon size={20} aria-hidden />
      </span>
      <div>
        <h2 className="font-medium text-text-1">{title}</h2>
        <p className="t-small text-text-2">{body}</p>
      </div>
    </li>
  );
}

/** Explain the value, start sign-up, try the calculator (§8 landing screen). */
export default function LandingPage() {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-10 pt-6 md:pt-14">
      <section className="grid items-start gap-8 lg:grid-cols-[1.1fr_1fr] lg:gap-14">
        <div className="flex flex-col gap-5">
          <TwoWeightHeading
            light={t("landing.heroLight")}
            bold={t("landing.heroBold")}
            size="display"
          />
          <p className="max-w-xl text-[17px] leading-7 text-text-2">{t("landing.heroBody")}</p>
          <div className="flex flex-wrap gap-3">
            <ButtonLink to="/register">{t("landing.ctaStart")}</ButtonLink>
            <ButtonLink to="/calculator" variant="secondary">
              {t("landing.ctaCalculator")}
            </ButtonLink>
          </div>
          <ul className="mt-2 flex flex-col gap-4">
            <ValuePoint
              icon={FileSearch}
              title={t("landing.valueReadTitle")}
              body={t("landing.valueReadBody")}
            />
            <ValuePoint
              icon={Calculator}
              title={t("landing.valueCheckTitle")}
              body={t("landing.valueCheckBody")}
            />
            <ValuePoint
              icon={TrendingUp}
              title={t("landing.valueExplainTitle")}
              body={t("landing.valueExplainBody")}
            />
          </ul>
          <Notice>{t("landing.trust")}</Notice>
        </div>
        <Card glow aria-labelledby="landing-calc">
          <TwoWeightHeading
            as="h2"
            size="h2"
            id="landing-calc"
            light={t("landing.previewLight")}
            bold={t("landing.previewBold")}
            className="mb-1"
          />
          <p className="t-small mb-4 text-text-2">{t("calculator.notStored")}</p>
          <CalculatorForm compact />
        </Card>
      </section>
    </div>
  );
}
