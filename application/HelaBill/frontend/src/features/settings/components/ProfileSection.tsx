import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { Lang, Me } from "@/api/types";
import { Button } from "@/design-system/Button";
import { Card, CardHeader } from "@/design-system/Card";
import { InputField, SelectField } from "@/design-system/Field";
import { ErrorState, SuccessNotice } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { setLanguage as applyLanguage } from "@/i18n";
import { useUpdateMe } from "../hooks";

export function ProfileSection({ me }: { me: Me }) {
  const { t } = useTranslation();
  const update = useUpdateMe();
  const [name, setName] = useState(me.display_name ?? "");
  const [language, setLanguage] = useState<Lang>(me.preferred_language);
  const tooLong = name.length > 80;

  return (
    <Card aria-labelledby="profile-title">
      <CardHeader titleId="profile-title" title={t("settings.profile")} sublabel={me.email} />
      <form
        className="flex flex-col gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (tooLong) return;
          update.mutate(
            { display_name: name.trim(), preferred_language: language },
            { onSuccess: () => void applyLanguage(language) },
          );
        }}
      >
        <InputField
          label={t("settings.displayName")}
          value={name}
          onChange={(e) => setName(e.target.value)}
          autoComplete="name"
          error={tooLong ? t("auth.validation.nameMax") : undefined}
        />
        <SelectField
          label={t("settings.language")}
          value={language}
          onChange={(e) => setLanguage(e.target.value as Lang)}
          options={[
            { value: "en", label: t("lang.enFull") },
            { value: "si", label: t("lang.siFull") },
            { value: "ta", label: t("lang.taFull") },
          ]}
        />
        <Button type="submit" loading={update.isPending} className="self-start">
          {t("settings.saveProfile")}
        </Button>
        {update.isSuccess ? <SuccessNotice>{t("settings.saved")}</SuccessNotice> : null}
        {update.isError ? <ErrorState title={errorMessage(t, update.error)} /> : null}
      </form>
    </Card>
  );
}
