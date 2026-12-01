import { useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { useTranslation } from "react-i18next";
import type { Citation } from "@/api/types";
import { Card } from "@/design-system/Card";
import { Notice } from "@/design-system/States";
import { PageHeader } from "@/components/PageHeader";
import { currentLang } from "@/i18n";
import { formatPeriod } from "@/lib/format";
import { useBill } from "@/features/bills/hooks";
import { useSummary } from "@/features/analytics/hooks";
import { ChatThread } from "../components/ChatThread";
import { SourceDrawer } from "../components/CitationChips";
import { Composer } from "../components/Composer";
import { ConversationList } from "../components/ConversationList";
import {
  useChatStream,
  useConversation,
  useConversations,
  useCreateConversation,
  useDeleteConversation,
  useUsage,
} from "../hooks";

export default function AssistantPage() {
  const { t } = useTranslation();
  const lang = currentLang();
  const navigate = useNavigate();
  const { conversationId } = useParams();
  const [params, setParams] = useSearchParams();
  const billId = params.get("bill");
  const conversations = useConversations();
  const conversation = useConversation(conversationId);
  const usage = useUsage();
  const summary = useSummary();
  const attached = useBill(billId ?? undefined);
  const create = useCreateConversation();
  const remove = useDeleteConversation();
  const chat = useChatStream();
  const [source, setSource] = useState<Citation | null>(null);

  const limitReached = usage.data ? usage.data.requests_today >= usage.data.daily_limit : false;
  const unavailable = usage.data ? !usage.data.available : false;
  const latestBillId = summary.data?.latest_bill?.id;

  function setBill(id: string | null) {
    const next = new URLSearchParams(params);
    if (id) next.set("bill", id);
    else next.delete("bill");
    setParams(next, { replace: true });
  }

  async function ask(question: string) {
    let id = conversationId;
    if (!id) {
      const created = await create.mutateAsync(lang);
      id = created.id;
      navigate({ pathname: `/assistant/${id}`, search: params.toString() }, { replace: true });
    }
    void chat.send(id, question, billId);
  }

  const list = (
    <ConversationList
      items={conversations.data?.items}
      loading={conversations.isPending}
      onNew={() => {
        chat.clear();
        navigate("/assistant");
      }}
      onDelete={(id) =>
        remove.mutate(id, {
          onSuccess: () => (id === conversationId ? navigate("/assistant") : undefined),
        })
      }
    />
  );

  return (
    <>
      <PageHeader
        light={t("assistant.titleLight")}
        bold={t("assistant.titleBold")}
        sub={t("assistant.disclaimer")}
        actions={
          usage.data ? (
            <span translate="no" className="t-small text-text-2">
              {t("assistant.limit", {
                used: usage.data.requests_today,
                limit: usage.data.daily_limit,
              })}
            </span>
          ) : undefined
        }
      />
      <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
        <aside className="hidden lg:block">{list}</aside>
        <details className="surface p-3 lg:hidden">
          <summary className="min-h-11 cursor-pointer content-center font-medium text-text-1">
            {t("assistant.conversations")}
          </summary>
          <div className="mt-2">{list}</div>
        </details>
        <Card className="flex min-h-[60dvh] flex-col">
          {unavailable ? <Notice tone="warn">{t("assistant.unavailable")}</Notice> : null}
          {limitReached ? <Notice tone="warn">{t("assistant.limitReached")}</Notice> : null}
          <div className="flex-1">
            <ChatThread
              messages={conversation.data?.messages ?? []}
              stream={chat.stream}
              streaming={chat.streaming}
              onCitation={setSource}
              onSuggestion={(q) => void ask(q)}
            />
          </div>
          <div className="sticky bottom-[calc(var(--bottom-bar-h)+env(safe-area-inset-bottom,0px))] md:bottom-0">
            <Composer
              disabled={unavailable || limitReached || create.isPending}
              streaming={chat.streaming}
              attachedLabel={
                attached.data
                  ? t("assistant.attached", {
                      period: formatPeriod(
                        attached.data.bill.period_start,
                        attached.data.bill.period_end,
                        lang,
                      ),
                    })
                  : null
              }
              canAttach={Boolean(latestBillId)}
              onAttach={() => setBill(latestBillId ?? null)}
              onDetach={() => setBill(null)}
              onSend={(q) => void ask(q)}
              onStop={chat.stop}
            />
          </div>
        </Card>
      </div>
      <SourceDrawer citation={source} onClose={() => setSource(null)} />
    </>
  );
}
