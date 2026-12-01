import { describe, expect, it } from "vitest";
import i18n from "@/i18n";
import { blockLabel, warningText } from "@/components/calculation/labels";
import { checkUsage, usagePayload } from "@/components/forms/usageSchema";
import type { UsageValues } from "@/components/forms/usageSchema";
import { dailyChangePct, plotNumber } from "@/lib/chartData";
import { checkFile, scaledSize } from "@/lib/image";
import { pollInterval } from "@/features/review/hooks";
import { activeTab } from "@/app/shell/nav";
import { renderMarkdown } from "@/lib/markdown";

const t = i18n.getFixedT("en");

describe("calculation labels", () => {
  it("names blocks the way tariff tables print them", () => {
    expect(blockLabel(t, "block.0_30")).toBe("0–30 kWh");
    expect(blockLabel(t, "block.30_60")).toBe("31–60 kWh");
    expect(blockLabel(t, "block.180_plus")).toBe("Above 180 kWh");
  });

  it("explains warning codes including per-policy ones", () => {
    expect(warningText(t, "LEVIES_UNVERIFIED")).toMatch(/SSCL/);
    expect(warningText(t, "POLICY_UNVERIFIED.period_scaling")).toContain("scaling blocks");
    expect(warningText(t, "NEW_CODE")).toBe("NEW_CODE");
  });
});

const base: UsageValues = {
  mode: "units",
  periodStart: "2026-10-12",
  periodEnd: "2026-11-11",
  units: "145",
  prevReading: "",
  currReading: "",
  meterDigits: "",
};

function issues(values: UsageValues) {
  const found: Record<string, string> = {};
  checkUsage(values, (path, message) => (found[path] = message));
  return found;
}

describe("usage validation", () => {
  it("accepts a valid units entry and builds the payload with strings", () => {
    expect(issues(base)).toEqual({});
    expect(usagePayload(base)).toEqual({
      period_start: "2026-10-12",
      period_end: "2026-11-11",
      units_kwh: "145",
    });
  });

  it("rejects bad dates and periods over 120 days", () => {
    expect(issues({ ...base, periodEnd: "2026-10-12" }).periodEnd).toBe(
      "billForm.validation.dateOrder",
    );
    expect(issues({ ...base, periodEnd: "2027-03-01" }).periodEnd).toBe(
      "billForm.validation.maxDays",
    );
    expect(issues({ ...base, periodStart: "" }).periodStart).toBe("billForm.validation.required");
  });

  it("rejects units with more than 2 decimals or letters", () => {
    expect(issues({ ...base, units: "12.345" }).units).toBe("billForm.validation.unitsInvalid");
    expect(issues({ ...base, units: "abc" }).units).toBe("billForm.validation.unitsInvalid");
  });

  it("requires a roll-over hint when the current reading is lower", () => {
    const readings = {
      ...base,
      mode: "readings" as const,
      prevReading: "99950",
      currReading: "30",
    };
    expect(issues(readings).currReading).toBe("billForm.validation.readingsOrder");
    expect(issues({ ...readings, meterDigits: "5" })).toEqual({});
    expect(usagePayload({ ...readings, meterDigits: "5" })).toMatchObject({
      prev_reading: 99950,
      curr_reading: 30,
      meter_digits: 5,
    });
  });
});

describe("helpers", () => {
  it("computes daily change % with integer arithmetic", () => {
    expect(dailyChangePct("4.00", "5.52")).toBe("38.0");
    expect(dailyChangePct("5", "4")).toBe("-20.0");
    expect(dailyChangePct("0", "4")).toBeNull();
    expect(plotNumber("145.50")).toBe(145.5);
  });

  it("checks files before upload", () => {
    expect(checkFile(new File(["x"], "bill.pdf", { type: "application/pdf" }))).toBeNull();
    expect(checkFile(new File(["x"], "bill.exe", { type: "application/octet-stream" }))).toBe(
      "UNSUPPORTED_TYPE",
    );
    expect(checkFile(new File([], "empty.png", { type: "image/png" }))).toBe("EMPTY_FILE");
    const big = new File([new Uint8Array(10 * 1024 * 1024 + 1)], "big.jpg", { type: "image/jpeg" });
    expect(checkFile(big)).toBe("FILE_TOO_LARGE");
    expect(scaledSize(4800, 3600)).toEqual({ width: 2400, height: 1800 });
    expect(scaledSize(1000, 800)).toEqual({ width: 1000, height: 800 });
  });

  it("backs off document polling", () => {
    expect(pollInterval(0)).toBe(2000);
    expect(pollInterval(5)).toBe(3000);
    expect(pollInterval(100)).toBe(10_000);
  });

  it("maps paths to bottom-bar tabs", () => {
    expect(activeTab("/bills/123")).toBe("/bills");
    expect(activeTab("/documents/9")).toBe("/upload");
    expect(activeTab("/analytics")).toBe("/more");
    expect(activeTab("/dashboard")).toBe("/dashboard");
  });

  it("sanitises assistant markdown", () => {
    const html = renderMarkdown('**Hi** <script>alert(1)</script> [c1] <img src=x onerror="x()">');
    expect(html).toContain("<strong>Hi</strong>");
    expect(html).toContain('<sup class="cite">c1</sup>');
    expect(html).not.toContain("<script");
    expect(html).not.toContain("<img");
  });
});
