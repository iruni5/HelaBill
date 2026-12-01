import { useTranslation } from "react-i18next";
import { Button } from "@/design-system/Button";
import { Dialog } from "@/design-system/Dialog";
import { ErrorState } from "@/design-system/States";

interface ConfirmDeleteDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: () => void;
  pending: boolean;
  error?: string | null;
  title: string;
  body: string;
}

export function ConfirmDeleteDialog({
  open,
  onOpenChange,
  onConfirm,
  pending,
  error,
  title,
  body,
}: ConfirmDeleteDialogProps) {
  const { t } = useTranslation();
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={title}
      description={body}
      closeLabel={t("common.close")}
      footer={
        <>
          <Button variant="secondary" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button variant="danger" onClick={onConfirm} loading={pending}>
            {t("common.delete")}
          </Button>
        </>
      }
    >
      {error ? <ErrorState title={error} /> : null}
    </Dialog>
  );
}
