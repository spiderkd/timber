import { redirect } from "next/navigation";
import { currentSession } from "@/lib/auth-session";
export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  if (!await currentSession()) redirect("/login");
  return children;
}
