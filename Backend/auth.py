import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

# Password hashes use PBKDF2-HMAC-SHA256 from Python's standard library.
# Legacy bcrypt hashes are still verifiable when passlib is installed.
PASSWORD_ITERATIONS = 310_000
SECRET_KEY = os.getenv("TWIGGY_SECRET_KEY", "development-only-change-this-secret-before-deployment")
ACCESS_TOKEN_EXPIRE_DAYS = 7


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        scheme, iterations, salt_hex, digest_hex = hashed_password.split("$", 3)
        if scheme == "pbkdf2_sha256":
            candidate = hashlib.pbkdf2_hmac(
                "sha256", plain_password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
            )
            return hmac.compare_digest(candidate.hex(), digest_hex)
    except (ValueError, TypeError):
        pass

    # Backward compatibility for older bcrypt hashes, without making passlib mandatory.
    try:
        from passlib.context import CryptContext
        return CryptContext(schemes=["bcrypt"], deprecated="auto").verify(plain_password, hashed_password)
    except Exception:
        return False


def create_access_token() -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    return raw_token, token_hash


def hash_access_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_token_expiry():
    return datetime.now(timezone.utc) + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
