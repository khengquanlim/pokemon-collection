# Persistent implementation checklist

## UI/UX refinement

- [x] Reorder card detail ownership actions before related printings.
- [x] Display complete aspect-ratio related-printing thumbnails with language, collector ID, ownership and selected state.
- [x] Keep mobile explorer at two columns with compact search, language shortcuts and advanced filters.
- [x] Remove visible placeholder separators and use standard UTF-8 punctuation/icons in collection-facing labels.
- [x] Keep expansion completion hidden until an expansion is selected and count only physical Owned records.
- [x] Label equivalent-artwork ownership separately from exact physical-printing ownership, including language and ordered state.
- [x] Default active searches to relevance while retaining explicit sort overrides and limit initial card rendering to 80 records.
- [x] Capture viewport-sized mobile, desktop, detail, filter and settings screenshots for review.

This checklist records the current repository state. External production account setup remains separate from code readiness.

## Card catalogue migration

- [x] Replace TCGdex import and hybrid matching with CardCorpus API v1 as the single catalogue source.
- [x] Import the complete available physical English, Japanese, Traditional Chinese and Simplified Chinese card records from their native language catalogs.
- [x] Follow native set pointers and validate card/set records, stable native IDs, language filters, unique IDs and full index-to-set coverage before publishing output.
- [x] Use CardCorpus `picture.front.image` IDs and its documented image URL template; retain image-specific copyright notes and do not mirror card art.
- [x] Use native painting IDs for artwork equivalence; exact collector IDs remain first in search and verified group members follow.
- [x] Retain CardCorpus native physical variant IDs/metadata in lazy per-set detail files while keeping collection variant keys compatible with existing ownership.
- [x] Preserve manual printing entries as correction inputs, without duplicate physical cards or third-party image URLs.
- [x] Migrate 32,084 prior catalogue/manual IDs; publish 13,300 unresolved IDs without deleting corresponding D1 rows. Authenticated remaps preserve existing rows when a destination collision exists.
- [x] Generate Cloudflare Workers Static Assets-safe search shards; largest generated asset is below 3 MiB and set detail files load lazily.
- [x] Generate a packed global all-language search index and progressively load/cache its shards without restricting search to the selected language.
- [x] Attribute CardCorpus CC BY 4.0 metadata; document that CardCorpus images are copyrighted separately and accessed remotely only.
- [x] Classify catalogue-scoped EN/JP/CN exclusivity from native painting groups and reevaluate it during every import; retain `Unverified` for unmatched groups.
- [ ] Confirm no collection-owned TCGdex IDs remain after the first authenticated production migration and review unresolved IDs with the collection owners.

## Application features

- [x] Minimal responsive image-first browsing, exact collector search, English-name search, language/expansion/rarity/status/ownership filters and expansion completion counts.
- [x] Owned, Ordered/Pending Arrival and Wishlist statuses, quantities, shared D1 collection and duplicate purchase indicators.
- [x] Username/password authentication, two shared users, secure sessions, protected collection/custom-card routes and provisioning flow.
- [x] Manual cards, collection import/export, physical variants, IndexedDB catalogue/ownership cache, offline stale-data state and PWA shell.
- [x] Add sorting, artwork grouping, hide-owned modes, variant-aware completion and schema-versioned backup snapshots with available variant metadata.
- [x] Keep camera identification optional and outside catalogue migration scope.

## Sync and deployment

- [x] GitHub Actions daily and manual CardCorpus sync from a clean checkout; API cache is only an optimization and not a prerequisite.
- [x] Staged catalogue validation and atomic replacement; generated catalogue changes never write to D1 or delete ownership.
- [x] Cloudflare Workers Static Assets config, D1 binding/migrations, environment examples and zero-cost tier intent are documented.
- [ ] Production Worker cutover, existing D1 binding verification, Workers Builds Git integration/deploy hook and production smoke test require the account owner. Existing production accounts and database are retained.

## Validation

- [x] Catalogue integration tests validate all four actual CardCorpus languages, image IDs/coverage, real Eevee painting relationships, cross-language coverage, variants, attribution terms, Workers Static Assets file limits and ownership migration accounting.
- [x] Representative remote image probes validate actual AVIF response MIME/signatures.
- [x] Run the production build, Worker TypeScript check, browser tests at seven widths and catalogue unit tests.
- [ ] Complete the two-session local D1 integration with a fixture-only catalogue path; the current live-refresh test can stall while downloading CardCorpus data.
- [x] Replace Pages Functions with a native Workers API entry point, preserve SPA/static asset behavior, D1 binding and security/cache headers, and run browser/API tests through `wrangler dev`.
- [ ] Verify the first authenticated ownership remap in production and review any collision count before closing the migration.
