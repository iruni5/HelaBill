import { useTranslation } from "react-i18next";
import { ExternalLink } from "lucide-react";
import { Card } from "@/design-system/Card";
import { PageHeader } from "@/components/PageHeader";
import { useHealth } from "@/app/health";

const SOURCES = [
  {
    title: "PUCSL — End User Tariff Decisions",
    url: "https://www.pucsl.gov.lk/end-user-tariff-decisions/",
  },
  {
    title:
      "RECON-SL: Residential Electricity Consumption Dataset for Sri Lanka (LIRNEasia, CC BY 4.0)",
    url: "https://ieee-dataport.org/open-access/residential-electricity-consumption-dataset-sri-lanka-recon-sl",
  },
  {
    title: "Google Gemini API — additional terms (free-tier data use)",
    url: "https://ai.google.dev/gemini-api/terms",
  },
];

function Section({ title, children }: { title: string; children: string }) {
  return (
    <section className="flex flex-col gap-1">
      <h2 className="t-h2">{title}</h2>
      <p className="text-text-2">{children}</p>
    </section>
  );
}

/** Sources, disclaimer, privacy note and data credits (§11 M11). */
export default function AboutPage() {
  const { t } = useTranslation();
  const health = useHealth();
  return (
    <div className="mx-auto w-full max-w-3xl">
      <PageHeader light={t("about.titleLight")} bold={t("about.titleBold")} sub={t("about.what")} />
      <Card className="flex flex-col gap-6">
        <Section title={t("about.independentTitle")}>{t("about.independent")}</Section>
        <Section title={t("about.tariffsTitle")}>{t("about.tariffs")}</Section>
        <Section title={t("about.aiTitle")}>{t("about.ai")}</Section>
        <section className="flex flex-col gap-1">
          <h2 className="t-h2">{t("about.privacyTitle")}</h2>
          <p className="text-text-2">{t("about.privacy")}</p>
          <p className="text-text-2">{t("about.gemini")}</p>
        </section>
        <Section title={t("about.datasetTitle")}>{t("about.dataset")}</Section>
        <section>
          <h2 className="t-h2 mb-2">{t("about.sourcesTitle")}</h2>
          <ul className="flex flex-col gap-1">
            {SOURCES.map((s) => (
              <li key={s.url}>
                <a
                  href={s.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex min-h-11 items-center gap-1 text-accent-text underline"
                >
                  {s.title} <ExternalLink size={14} aria-hidden />
                </a>
              </li>
            ))}
          </ul>
        </section>
        {health.data ? (
          <p translate="no" className="t-caption text-text-3">
            {t("about.version", { version: health.data.version })} · {health.data.environment}
          </p>
        ) : null}
      </Card>
    </div>
  );
}
