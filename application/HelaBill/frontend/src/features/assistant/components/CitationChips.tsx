import { useTranslation } from "react-i18next";
import { ExternalLink, FileText } from "lucide-react";
import type { Citation } from "@/api/types";
import { Dialog } from "@/design-system/Dialog";
import { currentLang } from "@/i18n";
import { formatDate } from "@/lib/format";
import { isWebUrl } from "@/lib/url";

export function CitationChips({
  citations,
  onSelect,
}: {
  citations: Citation[];
  onSelect: (c: Citation) => void;
}) {
  const { t } = useTranslation();
  return (
    <ul className="flex flex-wrap gap-2" aria-label={t("assistant.sources")}>
      {citations.map((c) => (
        <li key={c.id}>
          <button
            type="button"
            onClick={() => onSelect(c)}
            className="inline-flex min-h-9 max-w-[260px] items-center gap-1.5 rounded-pill border border-border bg-panel-strong px-3 text-xs text-text-2 hover:text-text-1"
          >
            <FileText size={12} aria-hidden />
            <span translate="no">{c.id}</span>
            <span className="truncate">{c.title}</span>
            {c.page ? <span translate="no">· {t("assistant.page", { page: c.page })}</span> : null}
          </button>
        </li>
      ))}
    </ul>
  );
}

/** Source drawer: publisher, date, page and the retrieved snippet, with a link out. */
export function SourceDrawer({
  citation,
  onClose,
}: {
  citation: Citation | null;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  return (
    <Dialog
      variant="sheet"
      open={citation !== null}
      onOpenChange={(open) => (open ? undefined : onClose())}
      title={citation?.title ?? t("assistant.sources")}
      description={
        citation ? (
          <span translate="no">
            {citation.publisher}
            {citation.published_on ? ` · ${formatDate(citation.published_on, currentLang())}` : ""}
            {citation.page ? ` · ${t("assistant.page", { page: citation.page })}` : ""}
          </span>
        ) : undefined
      }
      closeLabel={t("common.close")}
    >
      {citation ? (
        <div className="flex flex-col gap-3">
          {citation.section ? (
            <p className="t-small font-medium text-text-2">{citation.section}</p>
          ) : null}
          <blockquote className="rounded-control border-l-2 border-accent bg-panel-strong p-3 text-text-1">
            {citation.snippet}
          </blockquote>
          {isWebUrl(citation.url) ? (
            <a
              href={citation.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 items-center gap-1 text-accent-text underline"
            >
              {t("assistant.openSource")} <ExternalLink size={14} aria-hidden />
            </a>
          ) : null}
        </div>
      ) : null}
    </Dialog>
  );
}
