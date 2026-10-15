"use server";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { auth } from "@/lib/auth";
import { authError } from "@/lib/auth-errors";
import { registerSchema } from "@/lib/definitions";

export async function register(_previous: unknown, formData: FormData) {
  const fields = registerSchema.safeParse({ email: formData.get("email"), password: formData.get("password") });
  if (!fields.success) return { errors: fields.error.flatten().fieldErrors };
  const email = fields.data.email.trim().toLowerCase();
  try { await auth.api.signUpEmail({ body: { email, password: fields.data.password, name: email.split("@")[0], callbackURL: "/dashboard" }, headers: await headers() }); }
  catch (error) { return { server_error: authError(error, "Could not create your account. Try signing in or resetting your password.") }; }
  redirect("/login?registered=1");
}
