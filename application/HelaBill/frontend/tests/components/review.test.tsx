import { afterEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import DocumentPage from "@/features/review/pages/DocumentPage";
import { documentStatus, extraction } from "../fixtures";
import { jsonResponse, mockFetch, renderWithProviders } from "../utils";

afterEach(() => vi.unstubAllGlobals());

const fileUrl = jsonResponse({ url: "/api/v1/files/signed", expires_at: "2026-11-29T10:05:00Z" });

function renderDocument() {
  return renderWithProviders(<DocumentPage />, {
    route: "/documents/doc-1",
    path: "/documents/:documentId",
    extraRoutes: [{ path: "/bills/:billId", element: <p>Bill page</p> }],
  });
}

describe("Review screen", () => {
  it("lists flagged fields first with confidence and blocks confirm until resolved", async () => {
    mockFetch({
      "GET /api/v1/documents/doc-1": jsonResponse(documentStatus),
      "GET /api/v1/documents/doc-1/extraction": jsonResponse(extraction()),
      "GET /api/v1/documents/doc-1/file-url": fileUrl,
    });
    renderDocument();
    expect(await screen.findByText("Needs your attention")).toBeInTheDocument();
    expect(screen.getByText("Check this")).toBeInTheDocument();
    expect(screen.getByText("Confidence 54%")).toBeInTheDocument();
    expect(screen.getByText("Read as “l45”")).toBeInTheDocument();
    expect(screen.getByText("1 field still needs your attention.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirm and calculate" })).toBeDisabled();
  });

  it("saves a correction via PATCH and enables confirm", async () => {
    const corrected = extraction({
      fields: [
        {
          name: "units_kwh",
          value: "145",
          raw_text: "l45",
          confidence: "0.540",
          status: "corrected",
          page: 1,
          bbox: null,
          user_value: "146",
        },
        extraction().fields[1]!,
      ],
      checks: [{ rule: "readings_match_units", passed: true, message: "", fields: ["units_kwh"] }],
      can_confirm: true,
      unresolved: [],
    });
    const fetchMock = mockFetch({
      "GET /api/v1/documents/doc-1": jsonResponse(documentStatus),
      "GET /api/v1/documents/doc-1/extraction": jsonResponse(extraction()),
      "GET /api/v1/documents/doc-1/file-url": fileUrl,
      "PATCH /api/v1/documents/doc-1/extraction": jsonResponse(corrected),
      "POST /api/v1/documents/doc-1/confirm": jsonResponse(
        { bill_id: "bill-9", calculation: null },
        201,
      ),
    });
    renderDocument();
    await userEvent.click(await screen.findByRole("button", { name: "Edit: Units (kWh)" }));
    const input = screen.getByRole("textbox", { name: "Units (kWh)" });
    await userEvent.clear(input);
    await userEvent.type(input, "146");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Confirmed by you")).toBeInTheDocument();
    const patchCall = fetchMock.mock.calls.find(([, init]) => init?.method === "PATCH");
    expect(JSON.parse(String(patchCall?.[1]?.body))).toEqual({ fields: { units_kwh: "146" } });

    const confirm = screen.getByRole("button", { name: "Confirm and calculate" });
    expect(confirm).toBeEnabled();
    await userEvent.click(confirm);
    expect(await screen.findByText("Bill page")).toBeInTheDocument();
  });

  it("accepting a flagged value sends the same value back", async () => {
    const fetchMock = mockFetch({
      "GET /api/v1/documents/doc-1": jsonResponse(documentStatus),
      "GET /api/v1/documents/doc-1/extraction": jsonResponse(extraction()),
      "GET /api/v1/documents/doc-1/file-url": fileUrl,
      "PATCH /api/v1/documents/doc-1/extraction": jsonResponse(extraction()),
    });
    renderDocument();
    await userEvent.click(await screen.findByRole("button", { name: "Accept" }));
    const patchCall = fetchMock.mock.calls.find(([, init]) => init?.method === "PATCH");
    expect(JSON.parse(String(patchCall?.[1]?.body))).toEqual({ fields: { units_kwh: "145" } });
  });

  it("shows processing stages while the job runs", async () => {
    mockFetch({
      "GET /api/v1/documents/doc-1": jsonResponse({
        ...documentStatus,
        status: "processing",
        stage: "extracting",
        progress_pct: 50,
      }),
    });
    renderDocument();
    expect(await screen.findByText("Finding the numbers")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "50");
  });

  it("offers retry and manual entry when processing fails", async () => {
    mockFetch({
      "GET /api/v1/documents/doc-1": jsonResponse({
        ...documentStatus,
        status: "failed",
        stage: "failed",
        error_code: "OCR_UNAVAILABLE",
      }),
    });
    renderDocument();
    expect(await screen.findByText(/Photo reading isn't available/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Enter manually" })).toHaveAttribute(
      "href",
      "/bills/new",
    );
  });
});
