import { api, apiRaw } from "@/api/client";
import type { AssistantUsage, Conversation, ConversationDetail, Lang, Page } from "@/api/types";

const base = "/api/v1/assistant/conversations";

export const createConversation = (language: Lang) =>
  api<Conversation>(base, { method: "POST", body: { language } });

export const listConversations = () => api<Page<Conversation>>(base, { query: { limit: 30 } });

export const getConversation = (id: string) =>
  api<ConversationDetail>(`${base}/${encodeURIComponent(id)}`);

export const deleteConversation = (id: string) =>
  api<void>(`${base}/${encodeURIComponent(id)}`, { method: "DELETE" });

export const getUsage = () => api<AssistantUsage>("/api/v1/assistant/usage");

/**
 * Ask a question. Resolves to the streaming Response (text/event-stream); errors raised before
 * the stream starts (429 AI_DAILY_LIMIT, 503 AI_UNAVAILABLE) throw ApiError.
 */
export function sendMessage(
  conversationId: string,
  content: string,
  billId: string | null,
  signal?: AbortSignal,
): Promise<Response> {
  return apiRaw(`${base}/${encodeURIComponent(conversationId)}/messages`, {
    method: "POST",
    body: { content, ...(billId ? { context: { bill_id: billId } } : {}) },
    headers: { Accept: "text/event-stream" },
    signal,
  });
}
