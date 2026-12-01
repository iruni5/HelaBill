import { useTranslation } from "react-i18next";
import type { Citation } from "@/api/types";
import { ProvenanceLabel } from "@/design-system/Badge";
import { cn } from "@/design-system/cn";
import { renderMarkdown } from "@/lib/markdown";
import { CitationChips } from "./CitationChips";

interface MessageBubbleProps {
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  onCitation?: (citation: Citation) => void;
  streaming?: boolean;
}

/** User text is plain; assistant markdown is sanitised and labelled "AI explanation". */
export function MessageBubble({
  role,
  content,
  citations = [],
  onCitation,
  streaming,
}: MessageBubbleProps) {
  const { t } = useTranslation();
  if (role === "user") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] rounded-[18px] rounded-br-md bg-panel-strong px-4 py-2.5 whitespace-pre-wrap text-text-1">
          {content}
        </p>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-2">
      <ProvenanceLabel kind="ai">{t("provenance.ai")}</ProvenanceLabel>
      <div
        className={cn(
          "prose-chat max-w-[95%] text-text-1",
          streaming && "after:ml-1 after:animate-pulse after:content-['▍']",
        )}
        // Sanitised by DOMPurify in renderMarkdown (the single permitted use, §9).
        dangerouslySetInnerHTML={{ __html: renderMarkdown(content) }}
      />
      {citations.length > 0 && onCitation ? (
        <CitationChips citations={citations} onSelect={onCitation} />
      ) : null}
    </div>
  );
}
