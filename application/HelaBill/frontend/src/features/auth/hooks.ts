import { useState } from "react";
import { useTranslation } from "react-i18next";
import { errorMessage } from "@/api/errors";

export { useAuth } from "./context";

/** Run an auth action, exposing a translated error and pending state. */
export function useAuthAction<A extends unknown[]>(action: (...args: A) => Promise<void>) {
  const { t } = useTranslation();
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function run(...args: A): Promise<boolean> {
    setError(null);
    setPending(true);
    try {
      await action(...args);
      return true;
    } catch (err) {
      setError(errorMessage(t, err));
      return false;
    } finally {
      setPending(false);
    }
  }

  return { run, error, pending, setError };
}
