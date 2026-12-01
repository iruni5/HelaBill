import { api } from "@/api/client";
import type { KnowledgeDocument, KnowledgeResult, Lang } from "@/api/types";

export const listKnowledge = (params: { language?: Lang; q?: string } = {}) =>
  api<{ items: KnowledgeDocument[] }>("/api/v1/knowledge/documents", {
    query: params,
    auth: false,
  });

export const searchKnowledge = (q: string, language?: Lang) =>
  api<{ results: KnowledgeResult[] }>("/api/v1/knowledge/search", {
    query: { q, language },
    auth: false,
  });
