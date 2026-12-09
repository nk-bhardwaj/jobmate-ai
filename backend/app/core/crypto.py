"""Symmetric encryption for secrets stored at rest (e.g. OAuth refresh tokens).

The key is supplied through ``TOKEN_ENCRYPTION_KEY`` and never logged. Errors
raised here deliberately contain no ciphertext or key material.
"""

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


class TokenEncryptionError(ValueError):
    """Raised when a secret cannot be encrypted or decrypted."""


def _fernet() -> Fernet:
    key = settings.token_encryption_key
    if not key:
        raise TokenEncryptionError("TOKEN_ENCRYPTION_KEY is not configured")
    try:
        return Fernet(key)
    except (TypeError, ValueError) as e:
        raise TokenEncryptionError("TOKEN_ENCRYPTION_KEY is not a valid Fernet key") from e


def encrypt_token(value: str) -> str:
    """Encrypt a plaintext secret into an opaque Fernet token."""
    return _fernet().encrypt(value.encode()).decode()


def decrypt_token(value: str) -> str:
    """Decrypt a Fernet token back into the plaintext secret."""
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken as e:
        raise TokenEncryptionError("Stored token could not be decrypted") from e
