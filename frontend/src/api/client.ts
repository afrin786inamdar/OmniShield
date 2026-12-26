export type Detection = { id: number; value: string; label: string; score: number; detectors: string[] };
export type Analysis = {
  message_id: string; detections: Detection[]; segments: { text: string; id?: number }[];
  warnings: string[]; redacted: string; placeholders: string[];
};
export type Status = { backend: string; model: string | null; detectors: string[]; unavailable: string[] };
export type SendResult =
  | { mode: "copy_paste"; sanitized: string }
  | { mode: "ollama"; sanitized: string; raw_reply: string; reply: string; unresolved: string[] };
export type Review = { message_id: string; rejected: number[]; added: string[] };

async function call<T>(path: string, body?: unknown, method = "POST"): Promise<T> {
  const raw = body instanceof Blob;
  const res = await fetch(`/api${path}`, {
    method,
    headers: body && !raw ? { "Content-Type": "application/json" } : undefined,
    body: raw ? body : body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail ?? `Request failed (${res.status})`);
  return res.status === 204 ? (undefined as T) : res.json();
}

export const api = {
  status: () => call<Status>("/status", undefined, "GET"),
  newSession: () => call<{ session_id: string }>("/sessions"),
  endSession: (s: string) => call<void>(`/sessions/${s}`, undefined, "DELETE"),
  extract: (file: File) =>
    call<{ text: string; warnings: string[] }>(`/extract?filename=${encodeURIComponent(file.name)}`, file),
  transcribe: (audio: Blob) => call<{ text: string; warnings: string[] }>("/transcribe", audio),
  analyze: (s: string, text: string) => call<Analysis>(`/sessions/${s}/analyze`, { text }),
  preview: (s: string, r: Review) => call<{ redacted: string }>(`/sessions/${s}/preview`, r),
  send: (s: string, r: Review) => call<SendResult>(`/sessions/${s}/send`, r),
  restore: (s: string, response: string) =>
    call<{ reply: string; unresolved: string[] }>(`/sessions/${s}/restore`, { response }),
};
