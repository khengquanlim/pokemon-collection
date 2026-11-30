# Catalogue source, rights and coverage

Reviewed 2026-11-30 against the live CardCorpus API and generated catalogue manifest.

## Single source of truth

The importer reads CardCorpus's official [API documentation](https://www.cardcorpus.com/docs), [field and schema reference](https://www.cardcorpus.com/docs), [image documentation](https://www.cardcorpus.com/docs/images), [machine-readable guide](https://www.cardcorpus.com/llms.txt), [live index](https://pokemon.cardcorpus.com/v1/index.json), and [dataset repository](https://github.com/cardcorpus/pokemon-card-dataset). It filters physical records from `cards/english.json`, `cards/japanese.json`, `cards/zh-hant.json`, and `cards/zh-hans.json`, then follows native set pointers to per-set files for card painting IDs and variants. Set/card identifiers are treated as stable opaque IDs per CardCorpus documentation.

Compact catalog card indexes include translated records in a few western languages. The importer filters by the catalog's declared physical language (`en`, `ja`, `zh-Hant`, `zh-Hans`) so foreign-language printings do not leak into the four supported browse languages. Full set files are validated against every filtered card pointer before any output replaces the current catalogue.

## Current generated catalogue

Counts below are exact values from `public/catalogue/manifest.json`:

| Language | Physical cards | Card image IDs | Coverage |
| --- | ---: | ---: | ---: |
| English | 25,320 | 25,313 | 99.97% |
| Japanese | 28,350 | 28,199 | 99.47% |
| Traditional Chinese | 15,112 | 14,020 | 92.77% |
| Simplified Chinese | 13,472 | 13,472 | 100.00% |

The user-reported previous TCGdex catalogue had EN 23,912 / 21,991 images, JP 13,158 / 3,884, ZH-TW 7,437 / 2,147, and ZH-CN 877 / 0. The current dataset contains 82,254 physical cards and image IDs for 81,004. These are source-card counts, not unique artwork counts.

The initial search shards total 43,082,580 bytes uncompressed across all four languages. They are split into 26 individual shards; the largest is about 3.2 MB. Lazy per-set physical detail files bring the generated catalogue assets to about 165.2 MB across 1,079 files; the largest file is 2,022,752 bytes. No card images are copied into the repository.

## Image references and use terms

CardCorpus documents `picture.front.image` as an image ID and gives the URL template in `index.json` `pictures.sized`: `https://img.cardcorpus.com/s1/{width}/{id}.avif`, with widths 240, 480 or 960. The frontend uses the card's own language-specific image ID. It does not fall back to another language or replace missing images.

The CardCorpus dataset is [CC BY 4.0](https://www.cardcorpus.com/docs/download); this license covers the compiled metadata, not card pictures. CardCorpus's [image docs](https://www.cardcorpus.com/docs/images) document the image CDN and display code, while its license page says Pokémon/card pictures remain the property of their respective owners. Accordingly this application links to CardCorpus's documented remote image endpoint and does not download, bundle, proxy, alter or rehost the image files. Metadata attribution is shown in Settings. The project does not claim ownership or a separate copyright license for the pictures. No seller-hosted or official-region image overrides are included.

`python scripts/audit_images.py --samples 10 --output .cache/cardcorpus-image-audit.json` probes representative catalogue URLs, checks the response MIME type and AVIF file signature, and includes priority Japanese rarities when present. The reviewed run returned valid AVIF bytes for **10/10 EN, 10/10 JP, 10/10 ZH-TW and 10/10 ZH-CN samples (40/40)**. This is a sample, not a guarantee that every upstream image remains available.

## Native artwork links and exclusivity

Artwork equivalence comes directly from CardCorpus's native `painting` pointers. The generated manifest currently reports **20,105** painting groups; **19,345** span more than one of the four supported languages and include **78,716 physical cards**. Reprints and parallel/physical card variants remain distinct printing records. Painting groups are not inferred from matching names, species, set numbers, or illustrators.

CardCorpus documents `counterparts`, `reprints`, `reprintOf` and `parallels` in the separate `paintings/{id}.json` resources. This release uses the native painting pointer as the artwork-equivalence key and keeps each native card/variant ID distinct; it does not copy the full counterpart/reprint edge arrays into the static frontend catalogue. As a result the application can show all records with the same verified painting, but it does not separately label whether a member is a language counterpart, a later reprint, or a parallel. Those relation edges remain a source-level limitation of this migration.

CardCorpus confirms Eevee 243/SM-P and 295/SM-P in `japanese/sun-moon-promos`, English SM184 in `english/sm-black-star-promos`, and Traditional Chinese 133/176 in `zh-hant/gx-starter-deck-dreams-come-true-collection` all point to painting `eevee-qqhs`. All four have their own language-specific image IDs. The first two are distinct Japanese cards in the source; their distribution/variant metadata is retained.

No language-exclusive cards are currently tagged. CardCorpus provides positive counterpart/painting relationships, but absence from the four app catalogs does not prove global exclusivity: the dataset also covers other physical languages and does not provide a per-printing global negative-confirmation field for this application. The small existing EN Exclusive, JP Exclusive and CN Exclusive filters therefore remain available for future evidence-backed curation, while current unconfirmed records stay `Unverified`.

## Previous-source ID migration

The catalogue transition generated `public/catalogue/id-migration.json` mapping **32,084** prior TCGdex/manual IDs to CardCorpus IDs. **13,300** legacy IDs could not be uniquely mapped by language, collector identifier and printed/English name and are listed in `id-migration-unresolved.json`. No unresolved ID is deleted; this is a migration limit, not evidence that an existing user's collection has 13,300 such cards. During authenticated client sync, a legacy D1 row is changed only when the destination card/variant key does not already exist. A collision is retained and reported. The migration map carries forward in later catalogue syncs without needing TCGdex.

## Data limits

- CardCorpus changes in place; the importer may be run manually and by the GitHub Actions schedule. Full API responses are cached locally only as a performance optimization.
- Image IDs establish that the source has an image reference, not that every URL will stay online. Network sampling is intentionally representative.
- Some rarity labels are source-language-specific and are retained rather than translated into an invented rarity.
- Exclusivity remains unclassified until positive, sufficiently complete evidence is available.
- The CardCorpus metadata license is not a license to reproduce Pokémon artwork; image rights remain with their owners.
