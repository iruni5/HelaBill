import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./en.json";
import { readPref, writePref } from "@/lib/preferences";
import type { Lang } from "@/lib/format";

export const LANGUAGES: Lang[] = ["en", "si", "ta"];

export function isLang(value: unknown): value is Lang {
  return value === "en" || value === "si" || value === "ta";
}

// English ships in the main bundle; Sinhala and Tamil load on demand (§9 first-load budget).
const loaders: Record<Exclude<Lang, "en">, () => Promise<{ default: Record<string, unknown> }>> = {
  si: () => import("./si.json"),
  ta: () => import("./ta.json"),
};

function initialLanguage(): Lang {
  const saved = readPref("lang");
  if (isLang(saved)) return saved;
  const browser = typeof navigator !== "undefined" ? navigator.language.slice(0, 2) : "en";
  return isLang(browser) ? browser : "en";
}

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en } },
  lng: "en",
  fallbackLng: "en",
  interpolation: { escapeValue: false }, // React already escapes rendered text
  returnNull: false,
});

function syncHtmlLang(lang: string) {
  if (typeof document !== "undefined") document.documentElement.lang = lang;
}

syncHtmlLang(i18n.language);
i18n.on("languageChanged", (lang) => {
  syncHtmlLang(lang);
  writePref("lang", lang);
});

async function ensureLoaded(lang: Lang): Promise<void> {
  if (lang === "en" || i18n.hasResourceBundle(lang, "translation")) return;
  const module = await loaders[lang]();
  i18n.addResourceBundle(lang, "translation", module.default, true, true);
}

/** Load the language's strings if needed, then switch. Use this instead of i18n.changeLanguage. */
export async function setLanguage(lang: Lang): Promise<void> {
  await ensureLoaded(lang);
  await i18n.changeLanguage(lang);
}

const startLang = initialLanguage();
if (startLang !== "en") void setLanguage(startLang);

export function currentLang(): Lang {
  return isLang(i18n.language) ? i18n.language : "en";
}

export default i18n;
