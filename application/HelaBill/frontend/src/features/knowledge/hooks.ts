import { useEffect, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { Lang } from "@/api/types";
import { listKnowledge, searchKnowledge } from "./api";

export function useDebounced<T>(value: T, ms = 350): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), ms);
    return () => window.clearTimeout(timer);
  }, [value, ms]);
  return debounced;
}

export function useKnowledgeDocuments(language?: Lang) {
  return useQuery({
    queryKey: ["knowledge", "documents", language ?? "all"],
    queryFn: () => listKnowledge({ language }),
  });
}

export function useKnowledgeSearch(q: string, language?: Lang) {
  const query = q.trim();
  return useQuery({
    queryKey: ["knowledge", "search", query, language ?? "all"],
    queryFn: () => searchKnowledge(query, language),
    enabled: query.length >= 2,
    placeholderData: keepPreviousData,
  });
}
