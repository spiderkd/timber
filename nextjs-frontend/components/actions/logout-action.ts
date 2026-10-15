"use server";
import { headers, cookies } from "next/headers";
import { redirect } from "next/navigation";
import { auth } from "@/lib/auth";
export async function logout() {
  try { await auth.api.signOut({ headers: await headers() }); (await cookies()).delete("accessToken"); }
  catch { return { message: "Could not sign out. Please try again." }; }
  redirect("/login");
}
