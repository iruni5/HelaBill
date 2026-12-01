import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
// Self-hosted fonts (§8): Inter for Latin, Noto Sans Sinhala / Tamil; font-display: swap.
import "@fontsource/inter/latin-300.css";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-500.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/noto-sans-sinhala/sinhala-400.css";
import "@fontsource/noto-sans-sinhala/sinhala-600.css";
import "@fontsource/noto-sans-tamil/tamil-400.css";
import "@fontsource/noto-sans-tamil/tamil-600.css";
import "./index.css";
import "./i18n";
import { installTranslateGuard } from "./lib/translate-guard";
import { applyReducedEffects, getReducedEffects } from "./lib/preferences";
import { App } from "./app/App";

installTranslateGuard();
applyReducedEffects(getReducedEffects());

const root = document.getElementById("root");
if (!root) throw new Error("Missing #root element");

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
