"use server";
import { headers, cookies } from "next/headers";
import { redirect } from "next/navigation";
import { auth } from "@/lib/auth";
import { authError } from "@/lib/auth-errors";
import { loginSchema } from "@/lib/definitions";

export async function login(_previous: unknown, formData: FormData) {
  const fields = loginSchema.safeParse({ username: formData.get("username"), password: formData.get("password") });
  if (!fields.success) return { errors: fields.error.flatten().fieldErrors };
  try {
    await auth.api.signInEmail({ body: { email: fields.data.username.trim().toLowerCase(), password: fields.data.password }, headers: await headers() });
    (await cookies()).delete("accessToken");
  } catch (error) { return { server_error: authError(error, "Could not sign in. Check your email and password, then try again.") }; }
  redirect("/dashboard");
}
