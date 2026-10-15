import "server-only";
import { headers } from "next/headers";
import { auth } from "./auth";

export async function currentSession() {
  return auth.api.getSession({ headers: await headers() });
}

// This opaque token stays on the server. FastAPI checks the same session row
// on every request, so logout and password reset revoke API access immediately.
export async function backendSessionToken() {
  const session = await currentSession();
  return session ? `ba_${session.session.token}` : undefined;
}
