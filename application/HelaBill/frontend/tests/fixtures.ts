import type {
  AnalyticsSummary,
  BillSummary,
  Calculation,
  DocumentStatus,
  Extraction,
} from "@/api/types";

/** A calculation shaped exactly like the API contract (values are illustrative, not official). */
export const calculation: Calculation = {
  id: null,
  created_at: null,
  engine_version: "1.0.0",
  total: "1625.00",
  energy_total: "1225.00",
  fixed_total: "400.00",
  levy_total: "0.00",
  is_estimate: true,
  warnings: ["TARIFF_UNVERIFIED", "LEVIES_UNVERIFIED"],
  line_items: [
    {
      label_key: "block.0_60",
      kind: "energy",
      units: "60",
      rate: "20.00",
      amount: "1200.00",
      block_from: "0.00",
      block_to: "60.00",
      tariff_version_id: "TEST-V1",
      segment: 0,
      source_pages: "1",
    },
    {
      label_key: "block.60_90",
      kind: "energy",
      units: "1",
      rate: "25.00",
      amount: "25.00",
      block_from: "60.00",
      block_to: "90.00",
      tariff_version_id: "TEST-V1",
      segment: 0,
      source_pages: "1",
    },
    {
      label_key: "fixed_charge",
      kind: "fixed",
      units: null,
      rate: "400.00",
      amount: "400.00",
      block_from: null,
      block_to: null,
      tariff_version_id: "TEST-V1",
      segment: 0,
      source_pages: "1",
    },
  ],
  segments: [
    {
      index: 0,
      tariff_version_id: "TEST-V1",
      start: "2026-06-01",
      end: "2026-07-01",
      days: 30,
      units_kwh: "61",
      regime_id: "above_60",
    },
  ],
  tariff_versions: [
    {
      id: "TEST-V1",
      status: "draft",
      effective_from: "2026-05-11",
      effective_to: null,
      source: { title: "Test tariff table", url: "https://example.test/tariff.pdf", pages: "1" },
    },
  ],
};

export function billSummary(overrides: Partial<BillSummary> = {}): BillSummary {
  return {
    id: "bill-2",
    period_start: "2026-10-12",
    period_end: "2026-11-11",
    days: 30,
    units_kwh: "145.00",
    printed_total: "4512.37",
    calculated_total: "4512.37",
    difference: "0.00",
    daily_avg_kwh: "4.83",
    cost_per_kwh: "31.12",
    is_estimate: false,
    source: "upload",
    regime_ids: ["above_60"],
    tariff_version_ids: ["TEST-V1"],
    ...overrides,
  };
}

export function summary(overrides: Partial<AnalyticsSummary> = {}): AnalyticsSummary {
  return {
    latest_bill: billSummary(),
    previous_bill: billSummary({ id: "bill-1", units_kwh: "105.00" }),
    change_vs_previous: {
      units: "40.00",
      units_pct: "38.1",
      total: "1200.00",
      total_pct: "36.2",
      daily_avg: "1.30",
      daily_avg_pct: "38.0",
    },
    avg_daily_kwh: "4.10",
    avg_cost_per_kwh: "30.50",
    bill_count: 2,
    has_demo_data: false,
    flags: [{ code: "CROSSED_60_REGIME", severity: "info", params: {} }],
    ...overrides,
  };
}

export const documentStatus: DocumentStatus = {
  id: "doc-1",
  filename: "bill.jpg",
  mime_type: "image/jpeg",
  status: "needs_review",
  stage: "done",
  progress_pct: 100,
  error_code: null,
  created_at: "2026-11-29T10:00:00Z",
  bill_id: null,
};

export function extraction(overrides: Partial<Extraction> = {}): Extraction {
  return {
    document_id: "doc-1",
    run_id: "run-1",
    route: "ocr",
    layout_id: "ceb_slip_v1",
    fields: [
      {
        name: "units_kwh",
        value: "145",
        raw_text: "l45",
        confidence: "0.540",
        status: "needs_review",
        page: 1,
        bbox: null,
        user_value: null,
      },
      {
        name: "period_end",
        value: "2026-11-11",
        raw_text: "11/11/2026",
        confidence: "0.970",
        status: "ok",
        page: 1,
        bbox: null,
        user_value: null,
      },
    ],
    checks: [
      {
        rule: "readings_match_units",
        passed: false,
        message: "1345 − 1200 = 145",
        fields: ["units_kwh"],
      },
    ],
    can_confirm: false,
    unresolved: ["units_kwh"],
    ...overrides,
  };
}
