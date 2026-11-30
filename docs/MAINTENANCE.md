# Maintenance

## Refresh the catalogue locally

```sh
python scripts/ingest_catalogue.py --workers 28
```

Use `--refresh` to fetch the latest CardCorpus index, four physical language catalogs and every referenced set file. Inspect manifest counts, the generated diff and the output validation. On any missing/malformed source record or asset-size failure, the staged build aborts and leaves the previous catalogue in place. Then run the catalogue tests and frontend build before committing.

The importer is idempotent and uses CardCorpus's native set/card IDs. It does not write to D1 or delete collection records. The scheduled GitHub Actions workflow fetches fresh CardCorpus data daily and supports `workflow_dispatch`; it commits only generated catalogue output. It then triggers the Workers Builds deploy hook stored in the GitHub secret `CLOUDFLARE_WORKER_DEPLOY_HOOK`, so workflow-token catalogue commits are published even when they do not start another GitHub Actions run.

## Correct data

- Add a missing card with reliable provenance to `data/manual-printings.json`.
- Add an artwork relationship only after comparing source records and card images, and cite evidence in `data/artwork-overrides.json`.
- Image references come from CardCorpus's card-level image IDs. Do not add seller-hosted overrides or mirror images without documented permission.
- Do not store downloaded image binaries or remove users' ownership to resolve a mapping change.
- Check `docs/DATA_SOURCES.md` and `public/catalogue/manifest.json` whenever changing source claims.

## Local checks

```sh
npm run build
npm run worker:check
python -m unittest discover -s tests -v
npm run migrate:local
npm run dev:worker
python scripts/test_local_api.py
```

The API integration check creates disposable local D1 users and a collection, uses two independent HTTP clients, performs a CardCorpus catalogue refresh while ownership exists, checks that a legacy card-ID remap keeps status and quantity, and removes the disposable rows. It uses the local source cache when available or CardCorpus's public API on a clean checkout. Do not run it against remote D1.

## Manual synchronization

Settings posts to `/api/catalogue/sync`. If `GITHUB_TOKEN`, `GITHUB_OWNER`, and `GITHUB_REPO` are configured, the endpoint requests GitHub's `workflow_dispatch` event. D1 enforces a one-hour dispatch cooldown. The workflow imports and commits catalogue files. Without those optional credentials the endpoint explains that dispatch is unavailable; browsing, catalogue cron, and local sync remain available.
