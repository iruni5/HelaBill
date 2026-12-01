import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Badge } from "@/design-system/Badge";
import { Card, CardHeader } from "@/design-system/Card";
import { LoadingRegion, SkeletonCard } from "@/design-system/Skeleton";
import { ErrorState } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { LanguageSwitcher } from "@/app/shell/LanguageSwitcher";
import { getReducedEffects, setReducedEffects } from "@/lib/preferences";
import { DangerSection } from "../components/DangerSection";
import { PremisesSection } from "../components/PremisesSection";
import { ProfileSection } from "../components/ProfileSection";
import { useMe } from "../hooks";

function DisplaySection() {
  const { t } = useTranslation();
  const [reduced, setReduced] = useState(getReducedEffects);
  return (
    <Card aria-labelledby="display-title">
      <CardHeader titleId="display-title" title={t("settings.effects")} />
      <div className="flex flex-col gap-4">
        <LanguageSwitcher className="self-start" />
        <label className="flex min-h-11 items-start gap-3">
          <input
            type="checkbox"
            checked={reduced}
            onChange={(e) => {
              setReduced(e.target.checked);
              setReducedEffects(e.target.checked);
            }}
            className="mt-1 h-5 w-5 accent-[var(--accent)]"
          />
          <span>
            <span className="block text-text-1">{t("settings.reduceEffects")}</span>
            <span className="t-small text-text-2">{t("settings.reduceEffectsHint")}</span>
          </span>
        </label>
      </div>
    </Card>
  );
}

export default function SettingsPage() {
  const { t } = useTranslation();
  const me = useMe();
  return (
    <div className="mx-auto w-full max-w-3xl">
      <PageHeader
        light={t("settings.titleLight")}
        bold={t("settings.titleBold")}
        actions={me.data?.is_admin ? <Badge tone="accent">{t("settings.admin")}</Badge> : undefined}
      />
      {me.isPending ? (
        <LoadingRegion label={t("app.loading")}>
          <SkeletonCard kpi={false} lines={3} />
        </LoadingRegion>
      ) : me.isError ? (
        <ErrorState
          title={t("errors.loadFailed")}
          message={errorMessage(t, me.error)}
          onRetry={() => void me.refetch()}
          retryLabel={t("common.retry")}
        />
      ) : (
        <div className="flex flex-col gap-4">
          <ProfileSection me={me.data} />
          <PremisesSection premises={me.data.premises} />
          <DisplaySection />
          <DangerSection />
        </div>
      )}
    </div>
  );
}
