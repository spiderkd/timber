"use client";
import { useEffect, useState } from "react";
export function AuthNotice() {
  const [message, setMessage] = useState("");
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.has("registered")) setMessage("Account created. You can sign in now; check your email for a verification link.");
    else if (params.has("reset")) setMessage("Password updated. Sign in with your new password.");
    else if (params.has("error")) setMessage("Google sign-in could not finish. If you already have an account, sign in with your password, then connect Google in Settings.");
  }, []);
  return message ? <p className="auth-notice" role="status">{message}</p> : null;
}
