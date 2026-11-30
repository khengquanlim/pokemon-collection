# Cardfolio Pokémon TCG Collection Tracker

Cardfolio is a minimal, mobile-first tracker for a two-person shared physical Pokémon TCG collection. It searches real language-specific printings, displays verified artwork relationships, and tracks Wishlist, Ordered (pending arrival), and Owned cards in Cloudflare D1.

## Local development

Use Node.js 22.12 or newer and Python 3.10 or newer.

```sh
npm install
npm run build
npm run migrate:local
```

Provision local test users with `python scripts/provision_users.py` (then run the printed local D1 command). Start the Pages app with `npm run dev:cf`. The Vite-only `npm run dev` command does not run Pages Functions or D1, so use it only for static UI work.

## Catalogue

`python scripts/ingest_catalogue.py` uses CardCorpus API v1 as the single source of truth, validates card indexes against native set records, and emits compact search shards, lazy per-set physical variant files, image IDs, native painting relationships, migration files and a manifest in `public/catalogue/`. The generated manifest currently records 82,254 cards: 25,320 EN, 28,350 JP, 15,112 ZH-TW and 13,472 ZH-CN. It includes 81,004 language-specific image IDs. Run `python scripts/ingest_catalogue.py --refresh` to fetch the latest source data, and `python scripts/audit_images.py` to probe representative live AVIF URLs. CardCorpus's compiled metadata is CC BY 4.0; card images remain copyrighted by their owners and are linked remotely from the documented CardCorpus image host. See [data-source audit and coverage](docs/DATA_SOURCES.md).

The frontend uses the generated files (not a sample dataset), caches catalogue partitions and last-seen ownership in IndexedDB, and fetches shared ownership from the authenticated API. Catalogue detail files load by expansion when a card is opened.

## Tests and checks

```sh
npm run build
npm run functions:check
npx playwright install chromium
npm run test:browser
python -m unittest discover -s tests -v
npm run migrate:local
npm run dev:cf
python scripts/test_local_api.py
```

The API check expects `npm run dev:cf` to be serving on `http://127.0.0.1:8788`. See [deployment](docs/DEPLOYMENT.md), [maintenance](docs/MAINTENANCE.md), [schema](docs/CATALOG_SCHEMA.md), and the [implementation checklist](docs/IMPLEMENTATION_PLAN.md).

## Production setup

Production deployment requires a Cloudflare account and a GitHub repository configured to build this Pages project. The repository contains no Cloudflare account credentials or D1 database ID, so no remote resources have been created or deployed. Exact zero-cost-tier deployment steps and the remaining external setup are documented in [DEPLOYMENT.md](docs/DEPLOYMENT.md).
