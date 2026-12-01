import { lazy } from "react";
import { createBrowserRouter } from "react-router";
import type { RouteObject } from "react-router";
import { AdaptiveShell, GuestOnly, RequireAuth } from "./guards";
import { PublicShell } from "./shell/PublicShell";
import { HomeRoute, Lazy } from "./RouteElements";

// Each screen is its own chunk so the first load stays small (§9: JS < 250 KB gzipped).
const pages = {
  Landing: lazy(() => import("@/features/landing/pages/LandingPage")),
  Login: lazy(() => import("@/features/auth/pages/LoginPage")),
  Register: lazy(() => import("@/features/auth/pages/RegisterPage")),
  Forgot: lazy(() => import("@/features/auth/pages/ForgotPasswordPage")),
  Reset: lazy(() => import("@/features/auth/pages/ResetPasswordPage")),
  Dashboard: lazy(() => import("@/features/dashboard/pages/DashboardPage")),
  Upload: lazy(() => import("@/features/upload/pages/UploadPage")),
  Document: lazy(() => import("@/features/review/pages/DocumentPage")),
  Bills: lazy(() => import("@/features/bills/pages/BillsPage")),
  BillDetail: lazy(() => import("@/features/bills/pages/BillDetailPage")),
  Breakdown: lazy(() => import("@/features/bills/pages/BreakdownPage")),
  BillForm: lazy(() => import("@/features/bills/pages/BillFormPage")),
  Compare: lazy(() => import("@/features/bills/pages/ComparePage")),
  Calculator: lazy(() => import("@/features/calculator/pages/CalculatorPage")),
  Analytics: lazy(() => import("@/features/analytics/pages/AnalyticsPage")),
  Assistant: lazy(() => import("@/features/assistant/pages/AssistantPage")),
  Knowledge: lazy(() => import("@/features/knowledge/pages/KnowledgePage")),
  Settings: lazy(() => import("@/features/settings/pages/SettingsPage")),
  About: lazy(() => import("@/features/settings/pages/AboutPage")),
  More: lazy(() => import("@/features/settings/pages/MorePage")),
  NotFound: lazy(() => import("./NotFoundPage")),
};

export const routes: RouteObject[] = [
  {
    element: <PublicShell />,
    children: [
      { index: true, element: <HomeRoute landing={pages.Landing} /> },
      {
        element: <GuestOnly />,
        children: [
          { path: "login", element: <Lazy page={pages.Login} /> },
          { path: "register", element: <Lazy page={pages.Register} /> },
          { path: "forgot-password", element: <Lazy page={pages.Forgot} /> },
        ],
      },
      { path: "reset-password", element: <Lazy page={pages.Reset} /> },
    ],
  },
  {
    element: <AdaptiveShell />,
    children: [
      { path: "calculator", element: <Lazy page={pages.Calculator} /> },
      { path: "knowledge", element: <Lazy page={pages.Knowledge} /> },
      { path: "about", element: <Lazy page={pages.About} /> },
    ],
  },
  {
    element: <RequireAuth />,
    children: [
      { path: "dashboard", element: <Lazy page={pages.Dashboard} /> },
      { path: "upload", element: <Lazy page={pages.Upload} /> },
      { path: "documents/:documentId", element: <Lazy page={pages.Document} /> },
      { path: "bills", element: <Lazy page={pages.Bills} /> },
      { path: "bills/new", element: <Lazy page={pages.BillForm} /> },
      { path: "bills/compare", element: <Lazy page={pages.Compare} /> },
      { path: "bills/:billId", element: <Lazy page={pages.BillDetail} /> },
      { path: "bills/:billId/breakdown", element: <Lazy page={pages.Breakdown} /> },
      { path: "bills/:billId/edit", element: <Lazy page={pages.BillForm} /> },
      { path: "analytics", element: <Lazy page={pages.Analytics} /> },
      // One route (optional segment) so creating a chat doesn't remount the page mid-stream.
      { path: "assistant/:conversationId?", element: <Lazy page={pages.Assistant} /> },
      { path: "settings", element: <Lazy page={pages.Settings} /> },
      { path: "more", element: <Lazy page={pages.More} /> },
    ],
  },
  {
    path: "*",
    element: <PublicShell />,
    children: [{ path: "*", element: <Lazy page={pages.NotFound} /> }],
  },
];

export function createRouter() {
  return createBrowserRouter(routes);
}
