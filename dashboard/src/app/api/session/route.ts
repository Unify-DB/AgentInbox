import { NextResponse } from "next/server";

import { COOKIE_NAME, apiUrl } from "@/lib/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * Validate a pasted API key by calling the backend `/v1/_whoami`, and on
 * success store it in an httpOnly cookie. Local-only: the cookie is NOT marked
 * Secure (plain http on localhost).
 */
export async function POST(request: Request) {
  let apiKey: string | undefined;
  try {
    const body = await request.json();
    apiKey = typeof body?.api_key === "string" ? body.api_key.trim() : undefined;
  } catch {
    /* fall through to validation error */
  }

  if (!apiKey) {
    return NextResponse.json(
      { error: { type: "invalid_request", message: "An API key is required." } },
      { status: 400 },
    );
  }

  let whoami: Response;
  try {
    whoami = await fetch(apiUrl("/v1/_whoami"), {
      headers: { Authorization: `Bearer ${apiKey}` },
      cache: "no-store",
    });
  } catch {
    return NextResponse.json(
      { error: { type: "upstream_unreachable", message: "Could not reach the API." } },
      { status: 502 },
    );
  }

  if (!whoami.ok) {
    return NextResponse.json(
      { error: { type: "unauthorized", message: "That API key was rejected." } },
      { status: 401 },
    );
  }

  const response = NextResponse.json({ ok: true });
  response.cookies.set(COOKIE_NAME, apiKey, {
    httpOnly: true,
    sameSite: "lax",
    secure: false, // LOCAL ONLY — plain http on localhost.
    path: "/",
    maxAge: 60 * 60 * 24 * 30,
  });
  return response;
}
