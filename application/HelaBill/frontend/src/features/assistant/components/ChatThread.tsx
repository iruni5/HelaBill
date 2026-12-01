import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { Loader2 } from "lucide-react";
import type { ChatMessage, Citation } from "@/api/types";
import { ErrorState, Notice } from "@/design-system/States";
import type { StreamState } from "../hooks";
import { MessageBubble } from "./MessageBubble";

interface ChatThreadProps {
  messages: ChatMessage[];
  stream: StreamState | null;
  streaming: boolean;
  onCitation: (c: Citation) => void;
  onSuggestion: (q: string) => void;
}

const SUGGESTIONS = [
  "assistant.suggestion1",
  "assistant.suggestion2",
  "assistant.suggestion3",
  "assistant.suggestion4",
];

export function ChatThread({
  messages,
  stream,
  streaming,
  onCitation,
  onSuggestion,
}: ChatThreadProps) {
  const { t } = useTranslation();
  const endRef = useRef<HTMLDivElement>(null);
  const persisted = stream?.done
    ? messages.some((m) => String(m.id) === String(stream.done?.message_id))
    : false;
  const showStream = stream !== null && !persisted;

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [messages.length, stream?.answer]);

  if (messages.length === 0 && !showStream) {
    return (
      <div className="flex flex-col gap-4 py-6">
        <p className="text-text-2">{t("assistant.emptyPrompt")}</p>
        <ul className="flex flex-wrap gap-2">
          {SUGGESTIONS.map((key) => (
            <li key={key}>
              <button
                type="button"
                onClick={() => onSuggestion(t(key))}
                className="min-h-11 rounded-pill border border-border bg-panel-strong px-4 text-left text-sm text-text-1 hover:bg-white/15"
              >
                {t(key)}
              </button>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5 py-4" aria-live="polite" aria-busy={streaming}>
      {messages.map((m) => (
        <MessageBubble
          key={m.id}
          role={m.role}
          content={m.content}
          citations={m.citations}
          onCitation={onCitation}
        />
      ))}
      {showStream && stream ? (
        <>
          <MessageBubble role="user" content={stream.question} />
          {stream.tool ? (
            <p className="t-small flex items-center gap-2 text-text-2">
              <Loader2 size={14} className="animate-spin" aria-hidden />
              {t("assistant.tool", {
                name: t(`assistant.tools.${stream.tool}`, { defaultValue: stream.tool }),
              })}
            </p>
          ) : null}
          {stream.answer ? (
            <MessageBubble
              role="assistant"
              content={stream.answer}
              citations={stream.citations}
              onCitation={onCitation}
              streaming={streaming}
            />
          ) : streaming && !stream.tool ? (
            <p className="t-small flex items-center gap-2 text-text-2">
              <Loader2 size={14} className="animate-spin" aria-hidden />
              {t("assistant.thinking")}
            </p>
          ) : null}
          {stream.done?.guard &&
          stream.done.guard.numeric_removed + stream.done.guard.citations_removed > 0 ? (
            <Notice tone="warn">{t("assistant.guardNote")}</Notice>
          ) : null}
          {stream.errorCode ? (
            <ErrorState
              title={t(`errors.${stream.errorCode}`, { defaultValue: t("errors.AI_UNAVAILABLE") })}
            />
          ) : null}
        </>
      ) : null}
      <div ref={endRef} />
    </div>
  );
}
