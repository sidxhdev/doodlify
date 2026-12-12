// Public visitor counter, shown at the bottom of the page.
// Uses Abacus (https://abacus.jasoncameron.dev), a free counter service, so no backend is needed.
// Each browser is counted once: later visits only read the number.

const COUNTER_URL = "https://abacus.jasoncameron.dev";
const NAMESPACE = "doodlify-sidxh";
const KEY = "visitors";
const SEEN = "doodlify-counted";

function seenBefore(): boolean {
  try {
    return localStorage.getItem(SEEN) === "1";
  } catch {
    return true; // storage blocked (private mode): only read, never count
  }
}

function markSeen(): void {
  try {
    localStorage.setItem(SEEN, "1");
  } catch {
    /* storage blocked */
  }
}

async function fetchCount(): Promise<number | null> {
  const first = !seenBefore();
  try {
    const res = await fetch(`${COUNTER_URL}/${first ? "hit" : "get"}/${NAMESPACE}/${KEY}`);
    if (!res.ok) return null;
    const body = await res.json();
    if (first) markSeen();
    return typeof body.value === "number" ? body.value : null;
  } catch {
    return null; // counter service down: just don't show the number
  }
}

// One request per page load, even if React mounts the component twice (StrictMode in development).
let pending: Promise<number | null> | null = null;
export function visitorCount(): Promise<number | null> {
  pending ??= fetchCount();
  return pending;
}
