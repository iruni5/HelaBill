import type { TFunction } from "i18next";
import { ApiError } from "./client";

/**
 * Map any thrown value to translated user text. The error `code` keys the message
 * (errors.<CODE>); unknown codes fall back to a generic message — raw server text is
 * never shown (§8 error pattern).
 */
export function errorCode(error: unknown): string {
  if (error instanceof ApiError) return error.code;
  if (error instanceof Error && "code" in error && typeof error.code === "string")
    return error.code;
  return "UNKNOWN_ERROR";
}

export function errorMessage(t: TFunction, error: unknown): string {
  const code = errorCode(error);
  const key = `errors.${code}`;
  const translated = t(key, { defaultValue: "" });
  return translated || t("errors.UNKNOWN_ERROR");
}

export function isApiError(error: unknown, code?: string): error is ApiError {
  return error instanceof ApiError && (code === undefined || error.code === code);
}
