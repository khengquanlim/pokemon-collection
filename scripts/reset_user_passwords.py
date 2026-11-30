#!/usr/bin/env python3
"""Generate SQL to reset the existing Cardfolio users' passwords in D1."""
import getpass
from pathlib import Path

from provision_users import password_hash, sql

USERS = ("kqlim", "ctyx")
OUTPUT = Path("reset-passwords.sql")


def build_reset_sql(password_hashes):
    statements = []
    for username in USERS:
        user = sql(username)
        statements.append(
            f"UPDATE users SET password_hash={sql(password_hashes[username])} "
            f"WHERE username={user} COLLATE NOCASE;"
        )
        statements.append(
            f"DELETE FROM sessions WHERE user_id=(SELECT id FROM users WHERE username={user} COLLATE NOCASE);"
        )
    statements.append(
        "SELECT username FROM users WHERE username COLLATE NOCASE IN ('kqlim','ctyx') ORDER BY username;"
    )
    return "\n".join(statements) + "\n"


def main():
    if OUTPUT.exists():
        raise SystemExit(f"{OUTPUT} already exists. Apply or remove it before generating another reset file.")

    passwords = {}
    for username in USERS:
        password = getpass.getpass(f"New password for {username} (minimum 8 characters): ")
        confirmation = getpass.getpass(f"Confirm new password for {username}: ")
        if password != confirmation:
            raise SystemExit(f"Passwords did not match for {username}; no SQL file was written.")
        if len(password) < 8 or len(password) > 200:
            raise SystemExit(f"Use a password of 8 to 200 characters for {username}; no SQL file was written.")
        passwords[username] = password_hash(password)

    OUTPUT.write_text(build_reset_sql(passwords), encoding="utf-8")
    print(f"Wrote {OUTPUT}; it contains password hashes, not plaintext passwords.")
    print("Apply it with: npx wrangler d1 execute pokemon-collection --remote --file=reset-passwords.sql")
    print("Remove reset-passwords.sql after confirming both accounts were returned.")


if __name__ == "__main__":
    main()
