// Talks to the FastAPI backend. VITE_API_URL is the backend address (for example your Render URL).
// Left empty in development, where Vite forwards /api to localhost:8000.
import type { Creator } from "./creator";

const API = (import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");

export type Style =
  | "crayon"
  | "paint"
  | "star"
  | "rings"
  | "spirals"
  | "sticker"
  | "ribbon"
  | "eyes"
  | "aura";
export type Motion = "push" | "orbit" | "sway";

export interface Job {
  id: string;
  status: "queued" | "running" | "done" | "error";
  progress: number;
  message: string;
  ahead?: number;
  result_url?: string;
  download_url?: string;
}


async function readError(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
  } catch {
    /* not JSON */
  }
  return `The server said no (error ${res.status}). Please try again.`;
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API}${path}`, init);
  } catch {
    throw new Error("Can't reach the Doodlify server. Check your internet, or wait a minute: the server may be waking up.");
  }
  if (!res.ok) throw new Error(await readError(res));
  return res.json() as Promise<T>;
}

export interface Options {
  max_upload_mb: number;
  max_video_seconds: number;
  styles?: string[]; // missing on an older server, which only has crayon and paint
}

// Also wakes a sleeping server up early.
export const getOptions = () => call<Options>("/api/options");

export function createJob(file: File, style: Style, motion: Motion, me: Creator): Promise<Job> {
  const form = new FormData();
  form.append("file", file);
  form.append("name", me.name);
  form.append("email", me.email);
  form.append("style", style);
  form.append("motion", motion);
  form.append("crowd", String(style === "paint"));
  return call<Job>("/api/jobs", { method: "POST", body: form });
}

export const getJob = (id: string) => call<Job>(`/api/jobs/${encodeURIComponent(id)}`);

export const absolute = (path: string) => `${API}${path}`;

// ---------- hidden /email page ----------

export interface CreatorRow {
  time: string;
  name: string;
  email: string;
  style: string;
  motion: string;
  photo?: string | null; // file name of the saved photo (older records have none)
}

// Who made videos, newest first. Needs the admin key (the server's ADMIN_KEY).
export async function getCreators(key: string): Promise<CreatorRow[]> {
  let res: Response;
  try {
    res = await fetch(`${API}/api/admin/creators`, { headers: { "X-Admin-Key": key }, cache: "no-store" });
  } catch {
    throw new Error("Can't reach the Doodlify server. Check your internet, or wait a minute and try again.");
  }
  if (res.status === 401) throw new Error("Wrong admin key.");
  if (res.status === 404) {
    throw new Error("The list is turned off: the server has no ADMIN_KEY, or it is running an old version. Run setup.sh on the server.");
  }
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()).creators as CreatorRow[];
}

// One saved photo, as a temporary in-page address (images can't send the admin key by themselves).
export async function getPhoto(key: string, name: string): Promise<string> {
  const res = await fetch(`${API}/api/admin/photos/${encodeURIComponent(name)}`, {
    headers: { "X-Admin-Key": key },
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`Photo not found (error ${res.status}).`);
  return URL.createObjectURL(await res.blob());
}
