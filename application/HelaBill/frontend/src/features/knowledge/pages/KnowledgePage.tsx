import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Search } from "lucide-react";
import type { Lang } from "@/api/types";
import { Card, CardHeader } from "@/design-system/Card";
import { InputField } from "@/design-system/Field";
import { PillTabs } from "@/design-system/PillTabs";
import { LoadingRegion, Skeleton } from "@/design-system/Skeleton";
import { EmptyState, ErrorState } from "@/design-system/States";
import { errorMessage } from "@/api/errors";
import { PageHeader } from "@/components/PageHeader";
import { DocumentList } from "../components/DocumentList";
import { useDebounced, useKnowledgeDocuments, useKnowledgeSearch } from "../hooks";
import { isWebUrl } from "@/lib/url";

type LangFilter = "all" | Lang;

export default function KnowledgePage() {
  const { t } = useTranslation();
  const [q, setQ] = useState("");
  const [language, setLanguage] = useState<LangFilter>("all");
  const lang = language === "all" ? undefined : language;
  const debounced = useDebounced(q);
  const documents = useKnowledgeDocuments(lang);
  const search = useKnowledgeSearch(debounced, lang);
  const searching = debounced.trim().length >= 2;

  return (
    <div className="mx-auto w-full max-w-4xl">
      <PageHeader
        light={t("knowledge.titleLight")}
        bold={t("knowledge.titleBold")}
        sub={t("knowledge.sub")}
      />
      <div className="mb-4 flex flex-col gap-3">
        <InputField
          label={t("knowledge.searchLabel")}
          type="search"
          placeholder={t("knowledge.searchPlaceholder")}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          trailing={<Search size={18} className="mr-3 text-text-3" aria-hidden />}
        />
        <PillTabs
          label={t("lang.label")}
          value={language}
          onChange={setLanguage}
          tabs={[
            { value: "all", label: t("knowledge.allLanguages") },
            { value: "en", label: t("lang.enFull") },
            { value: "si", label: t("lang.siFull") },
            { value: "ta", label: t("lang.taFull") },
          ]}
        />
      </div>
      {searching ? (
        <Card className="mb-4" aria-labelledby="kb-matches">
          <CardHeader titleId="kb-matches" title={t("knowledge.matches")} />
          {search.isPending ? (
            <Skeleton className="h-16 w-full" />
          ) : search.isError ? (
            <ErrorState
              title={errorMessage(t, search.error)}
              onRetry={() => void search.refetch()}
              retryLabel={t("common.retry")}
            />
          ) : search.data.results.length === 0 ? (
            <p className="text-text-2">{t("knowledge.noResults")}</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {search.data.results.map((r, i) => (
                <li
                  key={`${r.document.id}-${i}`}
                  className="border-b border-border pb-3 last:border-0"
                >
                  <a
                    href={isWebUrl(r.document.url) ? r.document.url : undefined}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-medium text-text-1 underline"
                  >
                    {r.document.title}
                  </a>
                  <p className="t-small text-text-3">
                    {r.document.publisher}
                    {r.page ? (
                      <span translate="no"> · {t("assistant.page", { page: r.page })}</span>
                    ) : null}
                    {r.section ? ` · ${r.section}` : ""}
                  </p>
                  <p className="t-small mt-1 text-text-2">{r.snippet}</p>
                </li>
              ))}
            </ul>
          )}
        </Card>
      ) : null}
      <Card>
        {documents.isPending ? (
          <LoadingRegion label={t("app.loading")}>
            <Skeleton className="h-12 w-full" />
            <Skeleton className="mt-3 h-12 w-full" />
          </LoadingRegion>
        ) : documents.isError ? (
          <ErrorState
            title={t("errors.loadFailed")}
            message={errorMessage(t, documents.error)}
            onRetry={() => void documents.refetch()}
            retryLabel={t("common.retry")}
          />
        ) : documents.data.items.length === 0 ? (
          <EmptyState message={t("knowledge.empty")} />
        ) : (
          <DocumentList items={documents.data.items} />
        )}
      </Card>
    </div>
  );
}
