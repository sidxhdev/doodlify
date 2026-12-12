// Talks to the FastAPI backend. VITE_API_URL is the backend address (for example your Render URL).
// Left empty in development, where Vite forwards /api to localhost:8000.
const API = (import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");

export type Style = "crayon" | "paint";
export type Motion = "push" | "orbit" | "sway";

export interface Job {
  id: string;
  status: "queued" | "running" | "done" | "error";
  progress: number;
  message: string;
  kind: "photo" | "video";
  ahead?: number;
  result_url?: string;
  download_url?: string;
}

export interface Options {
  max_upload_mb: number;
  max_video_seconds: number;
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

export const getOptions = () => call<Options>("/api/options");

export function createJob(file: File, style: Style, motion: Motion): Promise<Job> {
  const form = new FormData();
  form.append("file", file);
  form.append("style", style);
  form.append("motion", motion);
  form.append("crowd", String(style === "paint"));
  return call<Job>("/api/jobs", { method: "POST", body: form });
}

export const getJob = (id: string) => call<Job>(`/api/jobs/${encodeURIComponent(id)}`);

export const absolute = (path: string) => `${API}${path}`;
