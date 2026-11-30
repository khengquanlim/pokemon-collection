# Cloudflare Workers deployment

Cardfolio serves the Vite `dist/` directory through Workers Static Assets and routes `/api` and `/api/*` to the native TypeScript Worker. The tracked `wrangler.toml` contains a local-only D1 placeholder; `scripts/configure_worker.mjs` replaces it with the existing production UUID from `D1_DATABASE_ID` during a production build. No database was created and no account was reprovisioned during this migration. Keep the D1 UUID, API tokens and runtime secrets in Cloudflare/GitHub secret settings, not source control.

The configuration is intended to stay within Cloudflare's free allowances. Static asset requests are free; Worker requests and D1 use remain subject to current free-tier quotas. No paid plan is required for the expected two-person collection, but usage over free limits may incur charges.

## Local development and checks

Use Node.js 22.12 or newer, Python 3.10+, and npm:

```sh
npm ci
npm run build
npm run migrate:local
npm run dev:worker
```

Wrangler serves at `http://127.0.0.1:8787` by default. Local D1 is separate from production; do not use `--remote` for ordinary development or tests. `npm run test:browser` builds the frontend and launches `wrangler dev` for browser tests. The API integration test expects the Worker to be running locally and creates then removes disposable local records:

```sh
python -m unittest discover -s tests -v
npm run worker:check
npm run test:browser
python scripts/test_local_api.py
```

## Existing production database

The Worker config binds `DB` to the existing D1 database named `pokemon-collection`. Do not run `d1 create` and do not run the provisioning script: the production database and both user accounts already exist. Set the existing UUID as `D1_DATABASE_ID` in Workers Builds → Settings → Builds → Build variables and secrets, mark it secret, and confirm Wrangler is authenticated to the account that owns that database. `npm run build` injects the UUID into the ignored-in-CI config before the deploy step. For a local manual deployment, set it only in the current shell:

```sh
# PowerShell
$env:D1_DATABASE_ID = "<existing D1 UUID>"
npm ci
npm run build
npx wrangler login
npx wrangler d1 migrations list pokemon-collection --remote
```

The existing migrations remain under `migrations/`. Only if the list shows pending migrations, apply those same migrations to the existing database:

```sh
npx wrangler d1 migrations apply pokemon-collection --remote
```

This migration has not been run remotely. If pending migrations are reported, apply those existing migrations before cutover. Confirm the D1 `DB` binding points to the existing database before serving production traffic. After a manual deployment, clear the shell variable and restore the local placeholder so the production UUID is not staged:

```powershell
npx wrangler deploy
Remove-Item Env:D1_DATABASE_ID
node scripts/configure_worker.mjs --restore
```

## First deployment and Workers Builds

The Worker name, entry point, Static Assets directory, SPA fallback, API routing, D1 binding and compatibility date are in `wrangler.toml`. From a clone of the repository, the manual first-deployment commands are:

```powershell
$env:D1_DATABASE_ID = "<existing D1 UUID>"
npm ci
npm run build
npx wrangler login
npx wrangler deploy
Remove-Item Env:D1_DATABASE_ID
node scripts/configure_worker.mjs --restore
```

This publishes a Worker at its `workers.dev` address. The command was not run remotely as part of this migration.

For Git-based production deployment, connect the existing GitHub repository as a **Workers Builds** project (not a Pages project) and set:

- Worker/project name: `pokemon-collection`
- Production branch: `main`
- Build command: `npm run build`
- Deploy command: `npx wrangler deploy`
- Root directory: repository root
- Node.js: `22.12.0` or newer
- Preview builds: optional; use a separate preview D1 database before enabling collection writes in previews
- Build secret: `D1_DATABASE_ID` set to the UUID of the already existing production D1 database

Workers Builds can create and manage its deployment token. If configuring an external GitHub Actions deploy instead, use a Cloudflare API token with the minimum Workers deployment permissions and store it as a GitHub Actions secret, never in the repository. The catalogue workflow uses a Workers Builds deploy hook after it commits changed catalogue files. Create the hook under the Worker’s **Settings → Builds → Deploy Hooks**, select `main`, then add its URL as the GitHub Actions secret `CLOUDFLARE_WORKER_DEPLOY_HOOK`. The Workers Build must have the `D1_DATABASE_ID` secret configured or its fresh-checkout build cannot bind the existing database.

The GitHub sync workflow also requires repository Actions write access so its workflow token can commit catalogue output. Optional Settings-triggered catalogue synchronization uses runtime Worker settings: set `GITHUB_OWNER` and `GITHUB_REPO` as Worker variables and `GITHUB_TOKEN` as a Worker secret. The token needs permission to dispatch the repository workflow. These values are not needed for automatic scheduled synchronization.

## Production cutover checklist

1. Deploy the Worker and verify `/`, a nested SPA route, `/catalogue/manifest.json`, `/api/health`, and authenticated login against the existing D1 accounts.
2. Verify collection GET and a reversible status update, then confirm the same record from the other account/device.
3. Configure the Workers Build deploy hook and GitHub secret; run the catalogue workflow manually and confirm its successful Worker build.
4. If the existing site has a custom domain, attach it to the Worker only after the Worker and D1 checks pass. Avoid deleting or modifying the existing Pages project until the Worker serves production successfully.
5. Once the Worker is confirmed, disable automatic Pages production deployments and retire the old Pages project if desired.

Static asset security/cache headers are in `public/_headers` and are copied into `dist/`. API JSON responses set `no-store` and security headers in the Worker. Login cookies remain `Secure`, `HttpOnly`, `SameSite=Strict` with the existing expiry. The service worker and web app manifest remain static assets under `public/`.

## Repair authentication hashes for Workers

Cloudflare Workers currently rejects Web Crypto PBKDF2 requests above 100,000 iterations. Cardfolio now provisions and verifies `PBKDF2-HMAC-SHA-256` at exactly 100,000 iterations, with a cryptographically random 16-byte salt and 32-byte derived key. A legacy 310,000-iteration hash is rejected as an ordinary failed login (HTTP 401), not allowed to throw HTTP 500. Reset affected existing accounts once using the script below. It updates only `users.password_hash` and deletes those users' active sessions so they must sign in again; it does not delete accounts, collection memberships, or ownership rows.

Run these commands in PowerShell from the repository root. First authenticate, copy the existing `pokemon-collection` UUID from `d1 list`, and inject it into the local Wrangler config. Confirm the preflight query returns exactly `kqlim` and `ctyx`. The script securely prompts for each new password twice (minimum 8 characters) and writes only salted hashes to an ignored SQL file:

```powershell
npx wrangler login
npx wrangler d1 list
$env:D1_DATABASE_ID = "<existing pokemon-collection D1 UUID>"
node scripts/configure_worker.mjs
npx wrangler d1 execute pokemon-collection --remote --command="SELECT username FROM users WHERE username COLLATE NOCASE IN ('kqlim','ctyx') ORDER BY username;"
python scripts/reset_user_passwords.py
npx wrangler d1 execute pokemon-collection --remote --file=reset-passwords.sql
Remove-Item .\reset-passwords.sql
Remove-Item Env:D1_DATABASE_ID
node scripts/configure_worker.mjs --restore
```

The reset script does not create users and must not be replaced with the initial-account provisioning script. Verify both users can log in after the update. Do not commit or share `reset-passwords.sql`; it contains password hashes.
