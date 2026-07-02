import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { COOKIE_NAME, apiUrl } from "@/lib/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * Server-Sent-Events proxy. Opens a streaming fetch to the backend
 * `/v1/events` with the Bearer key attached server-side, and pipes the body
 * straight back to the browser. The browser consumes this same-origin route
 * with a normal `EventSource` (which cannot set an Authorization header).
 */
export async function GET() {
  const key = cookies().get(COOKIE_NAME)?.value;
  if (!key) {
    return NextResponse.json(
      { error: { type: "unauthorized", message: "Not authenticated." } },
      { status: 401 },
    );
  }

  let upstream: Response;
  try {
    upstream = await fetch(apiUrl("/v1/events"), {
      headers: { Authorization: `Bearer ${key}`, Accept: "text/event-stream" },
      cache: "no-store",
    });
  } catch {
    return NextResponse.json(
      { error: { type: "upstream_unreachable", message: "Could not reach the API." } },
      { status: 502 },
    );
  }

  if (!upstream.ok || !upstream.body) {
    return NextResponse.json(
      { error: { type: "upstream_error", message: "Event stream unavailable." } },
      { status: 502 },
    );
  }

  return new Response(upstream.body, {
    status: 200,
    headers: {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
      "X-Accel-Buffering": "no",
    },
  });
}
