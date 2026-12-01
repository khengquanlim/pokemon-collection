# Permanent project instructions

## Product goal
Maintain Cardfolio as a private, shared Pokémon TCG physical collection tracker for two household users. The main job is identifying a card while shopping and avoiding duplicate purchases. Keep the interface minimal, mobile-first, image-led and English-language. Do not add marketplaces, prices, decks, trading, social features, dashboards, or unrelated work.

## Required stack and deployment
- React, Vite, TypeScript, Cloudflare Workers Static Assets, native Workers API, Cloudflare D1, Python catalogue tools, GitHub Actions, IndexedDB and PWA support.
- Cloudflare Workers `workers.dev` and Cloudflare free resources only; do not create paid services, domains or billing resources.
- Catalogue is generated static JSON, not D1. D1 is the shared source of truth for accounts, sessions, collection and custom entries.
- Preserve static catalogue outputs and user ownership across every sync. A source failure must not replace the last valid catalogue.

## Card and catalogue rules
- Physical languages are English (`EN`), Japanese (`JP`), Simplified Chinese (`ZH-CN`) and Traditional Chinese (`ZH-TW`). Never substitute an English image for a non-English printing. Missing images remain explicit.
- Keep each source printing distinct with a stable source-qualified internal ID; preserve source ID, printed collector number including leading zeroes, language, expansion, rarity, release date, image URLs and provenance. Keep unknown fields null rather than guessing.
 - Use CardCorpus `englishName`/`englishSubtitle` for English-name search across physical languages. Do not infer artwork relationships from name/species/illustrator alone.
- Search exact printed collector identifiers before related verified printings. Exact printing first, verified artwork equivalents directly after it. Unverified cards remain independently discoverable.
- Artwork groups need a stable ID, confidence, provenance and correction in `data/artwork-overrides.json`, outside generated output. Never silently merge ownership.
- Exclusivity tags are only `EN Exclusive`, `JP Exclusive`, and `CN Exclusive`. Treat lack of source coverage as unverified; never infer exclusivity from a missing print.
- CardCorpus is the single catalogue source of truth. Import only the physical EN, JP, ZH-TW and ZH-CN records from its English, Japanese, zh-hant and zh-hans catalogs. Use its opaque stable set/card IDs, native painting IDs, counterpart/reprint relationships and variant IDs; do not maintain a TCGdex hybrid or infer artwork from name/species/illustrator.
- CardCorpus metadata is CC BY 4.0 and needs visible attribution. Card images are separate copyrighted assets, not granted by the metadata license. Use only the documented remote image URL template, do not mirror images, and do not mix another language's image into a physical printing.
- Document the exact source counts, image ID coverage, tested URL results, variant coverage, relationship counts and Cloudflare asset sizes from the generated manifest. Catalogue output is sharded below Workers Static Assets' per-file limit and physical variants load lazily by set.
- The generated `searchIndex` is the compact all-language startup index; preserve its fixed array field order and keep physical variant metadata in lazy detail files. The frontend may progressively load and cache search shards, but exact collector searches must remain global.
- Exclusivity labels are catalogue-scoped evidence: classify only native painting groups present in one supported EN, JP or CN category, and keep incomplete/unmatched groups `Unverified`. Reevaluate labels on every catalogue regeneration.
- Eevee representative mapping: 243/SM-P, 295/SM-P, English SM184 and Traditional Chinese 133/176 use CardCorpus painting `eevee-qqhs`; preserve all native printings and variants.

## Collection and security
- Statuses: Wishlist, Ordered (purchased, pending arrival), Owned. Collection items are unique by collection/card/variant; quantity is positive and only Owned quantities are adjusted.
- Two provisioned username/password accounts share one collection. No public registration, OAuth, email recovery or plaintext secrets.
- Use salted PBKDF2-SHA-256 password hashes at exactly 100,000 iterations (Cloudflare Workers Web Crypto limit), cryptographically random opaque session tokens, hashed server-side session storage, HTTP-only Secure SameSite cookies, expiry, login rate limiting, parameterized SQL, authorization on every mutation, and same-origin/CSRF protections. Unsupported stored hash parameters must fail authentication safely without a 500.
- Do not use localStorage as ownership authority. IndexedDB may cache the catalogue and last known ownership, which must be marked stale offline. Disable mutations offline.
- Catalogue synchronization must never delete user data. Validate all source indexes, set pointers, generated IDs and files before atomically replacing the prior catalogue. Keep the legacy ownership ID migration map and unresolved ID list; only remap a D1 row when its destination key is unoccupied. Never drop unresolved or colliding ownership. Imports must validate and deduplicate. Collection backup should preserve stable printing and variant IDs plus metadata snapshots.
- JSON collection backups use schema version 2 and should preserve unresolved rows, custom cards, ownership timestamps and available variant metadata. Imports must remain backward-compatible with the previous `items` format.

## UX requirements
- Routes: `/login`, `/`, `/collection`, `/settings`; post-login opens the explorer.
- Prioritize card image, search, exact/artwork ownership indication, language, expansion, rarity and status filters. Two cards per row on mobile and five to seven on desktop, preserving full image aspect ratio.
- Small inline exclusivity tags and corresponding filters only. No exclusivity page/dashboard.
- Provide expansion completion counts under active language/rarity filters. Camera identification is optional and must not delay core use.
- Support image-first individual printings and verified artwork grouping; unmatched prints remain searchable without invented equivalence.

## Engineering and maintenance
- Keep this file and `docs/IMPLEMENTATION_PLAN.md` current. Do not mark unfinished functionality complete or claim a deploy/test not performed.
- Run `npm run build`, `npm run worker:check`, Python unittest discovery, and local D1/API integration tests when changing corresponding features. Commit tests for identifier normalization, mappings, API authorization, status/quantity behavior and importer preservation.
- New external-source assertions must be documented in `docs/DATA_SOURCES.md` with a URL and review date. API/image source counts come from the generated manifest; don't invent counts.
- Never put credentials or production IDs in source. Inject the existing D1 UUID from the `D1_DATABASE_ID` Workers Builds secret during build; the tracked Wrangler config must contain only its local placeholder. Do not commit generated cache/download data. Do commit validated catalogue JSON/manifest needed by Workers deployment.
