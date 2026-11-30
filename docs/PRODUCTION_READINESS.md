# Production readiness handoff

## Current catalogue release

CardCorpus API v1 is now the single source of truth. The generated catalogue includes 82,254 physical printings across EN (25,320), JP (28,350), ZH-TW (15,112) and ZH-CN (13,472). Card-level image IDs are present for 81,004 records. 40 representative remote images and the four Eevee equivalents returned valid AVIF responses. Native painting metadata covers 19,345 cross-language artwork groups and 78,716 cards. All 82,254 cards have source physical variant records (EN 44,989 variants; JP 37,811; ZH-TW 16,086; ZH-CN 21,438). Individual search shards remain below 3.2 MB and variant metadata loads in lazy per-set files.

The prior catalogue transitioned 32,084 old IDs into CardCorpus IDs. A further 13,300 source IDs could not be uniquely mapped and are listed in the generated unresolved-ID file. The client migration does not remove unresolved rows or overwrite destination collisions. Production migration remains pending until an authenticated user syncs after deployment and its collision count is reviewed.

## Local verification

- Python catalogue tests: 8 passed against the generated CardCorpus records.
- TypeScript and Vite production build: passed.
- Pages Functions TypeScript check: passed.
- Playwright desktop and mobile tests: 2 passed, including exact 243/SM-P ordering, verified related printings, actual language-specific image URLs, ownership indicator, rarity/language filters and mobile layout.
- Local Pages Functions/D1 integration: passed two-user auth and sharing, protected collection/custom-card/remap routes, collection CRUD/status/quantity/import, CardCorpus sync with ownership present, safe legacy remap, collision preservation and custom-card CRUD.
- Clean-checkout CardCorpus sync: passed with no copied `.cache` directory; all four complete language catalogs and retained migration metadata generated from CardCorpus's public API.
- Image sample audit: 10/10 valid AVIF responses per language; targeted Eevee images 4/4 valid.

## External setup still required

No production Cloudflare account credentials or GitHub remote are present in this workspace. Create/bind the free-tier D1 database, set its UUID, apply remote migrations, provision the two real accounts, configure Pages Git integration and add the `CLOUDFLARE_PAGES_DEPLOY_HOOK` GitHub secret for workflow-triggered deployments. Then perform HTTPS login, cross-device ownership sync and first legacy migration smoke tests. Card image assets remain copyrighted by their owners; the app uses CardCorpus's documented remote image endpoint without mirroring them.
