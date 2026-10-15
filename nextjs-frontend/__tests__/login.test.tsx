import { login } from "@/components/actions/login-action";
import { auth } from "@/lib/auth";
import { redirect } from "next/navigation";
import { cookies } from "next/headers";
jest.mock("@/lib/auth", () => ({ auth: { api: { signInEmail: jest.fn() } } }));
jest.mock("next/headers", () => ({ headers: jest.fn().mockResolvedValue(new Headers()), cookies: jest.fn().mockResolvedValue({ delete: jest.fn() }) }));
jest.mock("next/navigation", () => ({ redirect: jest.fn() }));
beforeEach(() => jest.clearAllMocks());
function form(email = "Writer@Example.com") { const data = new FormData(); data.set("username", email); data.set("password", "test-password"); return data; }
test("signs in through Better Auth and removes the legacy cookie", async () => {
  (auth.api.signInEmail as unknown as jest.Mock).mockResolvedValue({});
  await login(undefined, form());
  expect(auth.api.signInEmail).toHaveBeenCalledWith(expect.objectContaining({ body: { email: "writer@example.com", password: "test-password" } }));
  expect((await cookies()).delete).toHaveBeenCalledWith("accessToken");
  expect(redirect).toHaveBeenCalledWith("/dashboard");
});
test("rejects malformed email without calling authentication", async () => { expect(await login(undefined, form("invalid"))).toHaveProperty("errors.username"); expect(auth.api.signInEmail).not.toHaveBeenCalled(); });
test("returns a useful credential failure without logging passwords", async () => { (auth.api.signInEmail as unknown as jest.Mock).mockRejectedValue({ body: { code: "INVALID_EMAIL_OR_PASSWORD" } }); expect(await login(undefined, form())).toEqual({ server_error: "Email or password is incorrect." }); expect(redirect).not.toHaveBeenCalled(); });
