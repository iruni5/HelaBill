import { env } from "@/lib/env";
import type { ErrorBody } from "./types";

/** An API failure carrying the backend's stable error `code` (keys the translated UI text). */
export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details: Record<string, unknown>;
  readonly requestId: string | undefined;
  readonly retryAfter: number | undefined;

  constructor(
    code: string,
    message: string,
    status: number,
    details: Record<string, unknown> = {},
    requestId?: string,
    retryAfter?: number,
  ) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.details = details;
    this.requestId = requestId;
    this.retryAfter = retryAfter;
  }
}

type TokenProvider = () => Promise<string | null>;

let tokenProvider: TokenProvider = async () => null;
let onUnauthorized: () => void = () => {};

/** The auth layer registers how to get the current access token. */
export function setTokenProvider(provider: TokenProvider): void {
  tokenProvider = provider;
}

export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler;
}

export function apiUrl(path: string): string {
  if (/^https?:\/\//.test(path)) return path;
  return `${env.apiBaseUrl}${path.startsWith("/") ? path : `/${path}`}`;
}

function isErrorBody(value: unknown): value is ErrorBody {
  if (typeof value !== "object" || value === null || !("error" in value)) return false;
  const error = (value as { error: unknown }).error;
  return typeof error === "object" && error !== null && "code" in error;
}

/** Turn any non-2xx response into an ApiError (never exposes raw server text). */
export async function toApiError(response: Response): Promise<ApiError> {
  const retryHeader = response.headers.get("Retry-After");
  const retryAfter = retryHeader && /^\d+$/.test(retryHeader) ? Number(retryHeader) : undefined;
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (isErrorBody(body)) {
    const { code, message, details, request_id } = body.error;
    return new ApiError(code, message, response.status, details ?? {}, request_id, retryAfter);
  }
  const fallback =
    response.status === 401
      ? "UNAUTHENTICATED"
      : response.status === 404
        ? "NOT_FOUND"
        : response.status === 429
          ? "RATE_LIMITED"
          : response.status === 422
            ? "VALIDATION_ERROR"
            : response.status >= 500
              ? "SERVER_ERROR"
              : "UNKNOWN_ERROR";
  return new ApiError(
    fallback,
    response.statusText || fallback,
    response.status,
    {},
    undefined,
    retryAfter,
  );
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | boolean | null | undefined>;
  signal?: AbortSignal;
  /** Send the Bearer token (default true). Public endpoints still work if it is missing. */
  auth?: boolean;
  headers?: Record<string, string>;
}

export function buildQuery(query: RequestOptions["query"]): string {
  if (!query) return "";
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}

/** Low-level fetch that adds the token and maps errors. Returns the raw Response on success. */
export async function apiRaw(path: string, options: RequestOptions = {}): Promise<Response> {
  const { method = "GET", body, query, signal, auth = true, headers = {} } = options;
  const finalHeaders: Record<string, string> = { Accept: "application/json", ...headers };
  if (auth) {
    const token = await tokenProvider();
    if (token) finalHeaders.Authorization = `Bearer ${token}`;
  }
  let payload: BodyInit | undefined;
  if (body instanceof FormData) {
    payload = body;
  } else if (body !== undefined) {
    finalHeaders["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let response: Response;
  try {
    response = await fetch(apiUrl(path) + buildQuery(query), {
      method,
      headers: finalHeaders,
      body: payload,
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("NETWORK_ERROR", "Network request failed", 0);
  }
  if (!response.ok) {
    const apiError = await toApiError(response);
    if (response.status === 401 && auth) onUnauthorized();
    throw apiError;
  }
  return response;
}

/** JSON request. 204 responses resolve to `undefined`. */
export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await apiRaw(path, options);
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
}
