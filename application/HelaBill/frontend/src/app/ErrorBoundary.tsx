import { Component } from "react";
import type { ErrorInfo, ReactNode } from "react";
import { Translation } from "react-i18next";
import { Button } from "@/design-system/Button";

interface State {
  error: Error | null;
}

/**
 * Catches render errors (including DOM mutations by browser auto-translate that slip past the
 * translate guard) and offers a reload instead of a blank screen. Stack traces stay in the console.
 */
export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  override state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("HelaBill render error", error, info.componentStack);
  }

  override render() {
    if (!this.state.error) return this.props.children;
    return (
      <Translation>
        {(t) => (
          <div role="alert" className="mx-auto flex max-w-md flex-col gap-4 px-4 py-16">
            <h1 className="t-h1">{t("errorBoundary.title")}</h1>
            <p className="text-text-2">{t("errorBoundary.body")}</p>
            <Button onClick={() => window.location.reload()}>{t("errorBoundary.reload")}</Button>
          </div>
        )}
      </Translation>
    );
  }
}
