import { NextResponse } from "next/server";

import { COOKIE_NAME } from "@/lib/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/** Clear the session cookie. */
export async function POST() {
  const response = NextResponse.json({ ok: true });
  response.cookies.set(COOKIE_NAME, "", { httpOnly: true, path: "/", maxAge: 0 });
  return response;
}
