import { afterEach, describe, expect, it, vi } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CalculatorPage from "@/features/calculator/pages/CalculatorPage";
import { calculation } from "../fixtures";
import { errorResponse, jsonResponse, mockFetch, renderWithProviders } from "../utils";

afterEach(() => vi.unstubAllGlobals());

async function fillDates() {
  const start = screen.getByLabelText("Previous reading date");
  const end = screen.getByLabelText("This reading date");
  await userEvent.clear(start);
  await userEvent.type(start, "2026-06-01");
  await userEvent.clear(end);
  await userEvent.type(end, "2026-07-01");
}

describe("Calculator", () => {
  it("validates units before calling the API", async () => {
    const fetchMock = mockFetch({});
    renderWithProviders(<CalculatorPage />);
    await userEvent.type(screen.getByLabelText("Units used (kWh)"), "12.345");
    await userEvent.click(screen.getByRole("button", { name: "Calculate" }));
    expect(
      await screen.findByText("Enter units as a number with up to 2 decimals."),
    ).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("sends units as a decimal string and renders the itemised result", async () => {
    const fetchMock = mockFetch({ "POST /api/v1/calculator": jsonResponse(calculation) });
    renderWithProviders(<CalculatorPage />);
    await fillDates();
    await userEvent.type(screen.getByLabelText("Units used (kWh)"), "61");
    await userEvent.click(screen.getByRole("button", { name: "Calculate" }));

    const result = await screen.findByRole("region", { name: "Estimated bill" });
    const body = JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body));
    expect(body).toEqual({
      category: "DOMESTIC",
      period_start: "2026-06-01",
      period_end: "2026-07-01",
      units_kwh: "61",
    });
    expect(within(result).getByText("0–60 kWh")).toBeInTheDocument();
    expect(within(result).getByText("61–90 kWh")).toBeInTheDocument();
    expect(within(result).getAllByText("Rs 1,625.00").length).toBeGreaterThan(0);
    // Draft tariff data is never presented as official.
    expect(within(result).getByText("Unverified tariff data — not official")).toBeInTheDocument();
    expect(within(result).getByText(/Levies and taxes such as SSCL/)).toBeInTheDocument();
    expect(within(result).getByText("Calculated by HelaBill")).toBeInTheDocument();
    expect(within(result).getByText("Estimate")).toBeInTheDocument();
  });

  it("switches to meter readings and validates roll-over", async () => {
    mockFetch({});
    renderWithProviders(<CalculatorPage />);
    await userEvent.click(screen.getByRole("tab", { name: "Meter readings" }));
    await userEvent.type(screen.getByLabelText("Previous reading"), "1345");
    await userEvent.type(screen.getByLabelText("Current reading"), "1200");
    await userEvent.click(screen.getByRole("button", { name: "Calculate" }));
    expect(
      await screen.findByText(/Current reading is lower than the previous one/),
    ).toBeInTheDocument();
  });

  it("shows a translated message when no tariff covers the dates", async () => {
    mockFetch({ "POST /api/v1/calculator": errorResponse("NO_TARIFF_FOR_DATE", 422) });
    renderWithProviders(<CalculatorPage />);
    await fillDates();
    await userEvent.type(screen.getByLabelText("Units used (kWh)"), "50");
    await userEvent.click(screen.getByRole("button", { name: "Calculate" }));
    expect(
      await screen.findByText("HelaBill has no tariff for these dates yet."),
    ).toBeInTheDocument();
  });
});
