import { useCallback, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Citation, DoneEvent, Lang } from "@/api/types";
import { errorCode } from "@/api/errors";
import { readSse } from "@/api/sse";
import {
  createConversation,
  deleteConversation,
  getConversation,
  getUsage,
  listConversations,
  sendMessage,
} from "./api";

export const assistantKeys = {
  list: ["assistant", "conversations"] as const,
  detail: (id: string) => ["assistant", "conversation", id] as const,
  usage: ["assistant", "usage"] as const,
};

export function useConversations() {
  return useQuery({ queryKey: assistantKeys.list, queryFn: listConversations });
}

export function useConversation(id: string | undefined) {
  return useQuery({
    queryKey: assistantKeys.detail(id ?? ""),
    queryFn: () => getConversation(id ?? ""),
    enabled: Boolean(id),
  });
}

export function useUsage() {
  return useQuery({ queryKey: assistantKeys.usage, queryFn: getUsage, retry: false });
}

export function useCreateConversation() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (language: Lang) => createConversation(language),
    onSuccess: () => client.invalidateQueries({ queryKey: assistantKeys.list }),
  });
}

export function useDeleteConversation() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: deleteConversation,
    onSuccess: () => client.invalidateQueries({ queryKey: assistantKeys.list }),
  });
}

export interface StreamState {
  question: string;
  answer: string;
  tool: string | null;
  citations: Citation[];
  done: DoneEvent | null;
  errorCode: string | null;
}

function parse<T>(data: string): T | null {
  try {
    return JSON.parse(data) as T;
  } catch {
    return null;
  }
}

/** Sends a question and folds the SSE events (token, tool, citation, done, error) into state. */
export function useChatStream() {
  const client = useQueryClient();
  const [stream, setStream] = useState<StreamState | null>(null);
  const [streaming, setStreaming] = useState(false);
  const controller = useRef<AbortController | null>(null);

  const send = useCallback(
    async (conversationId: string, question: string, billId: string | null) => {
      controller.current?.abort();
      const abort = new AbortController();
      controller.current = abort;
      setStreaming(true);
      setStream({ question, answer: "", tool: null, citations: [], done: null, errorCode: null });
      const update = (fn: (s: StreamState) => StreamState) => setStream((s) => (s ? fn(s) : s));
      try {
        const response = await sendMessage(conversationId, question, billId, abort.signal);
        await readSse(
          response,
          ({ event, data }) => {
            if (event === "token") {
              const text = parse<{ text: string }>(data)?.text ?? "";
              update((s) => ({ ...s, answer: s.answer + text }));
            } else if (event === "tool") {
              update((s) => ({ ...s, tool: parse<{ name: string }>(data)?.name ?? null }));
            } else if (event === "citation") {
              const citation = parse<Citation>(data);
              if (citation)
                update((s) => ({
                  ...s,
                  citations: [...s.citations.filter((c) => c.id !== citation.id), citation],
                }));
            } else if (event === "done") {
              const done = parse<DoneEvent>(data);
              update((s) => ({
                ...s,
                done,
                tool: null,
                answer: done?.content ?? s.answer,
                citations: done?.citations ?? s.citations,
              }));
            } else if (event === "error") {
              update((s) => ({
                ...s,
                tool: null,
                errorCode: parse<{ code: string }>(data)?.code ?? "AI_UNAVAILABLE",
              }));
            }
          },
          abort.signal,
        );
      } catch (error) {
        if (!(error instanceof DOMException && error.name === "AbortError")) {
          update((s) => ({ ...s, errorCode: errorCode(error) }));
        }
      } finally {
        setStreaming(false);
        void client.invalidateQueries({ queryKey: assistantKeys.detail(conversationId) });
        void client.invalidateQueries({ queryKey: assistantKeys.usage });
        void client.invalidateQueries({ queryKey: assistantKeys.list });
      }
    },
    [client],
  );

  const stop = useCallback(() => controller.current?.abort(), []);
  const clear = useCallback(() => setStream(null), []);

  return { stream, streaming, send, stop, clear };
}
