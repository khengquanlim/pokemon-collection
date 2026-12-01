# Cardfolio Pokémon TCG Collection Tracker

Cardfolio is a minimal, mobile-first tracker for a two-person shared physical Pokémon TCG collection. It searches real language-specific printings, displays verified artwork relationships, and tracks Wishlist, Ordered (pending arrival), and Owned cards in Cloudflare D1.

## Local development

Use Node.js 22.12 or newer and Python 3.10 or newer.

```sh
npm install
npm run build
npm run migrate:local
```

For local API tests, run the migrations and start the full Workers app with `npm run dev:worker`. Wrangler serves Vite `dist/` assets and routes `/api/*` to the native Worker. The Vite-only `npm run dev` command is for static UI work and does not run the API or D1.

## Catalogue

`python scripts/ingest_catalogue.py` uses CardCorpus API v1 as the single source of truth, validates card indexes against native set records, and emits a packed global search index, lazy per-set physical variant files, image IDs, native painting relationships, migration files and a manifest in `public/catalogue/`. The current generated manifest records 82,368 cards: 25,320 EN, 28,464 JP, 15,112 ZH-TW and 13,472 ZH-CN. It includes 81,117 language-specific image IDs and 1,232 cards in 762 supported-catalogue exclusivity groups. Run `python scripts/ingest_catalogue.py --refresh` to fetch the latest source data, and `python scripts/audit_images.py` to probe representative live AVIF URLs. CardCorpus's compiled metadata is CC BY 4.0; card images remain copyrighted by their owners and are linked remotely from the documented CardCorpus image host. See [data-source audit and coverage](docs/DATA_SOURCES.md).

The frontend uses the generated files (not a sample dataset), caches catalogue partitions and last-seen ownership in IndexedDB, and fetches shared ownership from the authenticated API. Catalogue detail files load by expansion when a card is opened.

## Tests and checks

```sh
npm run build
npm run worker:check
npx playwright install chromium
npm run test:browser
python -m unittest discover -s tests -v
npm run migrate:local
npm run dev:worker
python scripts/test_local_api.py
```

The API check expects `npm run dev:worker` to be serving on `http://127.0.0.1:8787`. See [deployment](docs/DEPLOYMENT.md), [maintenance](docs/MAINTENANCE.md), [schema](docs/CATALOG_SCHEMA.md), and the [implementation checklist](docs/IMPLEMENTATION_PLAN.md).

## Production setup

Production deployment uses Cloudflare Workers Builds with Static Assets. No remote Worker deployment was performed for this migration. Exact setup steps are documented in [DEPLOYMENT.md](docs/DEPLOYMENT.md).
