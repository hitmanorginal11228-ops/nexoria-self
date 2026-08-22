"""
Encryption helpers for data at rest — primarily Telethon session strings,
which are as sensitive as a password (they grant full account access).
"""
from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.utils.exceptions import UserbotError


class SessionCipher:
    def __init__(self, key: str | None = None):
        settings = get_settings()
        self._fernet = Fernet((key or settings.session_encryption_key).encode())

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode()).decode()
        except InvalidToken as exc:
            raise UserbotError("Session data could not be decrypted — key mismatch or tampering") from exc

    @staticmethod
    def generate_key() -> str:
        return Fernet.generate_key().decode()
