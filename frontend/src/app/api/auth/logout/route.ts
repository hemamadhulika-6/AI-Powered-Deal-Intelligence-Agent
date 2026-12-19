import { NextRequest, NextResponse } from "next/server";

const BACKEND_URL = process.env.BACKEND_INTERNAL_URL || "http://localhost:8000";

export async function POST(req: NextRequest) {
  const token = req.cookies.get("dm_access_token")?.value;
  if (token) {
    await fetch(`${BACKEND_URL}/api/v1/auth/logout`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    }).catch(() => {});
  }
  const res = NextResponse.json({ status: "logged_out" });
  res.cookies.delete("dm_access_token");
  res.cookies.delete("dm_refresh_token");
  return res;
}
