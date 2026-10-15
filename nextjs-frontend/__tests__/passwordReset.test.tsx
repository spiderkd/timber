import { passwordReset } from "@/components/actions/password-reset-action";
import { auth } from "@/lib/auth";
jest.mock("@/lib/auth", () => ({ auth: { api: { requestPasswordReset: jest.fn() } } }));
jest.mock("next/headers", () => ({ headers: jest.fn().mockResolvedValue(new Headers()), cookies: jest.fn() }));
jest.mock("next/navigation", () => ({ redirect: jest.fn() }));
beforeEach(() => jest.clearAllMocks());
function form(email = "writer@example.com") { const data = new FormData(); data.set("email", email); return data; }
test("uses a generic recovery response and the correct reset destination", async () => { (auth.api.requestPasswordReset as unknown as jest.Mock).mockResolvedValue({}); expect((await passwordReset(undefined, form())).message).toContain("If an account exists"); expect(auth.api.requestPasswordReset).toHaveBeenCalledWith(expect.objectContaining({ body: { email: "writer@example.com", redirectTo: "/password-recovery/confirm" } })); });
test("validates email before requesting recovery", async () => { expect((await passwordReset(undefined, form("bad"))).server_error).toContain("valid email"); expect(auth.api.requestPasswordReset).not.toHaveBeenCalled(); });
test("reports rate limiting", async () => { (auth.api.requestPasswordReset as unknown as jest.Mock).mockRejectedValue({ statusCode: 429 }); expect((await passwordReset(undefined, form())).server_error).toContain("wait a minute"); });
