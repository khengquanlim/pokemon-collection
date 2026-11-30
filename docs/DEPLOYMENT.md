# Cloudflare Pages deployment

The app uses Pages static assets plus Pages Functions and D1. It is configured for Cloudflare's free offerings and does not need a paid worker, custom domain, or other paid service. Free-plan limits apply and may change; the project has not been deployed because this workspace has no Cloudflare credentials or account-specific D1 ID.

## Prerequisites

- Node.js 22.12+, Python 3.10+, npm, and Wrangler 4.
- A Cloudflare account with Pages and D1 enabled.
- A GitHub repository containing this project. Connect it to Pages for automatic builds from the default branch.
- GitHub Actions enabled for scheduled/manual catalogue sync.

## Create and configure D1

Run from the repository root:

```sh
npm install
npx wrangler login
npx wrangler d1 create pokemon-collection
```

Copy the returned database UUID into `database_id` in `wrangler.toml`. Commit that non-secret ID, or set it in the Pages project's D1 binding configuration. Keep the binding name exactly `DB` and migrations directory `migrations`.

Apply schema:

```sh
npx wrangler d1 migrations apply pokemon-collection --remote
```

In Cloudflare Pages, create a project from the GitHub repository and use:

- Build command: `npm run build`
- Build output directory: `dist`
- Root directory: repository root
- Node version: `22.12.0` or newer (set `NODE_VERSION=22.12.0` in build environment if needed)
- D1 binding: variable name `DB`, select `pokemon-collection`
- Compatibility date: configured in `wrangler.toml`

Run production setup after the remote migration:

```sh
python scripts/provision_users.py
npx wrangler d1 execute pokemon-collection --remote --file=provision-users.sql
```

Provisioning prompts for two unique usernames and private passwords of at least 8 characters, writes PBKDF2 password hashes and a shared collection SQL file, and never writes plaintext passwords. Delete `provision-users.sql` after applying; it contains password hashes. Repeat provisioning only to create a new collection, not to rotate a password.

## Environment variables and secrets

Pages Functions need the D1 `DB` binding. No application secret is required for login/session signing: sessions are random bearer tokens stored only as hashes in D1 and carried in secure cookies.

Optional settings for the in-app manual catalogue-sync request are Pages Function secrets/variables:

- `GITHUB_TOKEN`: fine-grained token with Actions: write on the repository.
- `GITHUB_OWNER`: GitHub organization or username.
- `GITHUB_REPO`: repository name.

If these are absent, collection and catalogue browsing still work; the manual sync endpoint reports that dispatch is not configured. The GitHub scheduled and workflow-dispatch sync does not need these settings.

GitHub Actions needs no secret to retrieve CardCorpus's public API or commit updates with its workflow token. Enable Actions write access for workflow tokens in repository settings. GitHub does not start normal push-triggered workflows or Pages builds for commits made with its built-in `GITHUB_TOKEN`, so create a Cloudflare Pages Deploy Hook for the production branch and save its URL as the GitHub Actions secret `CLOUDFLARE_PAGES_DEPLOY_HOOK`. The sync workflow calls it only after a changed catalogue is committed. Without that secret, catalogue refresh succeeds in GitHub but the published site stays on its current catalogue until another Pages deployment.

## Exact local commands

```sh
npm install
python scripts/ingest_catalogue.py
npm run build
npm run migrate:local
npm run dev:cf
```

`npm run dev:cf` runs the built Pages app and configured local D1. For a deployed update, `git push` to the connected branch starts a Pages build. To request a catalogue update manually, run the Catalogue sync workflow in GitHub Actions, or use Settings after configuring its optional dispatch secrets.

## Zero-cost intent and actual status

The design uses static Pages assets, Pages Functions, and D1 within their free offerings. The generated catalogue is split into files comfortably below Cloudflare Pages' documented 25 MiB single-file limit. Confirm current account quotas before large usage; free allowances and provider rules can change. No cost guarantee is made for traffic or usage beyond the free plan.

This repository is deployment-configured, not deployed. A Cloudflare account, database UUID, Pages project binding, remote migration, two production accounts, and a successful production smoke test remain external setup steps.
