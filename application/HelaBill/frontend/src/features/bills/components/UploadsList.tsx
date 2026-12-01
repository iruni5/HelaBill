import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { ChevronRight, FileText } from "lucide-react";
import type { DocumentListItem, DocStatus } from "@/api/types";
import { Badge } from "@/design-system/Badge";
import type { Tone } from "@/design-system/Badge";
import { EmptyState } from "@/design-system/States";
import { currentLang } from "@/i18n";
import { formatDateTime } from "@/lib/format";

const STATUS_TONE: Record<DocStatus, Tone> = {
  uploaded: "neutral",
  queued: "neutral",
  processing: "neutral",
  needs_review: "warn",
  confirmed: "ok",
  failed: "danger",
};

/** Uploaded documents with their processing status; links continue the review. */
export function UploadsList({ items }: { items: DocumentListItem[] }) {
  const { t } = useTranslation();
  const lang = currentLang();
  if (items.length === 0) return <EmptyState message={t("bills.emptyUploads")} />;
  return (
    <ul>
      {items.map((doc) => (
        <li key={doc.id} className="border-b border-border last:border-0">
          <Link
            to={doc.bill_id ? `/bills/${doc.bill_id}` : `/documents/${doc.id}`}
            className="flex min-h-14 items-center gap-3 py-3"
          >
            <FileText size={18} className="shrink-0 text-text-2" aria-hidden />
            <div className="min-w-0 flex-1">
              <p className="truncate text-text-1">{doc.filename}</p>
              <p translate="no" className="t-small text-text-2">
                {formatDateTime(doc.created_at, lang)}
              </p>
            </div>
            <Badge tone={STATUS_TONE[doc.status]}>{t(`bills.docStatus.${doc.status}`)}</Badge>
            <ChevronRight size={18} className="shrink-0 text-text-3" aria-hidden />
          </Link>
        </li>
      ))}
    </ul>
  );
}
