export function authError(error: unknown, fallback: string) {
  const code = (error as { body?: { code?: string }; statusCode?: number })?.body?.code;
  if (code === "INVALID_EMAIL_OR_PASSWORD") return "Email or password is incorrect.";
  if (code === "USER_ALREADY_EXISTS" || code === "USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL") return "Unable to create this account. Try signing in or resetting your password.";
  if (code === "INVALID_TOKEN" || code === "TOKEN_EXPIRED") return "This link is invalid or expired. Request a new password reset link.";
  if ((error as { statusCode?: number })?.statusCode === 429) return "Too many attempts. Please wait a minute and try again.";
  return fallback;
}
