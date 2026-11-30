import base64
import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from provision_users import (  # noqa: E402
    PBKDF2_DERIVED_BYTES,
    PBKDF2_ITERATIONS,
    PBKDF2_SALT_BYTES,
    password_hash,
)
from reset_user_passwords import USERS, build_reset_sql  # noqa: E402


class PasswordHashTests(unittest.TestCase):
    def test_provisioned_hash_parameters_match_workers_runtime_limit(self):
        encoded = password_hash("test-password-123")
        scheme, iterations, salt64, digest64 = encoded.split("$")
        salt = base64.b64decode(salt64, validate=True)
        digest = base64.b64decode(digest64, validate=True)

        self.assertEqual(scheme, "pbkdf2")
        self.assertEqual(PBKDF2_ITERATIONS, 100_000)
        self.assertLessEqual(PBKDF2_ITERATIONS, 100_000)
        self.assertEqual(int(iterations), PBKDF2_ITERATIONS)
        self.assertEqual(len(salt), PBKDF2_SALT_BYTES)
        self.assertEqual(len(digest), PBKDF2_DERIVED_BYTES)
        self.assertEqual(
            digest,
            hashlib.pbkdf2_hmac(
                "sha256", b"test-password-123", salt, PBKDF2_ITERATIONS,
                dklen=PBKDF2_DERIVED_BYTES,
            ),
        )

    def test_password_reset_only_updates_hashes_and_revokes_sessions(self):
        sql = build_reset_sql({"kqlim": "hash-one", "ctyx": "hash-two"})

        self.assertEqual(USERS, ("kqlim", "ctyx"))
        self.assertIn("UPDATE users SET password_hash='hash-one'", sql)
        self.assertIn("UPDATE users SET password_hash='hash-two'", sql)
        self.assertEqual(sql.count("DELETE FROM sessions"), 2)
        self.assertNotIn("DELETE FROM users", sql)
        self.assertNotIn("DELETE FROM collections", sql)
        self.assertNotIn("DELETE FROM collection_members", sql)
        self.assertNotIn("DELETE FROM collection_items", sql)


if __name__ == "__main__":
    unittest.main()
