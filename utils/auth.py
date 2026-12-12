import hashlib
import hmac
import os

from utils.db import get_connection, init_database

# scrypt is memory-hard and built into Python, so no extra dependency is needed.
_N, _R, _P, _DKLEN = 2**14, 8, 1, 32


def hash_password(password):
    """Salted scrypt hash. Format: scrypt$n$r$p$salt_hex$hash_hex"""
    salt = os.urandom(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=_DKLEN
    )
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${derived.hex()}"


def _legacy_hash(password):
    """The old unsalted SHA-256, kept only so existing accounts can still log in once."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(password, stored_hash):
    """Verify a password against a stored hash (new scrypt format or legacy SHA-256)."""
    if not stored_hash:
        return False

    if stored_hash.startswith("scrypt$"):
        try:
            _, n, r, p, salt_hex, hash_hex = stored_hash.split("$")
            expected = bytes.fromhex(hash_hex)
            derived = hashlib.scrypt(
                password.encode("utf-8"),
                salt=bytes.fromhex(salt_hex),
                n=int(n), r=int(r), p=int(p),
                dklen=len(expected),
            )
            return hmac.compare_digest(derived, expected)
        except (ValueError, TypeError):
            return False

    return hmac.compare_digest(_legacy_hash(password), stored_hash)


def needs_rehash(stored_hash):
    return not str(stored_hash).startswith("scrypt$")


# Used to spend the same time on unknown usernames, so response time
# does not reveal which usernames exist.
_DUMMY_HASH = hash_password("not-a-real-password")


def login_user(username, password):
    """Authenticate user and return user ID if valid."""

    init_database()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, username, password_hash
            FROM users
            WHERE username = ?
            """,
            (username,),
        )
        user = cursor.fetchone()

        if user is None:
            verify_password(password, _DUMMY_HASH)
            return None

        user_id, _db_username, stored_hash = user

        if not verify_password(password, stored_hash):
            return None

        # Silently upgrade old SHA-256 accounts to scrypt on successful login
        if needs_rehash(stored_hash):
            cursor.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (hash_password(password), user_id),
            )
            conn.commit()

        return user_id
    finally:
        conn.close()