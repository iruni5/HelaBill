import { useState } from "react";
import type { ReactNode } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { createQueryClient } from "./queryClient";
import type { AuthAdapter } from "@/features/auth/adapter";
import { AuthProvider } from "@/features/auth/AuthProvider";

export function AppProviders({ adapter, children }: { adapter: AuthAdapter; children: ReactNode }) {
  const [client] = useState(createQueryClient);
  return (
    <QueryClientProvider client={client}>
      <AuthProvider adapter={adapter}>{children}</AuthProvider>
    </QueryClientProvider>
  );
}
