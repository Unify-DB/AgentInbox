/**
 * Client-side fetch helpers. All requests go through the same-origin Next.js
 * proxy (`/api/proxy/...`), which attaches the Bearer key server-side. The
 * browser never sees the API key nor calls FastAPI directly.
 */

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function parseError(res: Response): Promise<never> {
  let message = `Request failed (${res.status})`;
  try {
    const body = await res.json();
    message = body?.error?.message || body?.message || message;
  } catch {
    /* non-JSON error body */
  }
  throw new ApiError(message, res.status);
}

/** SWR fetcher: GET `/api/proxy/<path>` and return parsed JSON. */
export async function fetcher<T = unknown>(path: string): Promise<T> {
  const res = await fetch(`/api/proxy/${path}`, { credentials: "same-origin" });
  if (!res.ok) await parseError(res);
  return res.json() as Promise<T>;
}

/** POST JSON through the proxy. */
export async function apiPost<T = unknown>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api/proxy/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) await parseError(res);
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

/** DELETE through the proxy. */
export async function apiDelete(path: string): Promise<void> {
  const res = await fetch(`/api/proxy/${path}`, {
    method: "DELETE",
    credentials: "same-origin",
  });
  if (!res.ok && res.status !== 204) await parseError(res);
}
