# Maintenance

## Refresh the catalogue locally

```sh
python scripts/ingest_catalogue.py --workers 28
```

Use `--refresh` to fetch the latest CardCorpus index, four physical language catalogs and every referenced set file. Inspect manifest counts, the generated diff and the output validation. On any missing/malformed source record or asset-size failure, the staged build aborts and leaves the previous catalogue in place. Then run the catalogue tests and frontend build before committing.

The importer is idempotent and uses CardCorpus's native set/card IDs. It does not write to D1 or delete collection records. The scheduled GitHub Actions workflow fetches fresh CardCorpus data daily and supports `workflow_dispatch`; it commits only generated catalogue output. Because GitHub suppresses downstream push builds for workflow-token commits, configure the Cloudflare Pages deploy hook secret `CLOUDFLARE_PAGES_DEPLOY_HOOK` for changed catalogue updates to publish. Without it, generated data is committed but remains unpublished until the next Pages build.

## Correct data

- Add a missing card with reliable provenance to `data/manual-printings.json`.
- Add an artwork relationship only after comparing source records and card images, and cite evidence in `data/artwork-overrides.json`.
- Image references come from CardCorpus's card-level image IDs. Do not add seller-hosted overrides or mirror images without documented permission.
- Do not store downloaded image binaries or remove users' ownership to resolve a mapping change.
- Check `docs/DATA_SOURCES.md` and `public/catalogue/manifest.json` whenever changing source claims.

## Local checks

```sh
npm run build
npm run functions:check
python -m unittest discover -s tests -v
npm run migrate:local
npm run dev:cf
python scripts/test_local_api.py
```

The API integration check creates disposable local D1 users and a collection, uses two independent HTTP clients, performs a CardCorpus catalogue refresh while ownership exists, checks that a legacy card-ID remap keeps status and quantity, and removes the disposable rows. It uses the local source cache when available or CardCorpus's public API on a clean checkout. Do not run it against remote D1.

## Manual synchronization

Settings posts to `/api/catalogue/sync`. If `GITHUB_TOKEN`, `GITHUB_OWNER`, and `GITHUB_REPO` are configured, the endpoint requests GitHub's `workflow_dispatch` event. D1 enforces a one-hour dispatch cooldown. The workflow imports and commits catalogue files. Without those optional credentials the endpoint explains that dispatch is unavailable; browsing, catalogue cron, and local sync remain available.
