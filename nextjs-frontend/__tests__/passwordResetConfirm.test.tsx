import { passwordResetConfirm } from "@/components/actions/password-reset-action";
import { auth } from "@/lib/auth";
import { redirect } from "next/navigation";
jest.mock("@/lib/auth", () => ({ auth: { api: { resetPassword: jest.fn() } } }));
jest.mock("next/headers", () => ({ headers: jest.fn().mockResolvedValue(new Headers()), cookies: jest.fn().mockResolvedValue({ delete: jest.fn() }) }));
jest.mock("next/navigation", () => ({ redirect: jest.fn() }));
beforeEach(() => jest.clearAllMocks());
function form(confirm = "new-passphrase") { const data = new FormData(); data.set("resetToken", "one-use-token"); data.set("password", "new-passphrase"); data.set("passwordConfirm", confirm); return data; }
test("resets the password and leaves redirect errors outside the catch", async () => { (auth.api.resetPassword as unknown as jest.Mock).mockResolvedValue({}); (redirect as unknown as jest.Mock).mockImplementationOnce(() => { throw new Error("NEXT_REDIRECT"); }); await expect(passwordResetConfirm(undefined, form())).rejects.toThrow("NEXT_REDIRECT"); expect(auth.api.resetPassword).toHaveBeenCalledWith(expect.objectContaining({ body: { token: "one-use-token", newPassword: "new-passphrase" } })); });
test("rejects password mismatch before consuming the token", async () => { expect(await passwordResetConfirm(undefined, form("different-passphrase"))).toHaveProperty("errors.passwordConfirm"); expect(auth.api.resetPassword).not.toHaveBeenCalled(); });
test("explains expired or spent reset tokens", async () => { (auth.api.resetPassword as unknown as jest.Mock).mockRejectedValue({ body: { code: "INVALID_TOKEN" } }); expect((await passwordResetConfirm(undefined, form()))?.server_error).toContain("invalid or expired"); expect(redirect).not.toHaveBeenCalled(); });
