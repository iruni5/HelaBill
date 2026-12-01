import { NavLink } from "react-router";
import { useTranslation } from "react-i18next";
import { MessageSquarePlus, Trash2 } from "lucide-react";
import type { Conversation } from "@/api/types";
import { Button } from "@/design-system/Button";
import { IconButton } from "@/design-system/IconButton";
import { Skeleton } from "@/design-system/Skeleton";
import { cn } from "@/design-system/cn";
import { currentLang } from "@/i18n";
import { formatDateTime } from "@/lib/format";

interface ConversationListProps {
  items: Conversation[] | undefined;
  loading: boolean;
  onNew: () => void;
  onDelete: (id: string) => void;
}

export function ConversationList({ items, loading, onNew, onDelete }: ConversationListProps) {
  const { t } = useTranslation();
  const lang = currentLang();
  return (
    <nav aria-label={t("assistant.conversations")} className="flex flex-col gap-2">
      <Button
        variant="secondary"
        icon={<MessageSquarePlus size={18} aria-hidden />}
        onClick={onNew}
      >
        {t("assistant.newChat")}
      </Button>
      {loading ? (
        <Skeleton className="h-11 w-full" />
      ) : items && items.length > 0 ? (
        <ul className="flex flex-col gap-1">
          {items.map((c) => (
            <li key={c.id} className="flex items-center gap-1">
              <NavLink
                to={`/assistant/${c.id}`}
                className={({ isActive }) =>
                  cn(
                    "flex min-h-11 min-w-0 flex-1 flex-col justify-center rounded-control px-3 py-1.5",
                    isActive ? "bg-panel-strong text-text-1" : "text-text-2 hover:text-text-1",
                  )
                }
              >
                <span className="truncate text-sm">{c.title || t("assistant.untitled")}</span>
                <span translate="no" className="t-caption text-text-3">
                  {formatDateTime(c.updated_at, lang)}
                </span>
              </NavLink>
              <IconButton
                label={t("assistant.deleteChat")}
                className="border-transparent bg-transparent"
                onClick={() => onDelete(c.id)}
              >
                <Trash2 size={16} aria-hidden />
              </IconButton>
            </li>
          ))}
        </ul>
      ) : (
        <p className="t-small px-1 text-text-3">{t("assistant.noConversations")}</p>
      )}
    </nav>
  );
}
