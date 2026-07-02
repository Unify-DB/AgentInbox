import { NextRequest, NextResponse } from "next/server";

const COOKIE_NAME = "ai_key";

/**
 * Gate the app behind the session cookie. Unauthenticated visitors are sent to
 * /login. The login page and the session route handler are always allowed so
 * the user can actually sign in. Static assets are excluded via the matcher.
 */
export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  const isPublic =
    pathname === "/login" ||
    pathname.startsWith("/api/session") ||
    pathname.startsWith("/api/logout");

  const hasSession = Boolean(request.cookies.get(COOKIE_NAME)?.value);

  if (!hasSession && !isPublic) {
    const loginUrl = new URL("/login", request.url);
    return NextResponse.redirect(loginUrl);
  }

  // Already signed in but visiting /login → send to the dashboard.
  if (hasSession && pathname === "/login") {
    return NextResponse.redirect(new URL("/", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
