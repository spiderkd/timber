import { createHash } from "node:crypto";
import nodemailer from "nodemailer";
import { Resend } from "resend";

const MAX_RESEND_ATTEMPTS = 3;

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function buildAuthEmailHtml(subject: string, url: string): string {
  const safeSubject = escapeHtml(subject);
  const safeUrl = escapeHtml(url);
  return [
    `<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 560px; margin: 0 auto; padding: 24px; color: #1c1917;">`,
    `<h2 style="margin: 0 0 12px; font-size: 20px;">${safeSubject}</h2>`,
    `<p style="margin: 0 0 20px; line-height: 1.5;">Use the button below to continue with Hearth &amp; Timber:</p>`,
    `<p style="margin: 0 0 24px;"><a href="${safeUrl}" style="display: inline-block; padding: 10px 18px; background: #1c1917; color: #ffffff; text-decoration: none; border-radius: 6px; font-weight: 600;">Continue</a></p>`,
    `<p style="margin: 0 0 8px; font-size: 13px; color: #57534e;">Or open this link in your browser:<br /><a href="${safeUrl}" style="color: #57534e; word-break: break-all;">${safeUrl}</a></p>`,
    `<p style="margin: 16px 0 0; font-size: 12px; color: #78716c;">If you did not request this email, you can safely ignore it.</p>`,
    `</div>`,
  ].join("");
}

function retryDelayMs(attempt: number, headers: Record<string, string> | null): number {
  const retryAfterRaw = headers?.["retry-after"] ?? headers?.["Retry-After"];
  if (retryAfterRaw) {
    const seconds = Number(retryAfterRaw);
    if (Number.isFinite(seconds) && seconds > 0) {
      return Math.min(seconds * 1000, 10_000);
    }
  }
  return 500 * 2 ** (attempt - 1);
}

async function sleep(ms: number): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, ms));
}

async function sendWithResend(apiKey: string, to: string, subject: string, url: string): Promise<void> {
  const resend = new Resend(apiKey);
  const from = process.env.AUTH_MAIL_FROM || "Hearth & Timber <onboarding@resend.dev>";
  const idempotencyKey = `auth-email/${createHash("sha256").update(`${to}\n${subject}\n${url}`).digest("hex").slice(0, 32)}`;
  const payload = {
    from,
    to: [to],
    subject,
    html: buildAuthEmailHtml(subject, url),
    text: `${subject}\n\nFollow this link:\n${url}\n\nIf you did not request this, ignore this message.`,
  };

  for (let attempt = 1; attempt <= MAX_RESEND_ATTEMPTS; attempt += 1) {
    try {
      const { data, error, headers } = await resend.emails.send(payload, { idempotencyKey });
      if (!error) {
        console.info("Resend email sent:", data?.id);
        return;
      }

      const status = error.statusCode;
      const shouldRetry = status === 429 || status === null || status >= 500;
      if (!shouldRetry || attempt === MAX_RESEND_ATTEMPTS) {
        throw new Error(`Resend error (${status ?? "unknown"} ${error.name}): ${error.message}`);
      }
      await sleep(retryDelayMs(attempt, headers));
    } catch (err) {
      if (attempt === MAX_RESEND_ATTEMPTS || (err instanceof Error && err.message.startsWith("Resend error ("))) {
        throw err;
      }
      await sleep(retryDelayMs(attempt, null));
    }
  }
}

export async function sendAuthEmail(to: string, subject: string, url: string) {
  const resendApiKey = process.env.RESEND_API_KEY?.trim();
  if (resendApiKey) {
    await sendWithResend(resendApiKey, to, subject, url);
    return;
  }

  if (!process.env.AUTH_SMTP_HOST || !process.env.AUTH_MAIL_FROM) {
    throw new Error("Authentication email delivery is not configured.");
  }
  const transporter = nodemailer.createTransport({
    host: process.env.AUTH_SMTP_HOST,
    port: Number(process.env.AUTH_SMTP_PORT || 587),
    secure: process.env.AUTH_SMTP_SECURE === "true",
    requireTLS: process.env.AUTH_SMTP_REQUIRE_TLS === "true",
    auth: process.env.AUTH_SMTP_USER ? { user: process.env.AUTH_SMTP_USER, pass: process.env.AUTH_SMTP_PASSWORD } : undefined,
  });
  await transporter.sendMail({
    from: process.env.AUTH_MAIL_FROM,
    to,
    subject,
    text: `${subject}\n\nFollow this link:\n${url}\n\nIf you did not request this, ignore this message.`,
  });
}
