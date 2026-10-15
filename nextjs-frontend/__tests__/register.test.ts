import { register } from "@/components/actions/register-action";
import { auth } from "@/lib/auth";
import { redirect } from "next/navigation";
jest.mock("@/lib/auth", () => ({ auth: { api: { signUpEmail: jest.fn() } } }));
jest.mock("next/headers", () => ({ headers: jest.fn().mockResolvedValue(new Headers()) }));
jest.mock("next/navigation", () => ({ redirect: jest.fn() }));
beforeEach(() => jest.clearAllMocks());
function form(password = "long-passphrase") { const data = new FormData(); data.set("email", "Writer@Example.com"); data.set("password", password); return data; }
test("creates a normalized Better Auth account and returns to login", async () => { (auth.api.signUpEmail as unknown as jest.Mock).mockResolvedValue({}); await register(undefined, form()); expect(auth.api.signUpEmail).toHaveBeenCalledWith(expect.objectContaining({ body: { email: "writer@example.com", name: "writer", password: "long-passphrase", callbackURL: "/dashboard" } })); expect(redirect).toHaveBeenCalledWith("/login?registered=1"); });
test("rejects short passwords before signup", async () => { expect(await register(undefined, form("short"))).toHaveProperty("errors.password"); expect(auth.api.signUpEmail).not.toHaveBeenCalled(); });
test("handles duplicate accounts with a recovery suggestion", async () => { (auth.api.signUpEmail as unknown as jest.Mock).mockRejectedValue({ body: { code: "USER_ALREADY_EXISTS" } }); expect((await register(undefined, form()))?.server_error).toContain("resetting your password"); expect(redirect).not.toHaveBeenCalled(); });
