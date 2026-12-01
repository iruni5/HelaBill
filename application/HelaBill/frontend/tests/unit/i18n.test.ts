import { describe, expect, it } from "vitest";
import en from "@/i18n/en.json";
import si from "@/i18n/si.json";
import ta from "@/i18n/ta.json";

type Tree = { [key: string]: string | Tree };

function keys(tree: Tree, prefix = ""): string[] {
  return Object.entries(tree).flatMap(([key, value]) => {
    if (key === "_meta") return [];
    const path = prefix ? `${prefix}.${key}` : key;
    return typeof value === "string" ? [path] : keys(value, path);
  });
}

function placeholders(text: string): string[] {
  return [...text.matchAll(/\{\{(\w+)\}\}|<(\/?\w+)>/g)].map((m) => m[0]).sort();
}

function lookup(tree: Tree, path: string): string {
  return path
    .split(".")
    .reduce<string | Tree>((node, part) => (node as Tree)[part] as string | Tree, tree) as string;
}

const enKeys = keys(en as Tree).sort();

describe("translations", () => {
  it.each([
    ["si", si],
    ["ta", ta],
  ])("%s has exactly the same keys as en", (_name, file) => {
    expect(keys(file as Tree).sort()).toEqual(enKeys);
  });

  it.each([
    ["si", si],
    ["ta", ta],
  ])("%s keeps every {{placeholder}} and tag from en", (_name, file) => {
    for (const key of enKeys) {
      expect(placeholders(lookup(file as Tree, key)), key).toEqual(
        placeholders(lookup(en as Tree, key)),
      );
    }
  });

  it("marks the machine-drafted files for native review", () => {
    expect(si._meta.status).toBe("TODO-review");
    expect(ta._meta.status).toBe("TODO-review");
  });

  it("has no empty strings", () => {
    for (const file of [en, si, ta]) {
      for (const key of enKeys) expect(lookup(file as Tree, key).trim(), key).not.toBe("");
    }
  });
});
