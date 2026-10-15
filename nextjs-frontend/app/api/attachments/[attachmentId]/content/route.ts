import { backendSessionToken } from "@/lib/auth-session";

export const dynamic = "force-dynamic";

export async function GET(_request: Request, { params }: { params: Promise<{ attachmentId: string }> }) {
  const token = await backendSessionToken();
  if (!token) return new Response("Sign in to view this photo.", { status: 401 });
  const { attachmentId } = await params;
  if (!/^[0-9a-f-]{36}$/i.test(attachmentId)) return new Response("Image not found.", { status: 404 });
  try {
    const base = (process.env.API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");
    const upstream = await fetch(`${base}/api/attachments/${encodeURIComponent(attachmentId)}/content`, {
      headers: { Authorization: `Bearer ${token}` }, cache: "no-store",
    });
    if (!upstream.ok) return new Response("Image unavailable.", { status: upstream.status === 401 ? 401 : 404 });
    return new Response(upstream.body, { headers: {
      "Content-Type": upstream.headers.get("content-type") || "application/octet-stream",
      "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    } });
  } catch { return new Response("Image temporarily unavailable.", { status: 502 }); }
}
