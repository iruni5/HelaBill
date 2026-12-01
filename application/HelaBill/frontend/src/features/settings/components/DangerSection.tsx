import { useState } from "react";
import { useTranslation } from "react-i18next";
import { LogOut, Trash2 } from "lucide-react";
import { Button } from "@/design-system/Button";
import { Card, CardHeader } from "@/design-system/Card";
import { Dialog } from "@/design-system/Dialog";
import { InputField } from "@/design-system/Field";
import { ErrorState } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { useAuth } from "@/features/auth/context";
import { useDeleteAccount } from "../hooks";

/** Sign out and delete-account (type DELETE to confirm, §8 settings screen). */
export function DangerSection() {
  const { t } = useTranslation();
  const { signOut } = useAuth();
  const remove = useDeleteAccount();
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState("");

  return (
    <Card aria-labelledby="privacy-title">
      <CardHeader titleId="privacy-title" title={t("settings.privacy")} />
      <div className="flex flex-wrap gap-3">
        <Button
          variant="secondary"
          icon={<LogOut size={16} aria-hidden />}
          onClick={() => void signOut()}
        >
          {t("settings.signOut")}
        </Button>
        <Button
          variant="danger"
          icon={<Trash2 size={16} aria-hidden />}
          onClick={() => setOpen(true)}
        >
          {t("settings.deleteAccount")}
        </Button>
      </div>
      <Dialog
        open={open}
        onOpenChange={(next) => {
          setOpen(next);
          setTyped("");
        }}
        title={t("settings.deleteTitle")}
        description={t("settings.deleteBody")}
        closeLabel={t("common.close")}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button
              variant="danger"
              disabled={typed !== "DELETE"}
              loading={remove.isPending}
              onClick={() => remove.mutate()}
            >
              {t("settings.deleteConfirm")}
            </Button>
          </>
        }
      >
        <InputField
          label={t("settings.typeDelete")}
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
          autoComplete="off"
        />
        {remove.isError ? (
          <div className="mt-3">
            <ErrorState title={errorMessage(t, remove.error)} />
          </div>
        ) : null}
      </Dialog>
    </Card>
  );
}
