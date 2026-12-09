import { backendSessionToken } from "@/lib/auth-session";

export const dynamic = "force-dynamic";

export async function POST(request: Request, { params }: { params: Promise<{ entryId: string }> }) {
  // Cookie-authenticated mutations require same-origin requests.
  const origin = request.headers.get("origin");
  const expectedOrigin = new URL(
    process.env.BETTER_AUTH_URL || process.env.APP_URL || process.env.SITE_URL || request.url
  ).origin;
  if (!origin || origin !== expectedOrigin) return Response.json({ detail: "Invalid request origin." }, { status: 403 });
  const token = await backendSessionToken();
  if (!token) return Response.json({ detail: "Sign in to upload an image." }, { status: 401 });
  const { entryId } = await params;
  if (!/^[0-9a-f-]{36}$/i.test(entryId)) return Response.json({ detail: "Entry not found." }, { status: 404 });
  const contentType = request.headers.get("content-type") || "";
  if (!contentType.startsWith("multipart/form-data;")) return Response.json({ detail: "Choose an image file." }, { status: 415 });
  const limit = 11 * 1024 * 1024;
  if (Number(request.headers.get("content-length")) > limit) return Response.json({ detail: "Choose an image up to 10 MB." }, { status: 413 });
  try {
    // Bound actual bytes even when Content-Length is absent or incorrect.
    const reader = request.body?.getReader();
    if (!reader) return Response.json({ detail: "Choose an image file." }, { status: 422 });
    const chunks: Uint8Array[] = [];
    let size = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > limit) { await reader.cancel(); return Response.json({ detail: "Choose an image up to 10 MB." }, { status: 413 }); }
      chunks.push(value);
    }
    const body = new Uint8Array(size);
    let offset = 0;
    for (const chunk of chunks) { body.set(chunk, offset); offset += chunk.byteLength; }
    const base = (process.env.API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");
    const upstream = await fetch(`${base}/api/entries/${entryId}/images`, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": contentType }, body, cache: "no-store", signal: AbortSignal.timeout(110000) });
    return new Response(upstream.body, { status: upstream.status, headers: { "Content-Type": "application/json", "Cache-Control": "private, no-store" } });
  } catch { return Response.json({ detail: "Image upload temporarily unavailable. Retry the upload." }, { status: 502 }); }
}
