# Production readiness handoff

## Current catalogue release

CardCorpus API v1 is now the single source of truth. The generated catalogue includes 82,368 physical printings across EN (25,320), JP (28,464), ZH-TW (15,112) and ZH-CN (13,472). Card-level image IDs are present for 81,117 records. 40 representative remote images and the four Eevee equivalents returned valid AVIF responses. Native painting metadata covers 19,345 cross-language artwork groups and 78,716 cards. All 82,368 cards have source physical variant records (EN 44,989 variants; JP 37,925; ZH-TW 16,086; ZH-CN 21,438). The packed global search index is 25,924,023 bytes across 12 shards and variant metadata loads in lazy per-set files. The current supported-catalogue exclusivity pass classifies 1,232 cards in 762 artwork groups.

The prior catalogue transitioned 32,084 old IDs into CardCorpus IDs. A further 13,300 source IDs could not be uniquely mapped and are listed in the generated unresolved-ID file. The client migration does not remove unresolved rows or overwrite destination collisions. Production migration remains pending until an authenticated user syncs after deployment and its collision count is reviewed.

## Local verification

- Python catalogue tests: 8 passed against the generated CardCorpus records.
- TypeScript and Vite production build: passed.
- Workers TypeScript check and Vite production build: passed.
- Playwright suite: 5 passed, including exact 243/SM-P ordering, verified related printings, image loading, ownership, filters, Settings, modal behavior, and overflow/layout checks at 360, 390, 430, 768, 1280, 1440 and 1920 pixels. Tests now use `wrangler dev` and Workers Static Assets.
- Local Workers/D1 integration: authentication, sharing, protected routes, collection CRUD/status/quantity/import, safe legacy remap, collision preservation and custom-card CRUD passed before the live catalogue-refresh step. The full script remains pending separation of live catalogue synchronization from routine API tests.
- Clean-checkout CardCorpus sync: passed with no copied `.cache` directory; all four complete language catalogs and retained migration metadata generated from CardCorpus's public API.
- Image sample audit: 10/10 valid AVIF responses per language; targeted Eevee images 4/4 valid.

## External setup still required

No remote Worker deployment was performed. The existing production D1 database UUID and binding are retained; database creation and account provisioning are not required. The account owner must verify the `DB` binding points to the existing `pokemon-collection` database, connect Workers Builds to GitHub with branch `main`, build command `npm run build` and deploy command `npx wrangler deploy`, set the `CLOUDFLARE_WORKER_DEPLOY_HOOK` GitHub secret, and perform HTTPS login, cross-device collection, PWA and first legacy migration smoke tests. Card image assets remain copyrighted by their owners; the app uses CardCorpus's documented remote image endpoint without mirroring them.
