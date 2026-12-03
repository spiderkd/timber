import { existsSync } from "node:fs";
if (existsSync(".env.local")) process.loadEnvFile(".env.local");
else if (existsSync(".env")) process.loadEnvFile(".env");
if (process.env.DIRECT_DATABASE_URL) {
  process.env.AUTH_DATABASE_URL = process.env.DIRECT_DATABASE_URL;
}

async function main() {
  const { auth, authPool } = await import("../lib/auth");
  const { getMigrations } = await import("better-auth/db/migration");
  const migration = await getMigrations(auth.options);
  await migration.runMigrations();
  const client = await authPool.connect();
  try {
    await client.query("BEGIN");
    await client.query("SELECT pg_advisory_xact_lock(20261016)");
    const duplicates = await client.query('SELECT 1 FROM "user" GROUP BY lower(email) HAVING count(*) > 1 LIMIT 1');
    if (duplicates.rowCount) throw new Error("Resolve case-insensitive duplicate legacy emails before migrating authentication.");
    const imported = await client.query(`INSERT INTO auth_user (id, name, email, "emailVerified", "createdAt", "updatedAt")
      SELECT id::text, split_part(email, '@', 1), lower(email), is_verified, now(), now() FROM "user" WHERE hashed_password LIKE '$argon2%'
      ON CONFLICT (id) DO NOTHING`);
    const conflicts = await client.query('SELECT 1 FROM auth_user a JOIN "user" u ON lower(u.email)=a.email WHERE a.id<>u.id::text LIMIT 1');
    if (conflicts.rowCount) throw new Error("An auth account already uses a legacy email with a different ID. Migration stopped; do not merge journal owners automatically.");
    const credentials = await client.query(`INSERT INTO auth_account (id, "accountId", "providerId", "userId", password, "createdAt", "updatedAt")
      SELECT 'legacy-' || u.id::text, u.id::text, 'credential', u.id::text, u.hashed_password, now(), now() FROM "user" u
      WHERE u.hashed_password LIKE '$argon2%' AND NOT EXISTS (SELECT 1 FROM auth_account a WHERE a."userId"=u.id::text AND a."providerId"='credential')`);
    await client.query("COMMIT");
    console.log(JSON.stringify({ authSchemaReady: true, usersImported: imported.rowCount, credentialsImported: credentials.rowCount, journalOwnerIdsPreserved: true }));
  } catch (error) { await client.query("ROLLBACK"); throw error; }
  finally { client.release(); await authPool.end(); }
}
main().catch(() => { console.error("Authentication migration failed. Existing journal tables were not replaced. Check configuration and account ID conflicts."); process.exitCode = 1; });
