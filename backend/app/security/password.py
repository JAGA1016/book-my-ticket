from __future__ import annotations

import hashlib
import hmac

import bcrypt


def hash_password(password: str) -> str:
    pw_bytes = _password_bytes(password)
    hashed = bcrypt.hashpw(pw_bytes, bcrypt.gensalt())
    return hashed.decode("utf-8")


def _looks_like_bcrypt_hash(value: str) -> bool:
    # Common bcrypt prefixes: $2a$, $2b$, $2y$
    return value.startswith("$2a$") or value.startswith("$2b$") or value.startswith("$2y$")


def _password_bytes(password: str) -> bytes:
    """
    bcrypt only uses the first 72 bytes of the password.

    Some bcrypt library versions raise an error when the password is longer than 72 bytes.
    To avoid surprises, we pre-hash long passwords with SHA-256.
    """

    pw = password.encode("utf-8")
    if len(pw) > 72:
        return hashlib.sha256(pw).digest()
    return pw


def _bcrypt_cost(stored_hash: str) -> int | None:
    """
    Parse cost from hash like: $2b$12$...
    """

    try:
        parts = stored_hash.split("$")
        if len(parts) < 3:
            return None
        return int(parts[2])
    except Exception:
        return None


def verify_password(plain_password: str, stored_password: str) -> bool:
    """
    Verify password against stored value.

    Supports a temporary migration path:
    - If stored_password looks like a bcrypt hash, verify with bcrypt.
    - Otherwise treat stored_password as legacy plaintext and compare directly.
    """

    if _looks_like_bcrypt_hash(stored_password):
        try:
            return bcrypt.checkpw(
                _password_bytes(plain_password),
                stored_password.encode("utf-8"),
            )
        except ValueError:
            return False
    return hmac.compare_digest(plain_password, stored_password)


def should_upgrade_hash(stored_password: str) -> bool:
    """
    Returns True if the stored password is legacy plaintext or uses a deprecated hash.
    """

    if not _looks_like_bcrypt_hash(stored_password):
        return True
    # Basic upgrade rule: ensure a minimum work factor.
    # (bcrypt hashes embed cost, e.g. $2b$12$...)
    min_cost = 12
    cost = _bcrypt_cost(stored_password)
    if cost is None:
        return True
    return cost < min_cost

