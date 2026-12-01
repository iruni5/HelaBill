import { describe, expect, it } from "vitest";
import {
  addDaysIso,
  daysBetween,
  decimalSign,
  formatDate,
  formatKwh,
  formatLKR,
  formatMoneyNumber,
  formatPercent,
  formatPeriod,
  formatUnitsNumber,
  fractionToPercent,
  parseDecimal,
  roundDecimal,
} from "@/lib/format";

const MINUS = "−";

describe("roundDecimal (string arithmetic, half away from zero)", () => {
  it.each([
    ["2.675", 2, "2.68"], // 2.675 as a float rounds to 2.67 — strings must not
    ["1.005", 2, "1.01"],
    ["0.005", 2, "0.01"],
    ["10", 2, "10.00"],
    ["-2.5", 0, "-3"],
    ["-0.004", 2, "0.00"],
    ["999.995", 2, "1000.00"],
    ["123456789012345678.125", 2, "123456789012345678.13"],
  ])("rounds %s to %i dp → %s", (value, dp, expected) => {
    expect(roundDecimal(value, dp)).toBe(expected);
  });

  it("rejects non-decimal input", () => {
    expect(() => roundDecimal("1e3", 2)).toThrow();
    expect(parseDecimal("abc")).toBeNull();
  });
});

describe("formatLKR", () => {
  it("groups thousands and keeps 2 decimals", () => {
    expect(formatLKR("4512.37")).toBe("Rs 4,512.37");
    expect(formatLKR("1234567.5")).toBe("Rs 1,234,567.50");
    expect(formatLKR("0")).toBe("Rs 0.00");
  });

  it("formats negatives with a typographic minus", () => {
    expect(formatLKR("-312")).toBe(`${MINUS}Rs 312.00`);
  });

  it("adds a plus sign only when asked", () => {
    expect(formatLKR("50", { signed: true })).toBe("+Rs 50.00");
    expect(formatLKR("0.00", { signed: true })).toBe("Rs 0.00");
  });

  it("rounds half-up for display", () => {
    expect(formatLKR("10.005")).toBe("Rs 10.01");
  });

  it("uses the language's currency label but Western digits", () => {
    expect(formatLKR("1500", { lang: "si" })).toBe("රු. 1,500.00");
    expect(formatLKR("1500", { lang: "ta" })).toBe("ரூ. 1,500.00");
  });

  it("shows a dash for missing values", () => {
    expect(formatLKR(null)).toBe("—");
    expect(formatMoneyNumber(undefined)).toBe("—");
    expect(formatLKR("not money")).toBe("—");
  });
});

describe("units and percentages", () => {
  it("trims trailing zeros for kWh", () => {
    expect(formatKwh("145.00")).toBe("145 kWh");
    expect(formatUnitsNumber("145.50")).toBe("145.5");
    expect(formatUnitsNumber("1200")).toBe("1,200");
    expect(formatKwh("12", true)).toBe("+12 kWh");
    expect(formatKwh(null)).toBe("—");
  });

  it("formats percentages to at most 1 decimal", () => {
    expect(formatPercent("38.0")).toBe("38%");
    expect(formatPercent("38.04", true)).toBe("+38%");
    expect(formatPercent("-12.46", true)).toBe(`${MINUS}12.5%`);
  });

  it("converts fractions to percent without floats", () => {
    expect(fractionToPercent("0.025")).toBe("2.5");
    expect(fractionToPercent("0.950")).toBe("95");
    expect(fractionToPercent("1")).toBe("100");
  });

  it("reports the sign of a decimal string", () => {
    expect(decimalSign("-0.01")).toBe(-1);
    expect(decimalSign("0.00")).toBe(0);
    expect(decimalSign("5")).toBe(1);
  });
});

describe("dates", () => {
  it("formats calendar dates in English without timezone drift", () => {
    expect(formatDate("2026-11-11", "en")).toBe("11 Nov 2026");
    expect(formatDate("2026-01-01", "en")).toBe("1 Jan 2026");
  });

  it.each(["si", "ta"] as const)("formats %s dates with Western digits", (lang) => {
    const text = formatDate("2026-11-11", lang);
    expect(text).toContain("2026");
    expect(text).toContain("11");
    expect(text).not.toMatch(/[෦-෯௦-௯]/); // no Sinhala/Tamil digits
  });

  it("formats a billing period, omitting the repeated year", () => {
    expect(formatPeriod("2026-10-12", "2026-11-11", "en")).toBe("12 Oct – 11 Nov 2026");
    expect(formatPeriod("2025-12-17", "2026-01-16", "en")).toBe("17 Dec 2025 – 16 Jan 2026");
  });

  it("does date arithmetic on ISO strings", () => {
    expect(daysBetween("2026-10-12", "2026-11-11")).toBe(30);
    expect(daysBetween("2028-02-01", "2028-03-01")).toBe(29);
    expect(addDaysIso("2026-01-31", 1)).toBe("2026-02-01");
    expect(formatDate(null)).toBe("—");
  });
});
