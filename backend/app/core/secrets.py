"""Secure local credential storage for AI provider API keys.

Never stores plaintext API keys in SQLite and never returns raw keys to the frontend.
Primary storage uses the OS Credential Manager via `keyring` (Windows Credential
Locker, macOS Keychain, Linux SecretService). If no OS keyring backend is available,
falls back to a `0600`-permissioned local JSON file outside Git (`storage/.secrets.json`)
and reports the limitation explicitly.
"""

from __future__ import annotations

import getpass
import json
import os
from pathlib import Path
import subprocess
from typing import Literal

from app.core.config import REPO_ROOT

SERVICE_NAME = "ReelForgeAI"
FALLBACK_SECRETS_PATH = REPO_ROOT / "storage" / ".secrets.json"

StorageMode = Literal["os_keyring", "protected_file_fallback", "env_only"]


def _keyring_available() -> bool:
    try:
        import keyring
        from keyring.backends.fail import Keyring as FailKeyring

        backend = keyring.get_keyring()
        return not isinstance(backend, FailKeyring)
    except Exception:
        return False


def get_storage_mode() -> tuple[StorageMode, str]:
    """Return current credential storage mechanism and human-readable explanation."""
    if _keyring_available():
        return (
            "os_keyring",
            "OS Credential Manager (keyring) is active; keys are not stored in SQLite.",
        )
    return (
        "protected_file_fallback",
        "OS keyring backend unavailable; using local protected file (storage/.secrets.json) "
        "outside SQLite and Git. Set environment variables for headless deployments.",
    )


def _read_fallback() -> dict[str, str]:
    if not FALLBACK_SECRETS_PATH.exists():
        return {}
    try:
        return json.loads(FALLBACK_SECRETS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_fallback(data: dict[str, str]) -> None:
    FALLBACK_SECRETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    FALLBACK_SECRETS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    if os.name == "nt":
        # On Windows, os.chmod(0o600) does not restrict NTFS ACLs.
        # Remove inherited permissions and grant full control only to the current user.
        try:
            username = getpass.getuser()
            subprocess.run(
                [
                    "icacls",
                    str(FALLBACK_SECRETS_PATH),
                    "/inheritance:r",
                    "/grant:r",
                    f"{username}:F",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            pass
    else:
        try:
            os.chmod(FALLBACK_SECRETS_PATH, 0o600)
        except OSError:
            pass


def set_provider_secret(provider_id: str, secret_value: str) -> StorageMode:
    """Store an API key securely outside SQLite."""
    clean = secret_value.strip()
    if not clean:
        delete_provider_secret(provider_id)
        mode, _ = get_storage_mode()
        return mode

    if _keyring_available():
        import keyring

        keyring.set_password(SERVICE_NAME, provider_id, clean)
        return "os_keyring"

    data = _read_fallback()
    data[provider_id] = clean
    _write_fallback(data)
    return "protected_file_fallback"


def get_provider_secret(
    provider_id: str,
    env_fallback: str = "",
    env_var_name: str = "",
) -> str:
    """Retrieve an API key from OS keyring, fallback store, or environment/.env."""
    if _keyring_available():
        try:
            import keyring

            val = keyring.get_password(SERVICE_NAME, provider_id)
            if val:
                return val.strip()
        except Exception:
            pass

    fallback = _read_fallback().get(provider_id, "")
    if fallback:
        return fallback.strip()

    if env_fallback.strip():
        return env_fallback.strip()

    if env_var_name:
        try:
            from dotenv import dotenv_values

            env_map = dotenv_values(REPO_ROOT / ".env")
            live_val = env_map.get(env_var_name) or ""
            if live_val.strip():
                return live_val.strip()
        except Exception:
            pass

    return ""


def delete_provider_secret(provider_id: str) -> None:
    """Remove a stored API key from OS keyring and fallback store."""
    if _keyring_available():
        try:
            import keyring

            if keyring.get_password(SERVICE_NAME, provider_id) is not None:
                keyring.delete_password(SERVICE_NAME, provider_id)
        except Exception:
            pass

    if FALLBACK_SECRETS_PATH.exists():
        data = _read_fallback()
        if provider_id in data:
            del data[provider_id]
            _write_fallback(data)
