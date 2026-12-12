// The visitor's name and email. Asked once before the tool opens and remembered on this device,
// so the server can save who made each video.
export interface Creator {
  name: string;
  email: string;
}

const STORAGE_KEY = "doodlify-creator";

export const cleanName = (name: string) => name.split(/\s+/).filter(Boolean).join(" ").slice(0, 80);

// Same simple check as the server: something@something.something, no spaces.
export const isEmail = (email: string) => email.length <= 254 && /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email);

export function loadCreator(): Creator | null {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null");
    if (saved && cleanName(saved.name ?? "") && isEmail(saved.email ?? "")) {
      return { name: cleanName(saved.name), email: saved.email };
    }
  } catch {
    /* nothing saved, or storage blocked */
  }
  return null;
}

export function saveCreator(me: Creator) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(me));
  } catch {
    /* storage blocked: they will be asked again next visit */
  }
}

export function forgetCreator() {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* storage blocked */
  }
}
