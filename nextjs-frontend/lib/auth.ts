import { betterAuth } from "better-auth";
import { nextCookies } from "better-auth/next-js";
import { hashPassword, verifyPassword } from "better-auth/crypto";
import { APIError } from "better-auth/api";
import { verify as verifyArgon2 } from "@node-rs/argon2";
import { Pool } from "pg";
import { sendAuthEmail } from "./auth-email";

const isBuildPhase = process.env.NEXT_PHASE === "phase-production-build";
const connectionString =
  process.env.AUTH_DATABASE_URL ||
  process.env.DATABASE_URL ||
  (isBuildPhase ? "postgresql://build:build@localhost:5432/build" : "");
const authSecret =
  process.env.BETTER_AUTH_SECRET ||
  process.env.AUTH_SECRET ||
  (isBuildPhase ? "build-phase-placeholder-secret-not-used-at-runtime" : "");
const authBaseURL =
  process.env.BETTER_AUTH_URL ||
  process.env.APP_URL ||
  process.env.SITE_URL ||
  (isBuildPhase ? "http://localhost:3000" : "");

if (!connectionString || !authSecret || !authBaseURL) {
  throw new Error("Set AUTH_DATABASE_URL (or DATABASE_URL), BETTER_AUTH_SECRET, and BETTER_AUTH_URL before starting authentication.");
}
const globalAuth = globalThis as typeof globalThis & { journalAuthPool?: Pool };
export const authPool =
  globalAuth.journalAuthPool ??
  new Pool({
    connectionString,
    max: 10,
    connectionTimeoutMillis: 10000,
    idleTimeoutMillis: 30000,
  });
if (process.env.NODE_ENV !== "production") globalAuth.journalAuthPool = authPool;
export const googleConfigured = Boolean(process.env.GOOGLE_CLIENT_ID && process.env.GOOGLE_CLIENT_SECRET);

export const auth = betterAuth({
  appName: "Hearth & Timber",
  baseURL: authBaseURL,
  secret: authSecret,
  database: authPool,
  trustedOrigins: [authBaseURL],
  advanced: { database: { generateId: () => crypto.randomUUID() } },
  user: { modelName: "auth_user", changeEmail: { enabled: true } },
  session: { modelName: "auth_session", expiresIn: 60 * 60 * 24 * 7, updateAge: 60 * 60 * 24, cookieCache: { enabled: false } },
  account: { modelName: "auth_account", accountLinking: { enabled: true, disableImplicitLinking: true, allowDifferentEmails: false }, encryptOAuthTokens: true },
  verification: { modelName: "auth_verification" },
  emailAndPassword: {
    enabled: true,
    autoSignIn: false,
    minPasswordLength: 8,
    maxPasswordLength: 128,
    revokeSessionsOnPasswordReset: true,
    password: {
      hash: hashPassword,
      verify: async ({ hash, password }) => {
        try { return hash.startsWith("$argon2") ? await verifyArgon2(hash, password) : await verifyPassword({ hash, password }); }
        catch { return false; }
      },
    },
    sendResetPassword: async ({ user, url }) => { await sendAuthEmail(user.email, "Reset your Hearth & Timber password", url); },
  },
  emailVerification: {
    sendOnSignUp: true,
    sendOnSignIn: false,
    sendVerificationEmail: async ({ user, url }) => { await sendAuthEmail(user.email, "Verify your Hearth & Timber email", url); },
  },
  socialProviders: googleConfigured ? { google: { clientId: process.env.GOOGLE_CLIENT_ID!, clientSecret: process.env.GOOGLE_CLIENT_SECRET! } } : {},
  rateLimit: { enabled: true, storage: "database", modelName: "auth_rate_limit", window: 60, max: 60, customRules: { "/sign-in/email": { window: 60, max: 10 }, "/request-password-reset": { window: 60, max: 3 } } },
  databaseHooks: {
    user: {
      create: { after: async user => {
        await authPool.query('INSERT INTO "user" (id, email, hashed_password, is_active, is_verified, is_superuser, preferences) VALUES ($1::uuid, $2, $3, true, $4, false, $5::json) ON CONFLICT (id) DO NOTHING', [user.id, user.email, `managed-by-better-auth:${crypto.randomUUID()}`, user.emailVerified, "{}"]);
      } },
      update: { after: async user => {
        await authPool.query('UPDATE "user" SET email=$2, is_verified=$3 WHERE id=$1::uuid', [user.id, user.email, user.emailVerified]);
      } },
    },
    session: { create: { before: async session => {
      const result = await authPool.query('SELECT is_active FROM "user" WHERE id = $1::uuid', [session.userId]);
      if (result.rows[0]?.is_active === false) throw new APIError("FORBIDDEN", { message: "This account is inactive." });
    } } },
  },
  plugins: [nextCookies()],
});
