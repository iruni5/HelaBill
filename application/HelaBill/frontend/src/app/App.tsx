import { useState } from "react";
import { RouterProvider } from "react-router";
import { createAuthAdapter } from "@/features/auth/adapter";
import { ErrorBoundary } from "./ErrorBoundary";
import { AppProviders } from "./providers";
import { createRouter } from "./router";
import { WakeBanner } from "./WakeBanner";

export function App() {
  const [adapter] = useState(createAuthAdapter);
  const [router] = useState(createRouter);
  return (
    <ErrorBoundary>
      <AppProviders adapter={adapter}>
        <WakeBanner />
        <RouterProvider router={router} />
      </AppProviders>
    </ErrorBoundary>
  );
}
