"use server";
import { headers, cookies } from "next/headers";
import { redirect } from "next/navigation";
import { auth } from "@/lib/auth";
import { authError } from "@/lib/auth-errors";
import { passwordResetConfirmSchema } from "@/lib/definitions";

export async function passwordReset(_previous: unknown, formData: FormData) {
  const email = String(formData.get("email") || "").trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return { server_error: "Enter a valid email address." };
  try { await auth.api.requestPasswordReset({ body: { email, redirectTo: "/password-recovery/confirm" }, headers: await headers() }); }
  catch (error) { return { server_error: authError(error, "Could not send the recovery email. Please try again shortly.") }; }
  return { message: "If an account exists for this email, a password reset link has been sent. Check your inbox and spam folder." };
}

export async function passwordResetConfirm(_previous: unknown, formData: FormData) {
  const fields = passwordResetConfirmSchema.safeParse({ token: formData.get("resetToken"), password: formData.get("password"), passwordConfirm: formData.get("passwordConfirm") });
  if (!fields.success) return { errors: fields.error.flatten().fieldErrors };
  try {
    await auth.api.resetPassword({ body: { token: fields.data.token, newPassword: fields.data.password }, headers: await headers() });
    (await cookies()).delete("accessToken");
  } catch (error) { return { server_error: authError(error, "This reset link could not be used. Request a new link and try again.") }; }
  // Next redirects throw intentionally; keep this outside the error handler.
  redirect("/login?reset=1");
}
