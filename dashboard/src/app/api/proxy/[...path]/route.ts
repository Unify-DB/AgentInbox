import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

import { COOKIE_NAME, apiUrl } from "@/lib/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * Authenticated reverse proxy to the FastAPI `/v1/*` API.
 *
 * Reads the httpOnly `ai_key` cookie and forwards the request with an
 * `Authorization: Bearer` header. The browser only ever talks to this
 * same-origin route — never directly to FastAPI — so the key is never exposed
 * to client JavaScript.
 */
async function forward(request: NextRequest, path: string[]): Promise<Response> {
  // Reject path-traversal segments so a request can't escape the /v1 prefix.
  if (path.some((seg) => seg === ".." || seg.includes("..") || seg.includes("\\"))) {
    return NextResponse.json(
      { error: { type: "invalid_path", message: "Invalid path." } },
      { status: 400 },
    );
  }

  const key = cookies().get(COOKIE_NAME)?.value;
  if (!key) {
    return NextResponse.json(
      { error: { type: "unauthorized", message: "Not authenticated." } },
      { status: 401 },
    );
  }

  const search = request.nextUrl.search;
  const target = apiUrl(`/v1/${path.join("/")}${search}`);

  const headers: Record<string, string> = { Authorization: `Bearer ${key}` };
  const contentType = request.headers.get("content-type");
  if (contentType) headers["Content-Type"] = contentType;

  const method = request.method.toUpperCase();
  const hasBody = method !== "GET" && method !== "HEAD";

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method,
      headers,
      body: hasBody ? await request.text() : undefined,
      cache: "no-store",
    });
  } catch {
    return NextResponse.json(
      { error: { type: "upstream_unreachable", message: "Could not reach the API." } },
      { status: 502 },
    );
  }

  const body = await upstream.text();
  return new NextResponse(body || null, {
    status: upstream.status,
    headers: {
      "Content-Type": upstream.headers.get("content-type") || "application/json",
    },
  });
}

type Ctx = { params: { path: string[] } };

export async function GET(request: NextRequest, { params }: Ctx) {
  return forward(request, params.path);
}
export async function POST(request: NextRequest, { params }: Ctx) {
  return forward(request, params.path);
}
export async function PATCH(request: NextRequest, { params }: Ctx) {
  return forward(request, params.path);
}
export async function DELETE(request: NextRequest, { params }: Ctx) {
  return forward(request, params.path);
}
