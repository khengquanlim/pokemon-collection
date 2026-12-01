# Static catalogue schema

CardCorpus API v1 is the only catalogue source of truth. `python scripts/ingest_catalogue.py` fetches the official index, catalog card indexes and full set files for English (`en`), Japanese (`ja`), Traditional Chinese (`zh-hant`) and Simplified Chinese (`zh-hans`). The manifest in `public/catalogue/manifest.json` records source counts, image coverage, checksums, shard sizes, detail partitions, artwork coverage and ownership ID migration coverage.

The manifest's `searchIndex` contains packed array records for the global browse/search index. Its fixed field order is recorded in the manifest, allowing all-language collector-number search without downloading every language index separately. Legacy language shards remain generated for compatibility and validation.

Each search record contains compact physical card fields with:

- `id`: `cardcorpus:{native set id}:{native card id}`. CardCorpus treats both parts as stable opaque IDs.
- `lang`, printed and English names, printed collector number and accepted printed identifiers.
- Native set ID/name, series, release date and rarity.
- `imageId`: CardCorpus's image identifier. The frontend builds the documented 240/960 AVIF URL from `pictureUrlTemplate` in the manifest.
- `artworkGroupId`: `cardcorpus-painting:{native painting id}` where the source supplies a painting pointer.
- `exclusivity`: `Unverified`, `EN Exclusive`, `JP Exclusive` or `CN Exclusive`. Exclusive means only one supported language category is present in the current catalogue; it is not a worldwide guarantee.

Physical variant arrays are in lazy per-set files. Each detail row retains the CardCorpus variant IDs, names, roles, finishes, editions, stamps and other supplied variant metadata. The search catalogue is sharded to keep individual assets comfortably below Cloudflare Workers Static Assets' 25 MiB file limit. Ownership remains in D1 and is not embedded in catalogue assets.

Manual printings are retained as correction inputs. A manual record that resolves to a CardCorpus printing enriches missing metadata but never creates a duplicate card or supplies an image URL. `data/artwork-overrides.json` remains the reviewed correction layer; native painting links take priority. The catalogue builder stages, validates and atomically swaps its output so a source/schema/size failure leaves the prior catalogue intact.

Legacy TCGdex and manual IDs are mapped in `public/catalogue/id-migration.json`. IDs that cannot be uniquely matched are listed in `id-migration-unresolved.json` and remain untouched in D1. Catalogue synchronization never deletes ownership rows. When a destination card/variant key already exists, the old row is preserved and reported as a migration conflict.

See [DATA_SOURCES.md](DATA_SOURCES.md) for the reviewed source and image terms, exact current counts, sampling results and limitations.
