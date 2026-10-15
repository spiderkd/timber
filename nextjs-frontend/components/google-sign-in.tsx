"use client";
import { useEffect, useState } from "react";
import { authClient } from "@/lib/auth-client";

export function GoogleSignIn({ link = false }: { link?: boolean }) {
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    void fetch("/api/auth-config").then(response => response.json()).then(config => { if (active) setReady(config.google === true); }).catch(() => {});
    if (link) void authClient.listAccounts().then(result => { if (active) setConnected(result.data?.some(account => account.providerId === "google") || false); });
    return () => { active = false; };
  }, [link]);
  async function start() {
    setBusy(true); setError("");
    try {
      const result = link ? await authClient.linkSocial({ provider: "google", callbackURL: "/dashboard" }) : await authClient.signIn.social({ provider: "google", callbackURL: "/dashboard", errorCallbackURL: "/login?error=oauth" });
      if (result.error) { setError("Google sign-in could not start. Please try again."); setBusy(false); }
    } catch { setError("Could not connect to Google. Please try again."); setBusy(false); }
  }
  return <div className="google-auth"><button type="button" className="google-auth-button" disabled={!ready || busy || connected} onClick={() => void start()}>{busy ? "Opening Google…" : connected ? "Google connected" : link ? "Connect Google" : "Continue with Google"}</button>{!ready && <small>Google sign-in is not available yet.</small>}{error && <p role="alert">{error}</p>}</div>;
}
