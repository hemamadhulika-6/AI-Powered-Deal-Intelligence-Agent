import { NextRequest, NextResponse } from "next/server";

const BACKEND_URL = process.env.BACKEND_INTERNAL_URL || "http://localhost:8000";

async function proxyRequest(req: NextRequest, context: { params: { path: string[] } }) {
  const path = context.params.path.join("/");
  const search = req.nextUrl.search || "";
  const targetUrl = `${BACKEND_URL}/api/v1/${path}${search}`;

  const access = req.cookies.get("dm_access_token")?.value;
  const headers = new Headers();
  if (access) {
    headers.set("Authorization", `Bearer ${access}`);
  }
  const ct = req.headers.get("content-type");
  if (ct) {
    headers.set("Content-Type", ct);
  }

  const hasBody = !["GET", "HEAD"].includes(req.method);
  const bodyBuf = hasBody ? await req.arrayBuffer() : undefined;

  const upstream = await fetch(targetUrl, {
    method: req.method,
    headers,
    body: bodyBuf,
  });

  const respHeaders = new Headers();
  const upCt = upstream.headers.get("content-type");
  if (upCt) respHeaders.set("Content-Type", upCt);
  const disp = upstream.headers.get("content-disposition");
  if (disp) respHeaders.set("Content-Disposition", disp);

  const data = await upstream.arrayBuffer();
  return new NextResponse(data, {
    status: upstream.status,
    headers: respHeaders,
  });
}

export const GET = proxyRequest;
export const POST = proxyRequest;
export const PUT = proxyRequest;
export const PATCH = proxyRequest;
export const DELETE = proxyRequest;
