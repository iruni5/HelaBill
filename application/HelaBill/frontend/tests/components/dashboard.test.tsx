import { afterEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import DashboardPage from "@/features/dashboard/pages/DashboardPage";
import { summary } from "../fixtures";
import { errorResponse, jsonResponse, mockFetch, renderWithProviders } from "../utils";

afterEach(() => vi.unstubAllGlobals());

const points = {
  points: [
    {
      bill_id: "bill-1",
      period_start: "2026-09-12",
      period_end: "2026-10-12",
      days: 30,
      units_kwh: "105.00",
      daily_avg: "3.50",
      total: "3300.00",
      is_estimate: false,
      source: "upload",
    },
    {
      bill_id: "bill-2",
      period_start: "2026-10-12",
      period_end: "2026-11-11",
      days: 30,
      units_kwh: "145.00",
      daily_avg: "4.83",
      total: "4512.37",
      is_estimate: false,
      source: "upload",
    },
  ],
};

describe("Dashboard", () => {
  it("shows loading skeletons first", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise<Response>(() => {})),
    );
    renderWithProviders(<DashboardPage />);
    expect(screen.getByRole("status")).toHaveAttribute("aria-busy", "true");
  });

  it("shows the empty state with an upload action when there are no bills", async () => {
    mockFetch({
      "GET /api/v1/analytics/summary": jsonResponse(
        summary({
          latest_bill: null,
          previous_bill: null,
          change_vs_previous: null,
          bill_count: 0,
          flags: [],
        }),
      ),
      "GET /api/v1/analytics/consumption": jsonResponse({ points: [] }),
    });
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText("No bills yet. Upload your first bill.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Upload a bill" })).toHaveAttribute("href", "/upload");
  });

  it("shows an error with retry", async () => {
    const fetchMock = mockFetch({
      "GET /api/v1/analytics/summary": errorResponse("DB_UNAVAILABLE", 503),
      "GET /api/v1/analytics/consumption": jsonResponse({ points: [] }),
    });
    renderWithProviders(<DashboardPage />);
    expect(
      await screen.findByText("HelaBill is under maintenance. The calculator still works."),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(
      fetchMock.mock.calls.filter(([u]) => String(u).includes("summary")).length,
    ).toBeGreaterThanOrEqual(2);
  });

  it("shows the latest bill, the change and the insight sentence", async () => {
    mockFetch({
      "GET /api/v1/analytics/summary": jsonResponse(summary()),
      "GET /api/v1/analytics/consumption": jsonResponse(points),
    });
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText("4,512.37")).toBeInTheDocument();
    expect(screen.getByText("+38.1%")).toBeInTheDocument();
    const insight = screen.getByText(/Your usage rose/);
    expect(insight).toHaveTextContent(
      "Your usage rose 38.1% compared with your previous bill, crossing the 60-unit band.",
    );
    expect(screen.getByRole("link", { name: "Open latest bill" })).toHaveAttribute(
      "href",
      "/bills/bill-2",
    );
    expect(screen.getByRole("img", { name: /2 bills\. Latest 145 kWh/ })).toBeInTheDocument();
  });

  it("labels demo data", async () => {
    mockFetch({
      "GET /api/v1/analytics/summary": jsonResponse(summary({ has_demo_data: true })),
      "GET /api/v1/analytics/consumption": jsonResponse(points),
    });
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText("Demo data")).toBeInTheDocument();
  });
});
