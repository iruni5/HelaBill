import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/context";
import { createPremises, deleteMe, getMe, updateMe } from "./api";

export const meKey = ["me"] as const;

/** The signed-in user's profile and homes. Disabled when signed out. */
export function useMe() {
  const { user } = useAuth();
  return useQuery({ queryKey: meKey, queryFn: getMe, enabled: Boolean(user), staleTime: 60_000 });
}

export function useUpdateMe() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: updateMe,
    onSuccess: (me) => client.setQueryData(meKey, me),
  });
}

export function useCreatePremises() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: createPremises,
    onSuccess: () => client.invalidateQueries({ queryKey: meKey }),
  });
}

export function useDeleteAccount() {
  const { signOut } = useAuth();
  return useMutation({
    mutationFn: deleteMe,
    onSuccess: () => signOut(),
  });
}
