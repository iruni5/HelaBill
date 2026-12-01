import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { Lightbulb, Lock, WifiOff } from "lucide-react";
import { Card } from "@/design-system/Card";
import { SelectField } from "@/design-system/Field";
import { ErrorState, Notice } from "@/design-system/States";
import { errorMessage, isApiError } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { checkFile } from "@/lib/image";
import { useMe } from "@/features/settings/hooks";
import { DropZone } from "../components/DropZone";
import { useUpload } from "../hooks";

function useOnline(): boolean {
  const [online, setOnline] = useState(() =>
    typeof navigator === "undefined" ? true : navigator.onLine,
  );
  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);
  return online;
}

export default function UploadPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const online = useOnline();
  const me = useMe();
  const upload = useUpload();
  const [premisesId, setPremisesId] = useState<string>("");
  const [problem, setProblem] = useState<string | null>(null);
  const premises = me.data?.premises ?? [];

  function onFile(file: File) {
    setProblem(null);
    upload.reset();
    const issue = checkFile(file);
    if (issue) {
      setProblem(t(`errors.${issue}`));
      return;
    }
    upload.mutate(
      { file, premisesId: premisesId || premises[0]?.id },
      { onSuccess: (result) => navigate(`/documents/${result.document_id}`) },
    );
  }

  const duplicateId =
    isApiError(upload.error, "DUPLICATE_UPLOAD") &&
    typeof upload.error.details.existing_document_id === "string"
      ? upload.error.details.existing_document_id
      : null;

  return (
    <div className="mx-auto w-full max-w-3xl">
      <PageHeader
        light={t("upload.titleLight")}
        bold={t("upload.titleBold")}
        sub={t("upload.sub")}
      />
      <div className="flex flex-col gap-4">
        {!online ? (
          <Notice tone="warn" icon={<WifiOff size={18} aria-hidden />}>
            {t("upload.offline")}
          </Notice>
        ) : null}
        <Card>
          {premises.length > 1 ? (
            <SelectField
              className="mb-4"
              label={t("upload.premises")}
              value={premisesId || premises[0]?.id}
              onChange={(e) => setPremisesId(e.target.value)}
              options={premises.map((p) => ({ value: p.id, label: p.nickname }))}
            />
          ) : null}
          <DropZone onFile={onFile} disabled={!online || upload.isPending} />
          <div aria-live="polite" className="mt-4 empty:hidden">
            {upload.isPending ? <p className="text-text-2">{t("upload.uploading")}</p> : null}
            {problem ? <ErrorState title={problem} /> : null}
            {upload.isError ? (
              <ErrorState
                title={duplicateId ? t("upload.duplicate") : errorMessage(t, upload.error)}
                message={
                  duplicateId ? (
                    <Link to={`/documents/${duplicateId}`} className="text-accent-text underline">
                      {t("upload.viewExisting")}
                    </Link>
                  ) : undefined
                }
              />
            ) : null}
          </div>
        </Card>
        <Notice title={t("upload.tipsTitle")} icon={<Lightbulb size={18} aria-hidden />}>
          <ul className="list-disc pl-4">
            <li>{t("upload.tipFlat")}</li>
            <li>{t("upload.tipLight")}</li>
            <li>{t("upload.tipWhole")}</li>
          </ul>
        </Notice>
        <p className="t-small flex items-center gap-2 text-text-3">
          <Lock size={14} aria-hidden /> {t("upload.privacy")}
        </p>
        <Link to="/bills/new" className="t-small min-h-11 text-text-2 underline">
          {t("upload.manualInstead")}
        </Link>
      </div>
    </div>
  );
}
