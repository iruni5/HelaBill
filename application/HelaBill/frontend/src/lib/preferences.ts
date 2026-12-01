/**
 * Per-device conveniences kept in localStorage. Every access is wrapped because storage can
 * be unavailable (private mode, blocked site data); the app must work without it.
 */
const PREFIX = "helabill.";

export function readPref(key: string): string | null {
  try {
    return window.localStorage.getItem(PREFIX + key);
  } catch {
    return null;
  }
}

export function writePref(key: string, value: string | null): void {
  try {
    if (value === null) window.localStorage.removeItem(PREFIX + key);
    else window.localStorage.setItem(PREFIX + key, value);
  } catch {
    // Storage unavailable: the preference simply is not remembered.
  }
}

export function applyReducedEffects(reduced: boolean): void {
  if (reduced) document.documentElement.dataset.effects = "reduced";
  else delete document.documentElement.dataset.effects;
}

export function getReducedEffects(): boolean {
  return readPref("reduceEffects") === "1";
}

export function setReducedEffects(reduced: boolean): void {
  writePref("reduceEffects", reduced ? "1" : null);
  applyReducedEffects(reduced);
}
