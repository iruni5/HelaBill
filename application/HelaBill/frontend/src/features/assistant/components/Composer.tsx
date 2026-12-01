import { useState } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { Paperclip, Send, Square, X } from "lucide-react";
import { IconButton } from "@/design-system/IconButton";

interface ComposerProps {
  disabled: boolean;
  streaming: boolean;
  attachedLabel: string | null;
  canAttach: boolean;
  onAttach: () => void;
  onDetach: () => void;
  onSend: (text: string) => void;
  onStop: () => void;
}

/** Question input fixed above the keyboard on phones, with the attach-bill chip. */
export function Composer({
  disabled,
  streaming,
  attachedLabel,
  canAttach,
  onAttach,
  onDetach,
  onSend,
  onStop,
}: ComposerProps) {
  const { t } = useTranslation();
  const [text, setText] = useState("");

  function submit(event?: FormEvent) {
    event?.preventDefault();
    const value = text.trim();
    if (!value || disabled || streaming) return;
    onSend(value);
    setText("");
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <form
      onSubmit={submit}
      className="flex flex-col gap-2 border-t border-border bg-bg-0/95 pt-3 backdrop-blur-[var(--panel-blur)]"
    >
      <div className="flex flex-wrap gap-2">
        {attachedLabel ? (
          <span className="inline-flex min-h-9 items-center gap-1 rounded-pill border border-border bg-panel-strong pr-1 pl-3 text-xs text-text-2">
            <Paperclip size={12} aria-hidden />
            {attachedLabel}
            <button
              type="button"
              onClick={onDetach}
              aria-label={t("assistant.removeAttachment")}
              className="inline-flex h-8 w-8 items-center justify-center rounded-full hover:bg-white/10"
            >
              <X size={14} aria-hidden />
            </button>
          </span>
        ) : canAttach ? (
          <button
            type="button"
            onClick={onAttach}
            className="inline-flex min-h-9 items-center gap-1 rounded-pill border border-dashed border-border px-3 text-xs text-text-2 hover:text-text-1"
          >
            <Paperclip size={12} aria-hidden />
            {t("assistant.attachBill")}
          </button>
        ) : null}
      </div>
      <div className="flex items-end gap-2">
        <label htmlFor="assistant-input" className="sr-only">
          {t("assistant.placeholder")}
        </label>
        <textarea
          id="assistant-input"
          rows={1}
          value={text}
          maxLength={2000}
          disabled={disabled}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder={t("assistant.placeholder")}
          className="max-h-40 min-h-11 flex-1 resize-none rounded-control border border-border bg-panel-strong px-3.5 py-2.5 text-text-1 placeholder:text-text-3 disabled:opacity-50"
        />
        {streaming ? (
          <IconButton label={t("assistant.stop")} onClick={onStop}>
            <Square size={16} aria-hidden />
          </IconButton>
        ) : (
          <IconButton
            label={t("assistant.send")}
            type="submit"
            tone="accent"
            disabled={disabled || !text.trim()}
          >
            <Send size={18} aria-hidden />
          </IconButton>
        )}
      </div>
    </form>
  );
}
