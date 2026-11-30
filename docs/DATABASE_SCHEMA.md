# Shared D1 schema

Apply numbered migrations in order with Wrangler. Catalogue cards stay in static JSON; D1 is the authority for shared accounts and ownership.

- `users`: case-insensitive unique usernames and salted PBKDF2-SHA-256 password hashes.
- `collections`: shared collection metadata.
- `collection_members`: links each of the two provisioned accounts to a collection.
- `sessions`: hashed opaque session tokens, user reference, expiry, and timestamps.
- `login_attempts`: hashed IP key and rolling login failure count.
- `collection_items`: one row per collection, stable printing ID, and physical variant; statuses are Wishlist, Ordered, or Owned; quantity is at least one.
- `custom_cards`: manually registered missing printings scoped to the shared collection.
- `catalogue_sync_requests`: cooldown/audit records for manual GitHub workflow dispatch.

The Workers API in `worker/api.ts`, routed by `worker/index.ts`, provides `/api/auth/login`, `/api/auth/me`, `/api/auth/logout`, `/api/collection`, `/api/collection/adjust`, `/api/collection/import`, `/api/custom-cards`, and `/api/catalogue/sync`. Mutations require a valid session, same-origin request, parameterized SQL, and input validation. There is no public registration endpoint.

Collection keys are stable card IDs plus variant IDs, so a catalogue update cannot delete or rewrite ownership. If an upstream printing is missing temporarily, the app retains the corresponding ownership row and can still export it. A matching generated card ID restores its display automatically.

Create the initial accounts using `scripts/provision_users.py` and follow the prompts. Never manually insert plaintext passwords.

Passwords use exactly 100,000 PBKDF2-HMAC-SHA-256 iterations, a random 16-byte salt and a 32-byte derived key to fit the Cloudflare Workers Web Crypto iteration limit. Existing hashes above this limit fail login safely and need a hash-only update with `scripts/reset_user_passwords.py`; that script preserves user, collection membership and ownership rows while revoking the reset users' active sessions.
