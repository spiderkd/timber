import nodemailer from "nodemailer";

export async function sendAuthEmail(to: string, subject: string, url: string) {
  if (!process.env.AUTH_SMTP_HOST || !process.env.AUTH_MAIL_FROM) throw new Error("Authentication email delivery is not configured.");
  const transporter = nodemailer.createTransport({
    host: process.env.AUTH_SMTP_HOST,
    port: Number(process.env.AUTH_SMTP_PORT || 587),
    secure: process.env.AUTH_SMTP_SECURE === "true",
    requireTLS: process.env.AUTH_SMTP_REQUIRE_TLS === "true",
    auth: process.env.AUTH_SMTP_USER ? { user: process.env.AUTH_SMTP_USER, pass: process.env.AUTH_SMTP_PASSWORD } : undefined,
  });
  await transporter.sendMail({ from: process.env.AUTH_MAIL_FROM, to, subject, text: `${subject}\n\nFollow this link:\n${url}\n\nIf you did not request this, ignore this message.` });
}
