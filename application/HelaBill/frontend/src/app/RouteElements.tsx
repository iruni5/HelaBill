import { Suspense } from "react";
import type { ComponentType, LazyExoticComponent } from "react";
import { Navigate } from "react-router";
import { SkeletonCard } from "@/design-system/Skeleton";
import { useAuth } from "@/features/auth/context";

/** Lazy screen with a content-shaped skeleton while its chunk loads. */
export function Lazy({ page: Page }: { page: LazyExoticComponent<ComponentType> }) {
  return (
    <Suspense
      fallback={
        <div className="flex flex-col gap-4 p-4">
          <SkeletonCard />
          <SkeletonCard lines={3} kpi={false} />
        </div>
      }
    >
      <Page />
    </Suspense>
  );
}

/** "/" shows the landing page, or the dashboard when already signed in. */
export function HomeRoute({ landing }: { landing: LazyExoticComponent<ComponentType> }) {
  const { ready, user } = useAuth();
  if (ready && user) return <Navigate to="/dashboard" replace />;
  return <Lazy page={landing} />;
}
