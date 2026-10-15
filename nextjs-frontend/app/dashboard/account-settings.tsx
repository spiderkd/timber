"use client";

import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import * as api from "./notebook-actions";
import { logout } from "@/components/actions/logout-action";
import { GoogleSignIn } from "@/components/google-sign-in";

export function AccountSettings({ goal, onGoal, atmosphere, onAtmosphere, close }: { goal: number; onGoal: (goal: number) => void; atmosphere: boolean; onAtmosphere: () => void; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [email, setEmail] = useState("");
  const [accountLoading, setAccountLoading] = useState(true);
  const [dailyGoal, setDailyGoal] = useState(goal);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    dialog.current?.showModal();
    let active = true;
    void api.loadAccount().then(result => { if (active) { if (result.ok) setEmail(result.data.email); else setError(result.message); setAccountLoading(false); } });
    return () => { active = false; };
  }, []);
  async function saveGoal() {
    setBusy(true); setError(""); setMessage("");
    try { const result = await api.updateGoal(dailyGoal); if (result.ok) { onGoal(result.data.daily_goal ?? dailyGoal); setMessage("Daily writing goal saved."); } else setError(result.message); }
    finally { setBusy(false); }
  }
  async function saveEmail() {
    setBusy(true); setError(""); setMessage("");
    try { const result = await api.updateAccountEmail(email.trim()); if (result.ok) { setEmail(result.data.email); setMessage("Check the new email address for a verification link. Your email changes after verification."); } else setError(result.message); }
    finally { setBusy(false); }
  }
  return <dialog ref={dialog} className="account-settings" aria-labelledby="account-settings-title" onCancel={close} onClose={close}>
    <header><h2 id="account-settings-title">Account & settings</h2><button type="button" aria-label="Close settings" onClick={close}><X size={18} /></button></header>
    <p className="settings-intro">Your account, writing routine, and a little atmosphere.</p>
    {error && <p role="alert">{error}</p>}{message && <p role="status">{message}</p>}
    <section><h3>Writing goal</h3><p>Set your daily target here. Your notebook shows progress without editing controls.</p><form onSubmit={event => { event.preventDefault(); void saveGoal(); }}><label>Daily word goal<input name="dailyGoal" type="number" min={1} max={100000} required value={dailyGoal} disabled={busy} onChange={event => setDailyGoal(Number(event.target.value))} /></label><button disabled={busy || dailyGoal === goal}>Save goal</button></form></section>
    <section><h3>Account</h3><form onSubmit={event => { event.preventDefault(); void saveEmail(); }}><label>Email address<input type="email" autoComplete="email" required value={email} disabled={busy || accountLoading} onChange={event => setEmail(event.target.value)} /></label><button disabled={busy || accountLoading || !email}>Update email</button></form><a href="/password-recovery">Reset password</a><p>A password reset link is sent through your configured email service.</p></section>
    <section><h3>Google account</h3><p>Connect Google while signed in to keep using this same notebook account.</p><GoogleSignIn link /></section>
    <section><h3>Appearance</h3><button type="button" aria-pressed={atmosphere} onClick={onAtmosphere}>Firelight {atmosphere ? "On" : "Off"}</button></section>
    <footer><button disabled={busy} type="button" onClick={async () => { setBusy(true); const result = await logout(); if (result) { setError("Could not sign out. Please try again."); setBusy(false); } }}>Sign out</button><button type="button" onClick={close}>Done</button></footer>
  </dialog>;
}
