import { useTranslation } from "react-i18next";
import { ButtonLink } from "@/design-system/Button";

export default function NotFoundPage() {
  const { t } = useTranslation();
  return (
    <div className="mx-auto flex max-w-md flex-col items-start gap-4 px-4 py-16">
      <h1 className="t-h1">{t("notFound.title")}</h1>
      <p className="text-text-2">{t("notFound.body")}</p>
      <ButtonLink to="/">{t("notFound.home")}</ButtonLink>
    </div>
  );
}
