import { useTranslation } from "react-i18next";
import { ExternalLink } from "lucide-react";
import type { KnowledgeDocument } from "@/api/types";
import { Badge } from "@/design-system/Badge";
import { currentLang } from "@/i18n";
import { formatDate } from "@/lib/format";
import { isWebUrl } from "@/lib/url";

/** Every item shows publisher, date, language and a link (§1 module E). */
export function DocumentList({ items }: { items: KnowledgeDocument[] }) {
  const { t } = useTranslation();
  const lang = currentLang();
  return (
    <ul>
      {items.map((doc) => (
        <li key={doc.id} className="border-b border-border py-3 last:border-0">
          <a
            href={isWebUrl(doc.url) ? doc.url : undefined}
            target="_blank"
            rel="noopener noreferrer"
            className="group flex min-h-11 items-start gap-3"
          >
            <div className="min-w-0 flex-1">
              <p className="font-medium text-text-1 group-hover:underline" lang={doc.language}>
                {doc.title}
              </p>
              <p className="t-small mt-0.5 flex flex-wrap items-center gap-2 text-text-2">
                <span>{doc.publisher}</span>
                {doc.published_on ? (
                  <span translate="no">
                    {t("knowledge.published", { date: formatDate(doc.published_on, lang) })}
                  </span>
                ) : null}
                <Badge>{t(`lang.${doc.language}Full`)}</Badge>
                <Badge>{doc.doc_type}</Badge>
              </p>
            </div>
            {isWebUrl(doc.url) ? (
              <ExternalLink size={16} className="mt-1 shrink-0 text-text-3" aria-hidden />
            ) : null}
          </a>
        </li>
      ))}
    </ul>
  );
}
