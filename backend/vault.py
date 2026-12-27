"""Encrypted secret storage using OS keyring with audited AES-256-GCM fallback.

Uses `cryptography` (Scrypt KDF + AES-256-GCM) strictly—zero custom ciphers.
Never stores raw tokens in plaintext JSON, TOML, or browser localStorage.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .security import atomic_write_restricted

SERVICE_NAME = "heretic-studio"
ALLOWED_SECRET_KEYS = frozenset({"hf_token", "github_token"})
SALT_SIZE = 16
NONCE_SIZE = 12


def _derive_key(passphrase: str, salt: bytes) -> bytes:
    kdf = Scrypt(salt=salt, length=32, n=2**14, r=8, p=1)
    return kdf.derive(passphrase.encode("utf-8"))


class EncryptedFileVault:
    """AES-256-GCM encrypted key/value vault stored atomically with 0o600 permissions."""

    def __init__(self, vault_path: Path, passphrase: str) -> None:
        if not passphrase or len(passphrase) < 8:
            raise ValueError("Vault passphrase must be at least 8 characters long.")
        self._path = vault_path
        self._passphrase = passphrase

    def _load_all(self) -> dict[str, str]:
        if not self._path.exists():
            return {}
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        salt = base64.b64decode(raw["salt"])
        nonce = base64.b64decode(raw["nonce"])
        ciphertext = base64.b64decode(raw["ciphertext"])
        key = _derive_key(self._passphrase, salt)
        aesgcm = AESGCM(key)
        try:
            plaintext = aesgcm.decrypt(nonce, ciphertext, associated_data=SERVICE_NAME.encode("utf-8"))
        except InvalidTag as exc:
            raise ValueError("Failed to decrypt vault: invalid passphrase or corrupted file.") from exc
        data = json.loads(plaintext.decode("utf-8"))
        return data if isinstance(data, dict) else {}

    def _save_all(self, data: dict[str, str]) -> None:
        salt = os.urandom(SALT_SIZE)
        nonce = os.urandom(NONCE_SIZE)
        key = _derive_key(self._passphrase, salt)
        aesgcm = AESGCM(key)
        plaintext = json.dumps(data, ensure_ascii=False).encode("utf-8")
        ciphertext = aesgcm.encrypt(nonce, plaintext, associated_data=SERVICE_NAME.encode("utf-8"))
        envelope = {
            "version": 1,
            "kdf": "scrypt",
            "cipher": "aes-256-gcm",
            "salt": base64.b64encode(salt).decode("ascii"),
            "nonce": base64.b64encode(nonce).decode("ascii"),
            "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
        }
        atomic_write_restricted(
            self._path,
            json.dumps(envelope, indent=2).encode("utf-8"),
            mode=0o600,
        )

    def set_secret(self, key_name: str, value: str) -> None:
        if key_name not in ALLOWED_SECRET_KEYS:
            raise ValueError(f"Secret key '{key_name}' is not allowlisted.")
        data = self._load_all()
        data[key_name] = value
        self._save_all(data)

    def get_secret(self, key_name: str) -> str | None:
        if key_name not in ALLOWED_SECRET_KEYS:
            return None
        return self._load_all().get(key_name)

    def delete_secret(self, key_name: str) -> bool:
        data = self._load_all()
        if key_name in data:
            del data[key_name]
            self._save_all(data)
            return True
        return False

    def has_secret(self, key_name: str) -> bool:
        return bool(self.get_secret(key_name))


class SecretVault:
    """Primary OS keyring storage with EncryptedFileVault fallback."""

    def __init__(self, data_dir: Path, fallback_passphrase: str | None = None) -> None:
        self._data_dir = data_dir
        self._vault_path = data_dir / "secrets.vault.json"
        self._fallback_passphrase = fallback_passphrase
        self._keyring = self._probe_keyring()

    @staticmethod
    def _probe_keyring():
        try:
            import keyring  # type: ignore[import-not-found]

            # Smoke-check backend availability without throwing
            keyring.get_keyring()
            return keyring
        except Exception:
            return None

    def backend_name(self) -> str:
        return "keyring" if self._keyring is not None else "encrypted_file"

    def _get_file_vault(self) -> EncryptedFileVault:
        if not self._fallback_passphrase:
            raise RuntimeError(
                "OS keyring unavailable and HERETIC_STUDIO_VAULT_PASSPHRASE is not set."
            )
        return EncryptedFileVault(self._vault_path, self._fallback_passphrase)

    def set_secret(self, key_name: str, value: str) -> str:
        if key_name not in ALLOWED_SECRET_KEYS:
            raise ValueError(f"Secret key '{key_name}' is not allowlisted.")
        if self._keyring is not None:
            self._keyring.set_password(SERVICE_NAME, key_name, value)
            return "keyring"
        self._get_file_vault().set_secret(key_name, value)
        return "encrypted_file"

    def get_secret(self, key_name: str) -> str | None:
        """Retrieve an allowlisted secret value for internal backend calls only."""
        if key_name not in ALLOWED_SECRET_KEYS:
            return None
        if self._keyring is not None:
            try:
                return self._keyring.get_password(SERVICE_NAME, key_name)
            except Exception:
                return None
        if not self._vault_path.exists() or not self._fallback_passphrase:
            return None
        try:
            return self._get_file_vault().get_secret(key_name)
        except Exception:
            return None

    def has_secret(self, key_name: str) -> bool:
        if key_name not in ALLOWED_SECRET_KEYS:
            return False
        if self._keyring is not None:
            return bool(self._keyring.get_password(SERVICE_NAME, key_name))
        if not self._vault_path.exists() or not self._fallback_passphrase:
            return False
        return self._get_file_vault().has_secret(key_name)

    def delete_secret(self, key_name: str) -> bool:
        if key_name not in ALLOWED_SECRET_KEYS:
            raise ValueError(f"Secret key '{key_name}' is not allowlisted.")
        if self._keyring is not None:
            try:
                self._keyring.delete_password(SERVICE_NAME, key_name)
                return True
            except Exception:
                return False
        if not self._vault_path.exists():
            return False
        return self._get_file_vault().delete_secret(key_name)

    def status_summary(self) -> dict[str, dict[str, str | bool]]:
        backend = self.backend_name()
        return {
            key: {"configured": self.has_secret(key), "backend": backend}
            for key in sorted(ALLOWED_SECRET_KEYS)
        }
