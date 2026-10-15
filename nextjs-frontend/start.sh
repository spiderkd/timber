#!/bin/bash
set -e

# Additive, repeatable auth schema/account migration; existing journal IDs stay intact.
pnpm exec tsx scripts/auth-migrate.ts
pnpm run dev &
node watcher.js &
wait -n
