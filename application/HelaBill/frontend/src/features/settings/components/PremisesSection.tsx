import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Home, Plus } from "lucide-react";
import type { Premises } from "@/api/types";
import { Button } from "@/design-system/Button";
import { Card, CardHeader } from "@/design-system/Card";
import { InputField, SelectField } from "@/design-system/Field";
import { ErrorState } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { useCreatePremises } from "../hooks";

export function PremisesSection({ premises }: { premises: Premises[] }) {
  const { t } = useTranslation();
  const create = useCreatePremises();
  const [adding, setAdding] = useState(false);
  const [nickname, setNickname] = useState("");
  const [utility, setUtility] = useState<"CEB" | "LECO">("CEB");
  const [accountRef, setAccountRef] = useState("");

  return (
    <Card aria-labelledby="premises-title">
      <CardHeader
        titleId="premises-title"
        title={t("settings.premises")}
        action={
          !adding ? (
            <Button
              variant="secondary"
              icon={<Plus size={16} aria-hidden />}
              onClick={() => setAdding(true)}
            >
              {t("settings.addPremises")}
            </Button>
          ) : undefined
        }
      />
      {premises.length === 0 ? (
        <p className="t-small text-text-2">{t("settings.premisesEmpty")}</p>
      ) : null}
      <ul>
        {premises.map((p) => (
          <li
            key={p.id}
            className="flex min-h-11 items-center gap-3 border-b border-border py-2 last:border-0"
          >
            <Home size={18} className="text-text-2" aria-hidden />
            <span className="flex-1 text-text-1">{p.nickname}</span>
            <span translate="no" className="t-small text-text-2">
              {p.utility}
              {p.account_ref_last4 ? ` · ••${p.account_ref_last4}` : ""}
            </span>
          </li>
        ))}
      </ul>
      {adding ? (
        <form
          className="mt-4 flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (!nickname.trim()) return;
            create.mutate(
              { nickname: nickname.trim(), utility, account_ref: accountRef.trim() || undefined },
              {
                onSuccess: () => {
                  setAdding(false);
                  setNickname("");
                  setAccountRef("");
                },
              },
            );
          }}
        >
          <InputField
            label={t("settings.nickname")}
            value={nickname}
            onChange={(e) => setNickname(e.target.value)}
            required
            maxLength={60}
          />
          <SelectField
            label={t("settings.utility")}
            value={utility}
            onChange={(e) => setUtility(e.target.value as "CEB" | "LECO")}
            options={[
              { value: "CEB", label: "CEB" },
              { value: "LECO", label: "LECO" },
            ]}
          />
          <InputField
            label={`${t("settings.accountRef")} (${t("common.optional")})`}
            hint={t("settings.accountRefHint")}
            inputMode="numeric"
            autoComplete="off"
            value={accountRef}
            onChange={(e) => setAccountRef(e.target.value)}
          />
          {create.isError ? <ErrorState title={errorMessage(t, create.error)} /> : null}
          <div className="flex gap-2">
            <Button type="submit" loading={create.isPending}>
              {t("common.add")}
            </Button>
            <Button variant="ghost" onClick={() => setAdding(false)}>
              {t("common.cancel")}
            </Button>
          </div>
        </form>
      ) : null}
    </Card>
  );
}
