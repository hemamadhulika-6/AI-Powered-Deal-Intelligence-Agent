import { NextRequest, NextResponse } from "next/server";

const BACKEND_URL = process.env.BACKEND_INTERNAL_URL || "http://localhost:8000";

export async function GET(req: NextRequest) {
  let access = req.cookies.get("dm_access_token")?.value;
  const refresh = req.cookies.get("dm_refresh_token")?.value;

  if (!access && !refresh) {
    return NextResponse.json({ authenticated: false, user: null }, { status: 200 });
  }

  let upstream = access
    ? await fetch(`${BACKEND_URL}/api/v1/auth/me`, {
        headers: { Authorization: `Bearer ${access}` },
      })
    : null;

  let refreshedTokens: { access_token: string; refresh_token: string; expires_in: number } | null = null;
  if ((!upstream || upstream.status === 401) && refresh) {
    const refRes = await fetch(`${BACKEND_URL}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (refRes.ok) {
      const refData = await refRes.json();
      access = refData.access_token;
      refreshedTokens = refData;
      upstream = await fetch(`${BACKEND_URL}/api/v1/auth/me`, {
        headers: { Authorization: `Bearer ${access}` },
      });
    }
  }

  if (!upstream || !upstream.ok) {
    const res = NextResponse.json({ authenticated: false, user: null }, { status: 200 });
    res.cookies.delete("dm_access_token");
    res.cookies.delete("dm_refresh_token");
    return res;
  }

  const user = await upstream.json();
  const res = NextResponse.json({ authenticated: true, user });
  if (refreshedTokens) {
    res.cookies.set("dm_access_token", refreshedTokens.access_token, {
      httpOnly: true,
      sameSite: "lax",
      path: "/",
      maxAge: refreshedTokens.expires_in || 3600,
    });
    res.cookies.set("dm_refresh_token", refreshedTokens.refresh_token, {
      httpOnly: true,
      sameSite: "lax",
      path: "/",
      maxAge: 60 * 60 * 24 * 7,
    });
  }
  return res;
}
