import { useTranslation } from "react-i18next";
import { Card } from "@/design-system/Card";
import { PageHeader } from "@/components/PageHeader";
import { CalculatorForm } from "../components/CalculatorForm";

export default function CalculatorPage() {
  const { t } = useTranslation();
  return (
    <div className="mx-auto w-full max-w-3xl">
      <PageHeader
        light={t("calculator.titleLight")}
        bold={t("calculator.titleBold")}
        sub={t("calculator.sub")}
      />
      <Card>
        <p className="t-small mb-4 text-text-2">{t("calculator.category")}</p>
        <CalculatorForm />
      </Card>
    </div>
  );
}
