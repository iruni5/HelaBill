import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  api,
  apiUrl,
  buildQuery,
  setTokenProvider,
  setUnauthorizedHandler,
  toApiError,
} from "@/api/client";
import { errorCode, errorMessage } from "@/api/errors";
import i18n from "@/i18n";
import { errorResponse, jsonResponse, mockFetch } from "../utils";

afterEach(() => {
  vi.unstubAllGlobals();
  setTokenProvider(async () => null);
  setUnauthorizedHandler(() => {});
});

describe("toApiError", () => {
  it("parses the standard error body", async () => {
    const error = await toApiError(
      errorResponse("BILL_PERIOD_OVERLAP", 409, { existing_bill_id: "b1" }),
    );
    expect(error).toBeInstanceOf(ApiError);
    expect(error.code).toBe("BILL_PERIOD_OVERLAP");
    expect(error.status).toBe(409);
    expect(error.details).toEqual({ existing_bill_id: "b1" });
    expect(error.requestId).toBe("req-1");
  });

  it("falls back to a code from the status when the body isn't ours", async () => {
    const error = await toApiError(new Response("<html>oops</html>", { status: 502 }));
    expect(error.code).toBe("SERVER_ERROR");
    expect((await toApiError(new Response("", { status: 404 }))).code).toBe("NOT_FOUND");
    expect((await toApiError(new Response("", { status: 401 }))).code).toBe("UNAUTHENTICATED");
  });

  it("reads Retry-After on 429", async () => {
    const response = jsonResponse({ error: { code: "RATE_LIMITED", message: "slow down" } }, 429, {
      "Retry-After": "30",
    });
    expect((await toApiError(response)).retryAfter).toBe(30);
  });
});

describe("api()", () => {
  it("adds the bearer token and parses JSON", async () => {
    setTokenProvider(async () => "tok");
    const fetchMock = mockFetch({ "GET /api/v1/me": jsonResponse({ id: "u1" }) });
    await expect(api("/api/v1/me")).resolves.toEqual({ id: "u1" });
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer tok");
  });

  it("omits the token for public calls", async () => {
    setTokenProvider(async () => "tok");
    const fetchMock = mockFetch({ "GET /api/v1/tariffs": jsonResponse({ items: [] }) });
    await api("/api/v1/tariffs", { auth: false });
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect((init.headers as Record<string, string>).Authorization).toBeUndefined();
  });

  it("throws ApiError with the server code and calls the 401 handler", async () => {
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);
    mockFetch({ "GET /api/v1/me": errorResponse("UNAUTHENTICATED", 401) });
    await expect(api("/api/v1/me")).rejects.toMatchObject({ code: "UNAUTHENTICATED", status: 401 });
    expect(onUnauthorized).toHaveBeenCalledOnce();
  });

  it("maps network failures to NETWORK_ERROR", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))),
    );
    await expect(api("/api/v1/me")).rejects.toMatchObject({ code: "NETWORK_ERROR" });
  });

  it("resolves 204 to undefined", async () => {
    mockFetch({ "DELETE /api/v1/bills/x": new Response(null, { status: 204 }) });
    await expect(api("/api/v1/bills/x", { method: "DELETE" })).resolves.toBeUndefined();
  });

  it("builds URLs and query strings", () => {
    expect(apiUrl("/api/v1/files/abc")).toBe("http://localhost:8000/api/v1/files/abc");
    expect(apiUrl("https://cdn.example/x")).toBe("https://cdn.example/x");
    expect(buildQuery({ a: "1", b: undefined, c: null, d: "", e: 2 })).toBe("?a=1&e=2");
  });
});

describe("error messages", () => {
  it("translates by code and never shows raw server text", () => {
    const t = i18n.getFixedT("en");
    expect(errorMessage(t, new ApiError("DUPLICATE_UPLOAD", "raw", 409))).toBe(
      "You already uploaded this file.",
    );
    expect(errorMessage(t, new ApiError("SOMETHING_NEW", "raw server text", 500))).toBe(
      "Something went wrong. Please try again.",
    );
    expect(errorCode(new Error("x"))).toBe("UNKNOWN_ERROR");
  });
});
