import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { prepareForUpload } from "@/lib/image";
import { listDocuments, uploadDocument } from "./api";

export const documentKeys = {
  all: ["documents"] as const,
  list: ["documents", "list"] as const,
  detail: (id: string) => ["documents", "detail", id] as const,
  extraction: (id: string) => ["documents", "extraction", id] as const,
};

export function useDocuments() {
  return useQuery({ queryKey: documentKeys.list, queryFn: () => listDocuments() });
}

/** Pre-process (photos only) then upload. */
export function useUpload() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ file, premisesId }: { file: File; premisesId?: string }) =>
      uploadDocument(await prepareForUpload(file), premisesId),
    onSuccess: () => client.invalidateQueries({ queryKey: documentKeys.list }),
  });
}
