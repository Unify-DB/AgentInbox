/**
 * Server-only helpers for talking to the FastAPI backend.
 *
 * The API key lives exclusively in the httpOnly `ai_key` cookie and is read
 * here on the server; it is never sent to client-side JavaScript.
 */
import "server-only";

export const COOKIE_NAME = "ai_key";

/** Base URL of the internal API (compose service). */
export function apiBaseUrl(): string {
  return process.env.API_INTERNAL_URL || "http://api:8000";
}

/** Build a full `/v1/...` API URL from a path (with or without leading slash). */
export function apiUrl(path: string): string {
  const clean = path.startsWith("/") ? path : `/${path}`;
  return `${apiBaseUrl()}${clean}`;
}
