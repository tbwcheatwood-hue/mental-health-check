"""Local-only storage: ephemeral memory store and opt-in encrypted vault.

Ephemeral mode never touches the disk. The encrypted vault writes one local
JSON file only after an explicit user action, with a passphrase that never
leaves memory. No networking, telemetry, or remote calls are used here.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

VAULT_FILENAME = "vault.json"
VAULT_VERSION = 1
# PBKDF2-HMAC-SHA256 work factor. Existing vaults keep the iteration count
# stored in their own envelope so older files still unlock.
KDF_ITERATIONS = 600_000
# PBKDF2-HMAC-SHA256 floor. The app never creates or opens weaker envelopes.
MIN_ITERATIONS = 600_000
MAX_ITERATIONS = 5_000_000
MAX_VAULT_BYTES = 16 * 1024 * 1024
MIN_PASSPHRASE_LENGTH = 8
SALT_BYTES = 16
NONCE_BYTES = 16
TAG_BYTES = 32


class VaultError(Exception):
    """Base error for local storage."""


class VaultLockedError(VaultError):
    """Raised when an operation needs an unlocked vault."""


class InvalidPassphraseError(VaultError):
    """Raised when the passphrase cannot decrypt the vault."""


class VaultFormatError(VaultError):
    """Raised when the local vault file is corrupt or unsupported."""


def default_vault_path() -> Path:
    base = os.environ.get("MHC_VAULT_PATH")
    if base:
        return Path(base).expanduser()
    data_home = os.environ.get("XDG_DATA_HOME")
    root = Path(data_home).expanduser() if data_home else Path.home() / ".local" / "share"
    return root / "mental-health-check" / VAULT_FILENAME


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"), validate=True)


def _derive(passphrase: str, salt: bytes, iterations: int) -> tuple[bytes, bytes]:
    material = hashlib.pbkdf2_hmac(
        "sha256", passphrase.encode("utf-8"), salt, iterations, dklen=64
    )
    return material[:32], material[32:]


def _xor_stream(enc_key: bytes, nonce: bytes, data: bytes) -> bytes:
    out = bytearray(len(data))
    offset = 0
    counter = 0
    while offset < len(data):
        block = hmac.new(
            enc_key, nonce + counter.to_bytes(8, "big"), hashlib.sha256
        ).digest()
        chunk = data[offset : offset + len(block)]
        for index, value in enumerate(chunk):
            out[offset + index] = value ^ block[index]
        offset += len(chunk)
        counter += 1
    return bytes(out)


def _seal(passphrase: str, payload: Mapping[str, Any]) -> dict[str, Any]:
    salt = secrets.token_bytes(SALT_BYTES)
    nonce = secrets.token_bytes(NONCE_BYTES)
    enc_key, mac_key = _derive(passphrase, salt, KDF_ITERATIONS)
    plaintext = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ciphertext = _xor_stream(enc_key, nonce, plaintext)
    header = json.dumps(
        {"version": VAULT_VERSION, "kdf": "pbkdf2-sha256", "iterations": KDF_ITERATIONS},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    tag = hmac.new(mac_key, header + salt + nonce + ciphertext, hashlib.sha256).digest()
    return {
        "version": VAULT_VERSION,
        "kdf": "pbkdf2-sha256",
        "iterations": KDF_ITERATIONS,
        "salt": _b64(salt),
        "nonce": _b64(nonce),
        "ciphertext": _b64(ciphertext),
        "tag": _b64(tag),
    }


def _open(passphrase: str, envelope: Mapping[str, Any]) -> dict[str, Any]:
    version = envelope.get("version", -1)
    if isinstance(version, bool) or not isinstance(version, int) or version != VAULT_VERSION:
        raise VaultFormatError("Unsupported vault version.")
    if envelope.get("kdf") != "pbkdf2-sha256":
        raise VaultFormatError("Unsupported vault key derivation.")
    iterations = envelope.get("iterations", 0)
    if (
        isinstance(iterations, bool)
        or not isinstance(iterations, int)
        or iterations < MIN_ITERATIONS
        or iterations > MAX_ITERATIONS
    ):
        raise VaultFormatError("Unsupported vault iteration count.")
    try:
        salt = _unb64(str(envelope["salt"]))
        nonce = _unb64(str(envelope["nonce"]))
        ciphertext = _unb64(str(envelope["ciphertext"]))
        tag = _unb64(str(envelope["tag"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise VaultFormatError("Vault file is incomplete.") from exc
    if (
        len(salt) != SALT_BYTES
        or len(nonce) != NONCE_BYTES
        or len(tag) != TAG_BYTES
    ):
        raise VaultFormatError("Vault file is malformed.")
    enc_key, mac_key = _derive(passphrase, salt, iterations)
    header = json.dumps(
        {"version": VAULT_VERSION, "kdf": "pbkdf2-sha256", "iterations": iterations},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    expected = hmac.new(mac_key, header + salt + nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(expected, tag):
        raise InvalidPassphraseError("Passphrase does not unlock this vault.")
    plaintext = _xor_stream(enc_key, nonce, ciphertext)
    try:
        payload = json.loads(plaintext.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise VaultFormatError("Vault contents could not be decoded.") from exc
    if not isinstance(payload, dict):
        raise VaultFormatError("Vault contents are not valid.")
    return payload


def _temp_prefix(path: Path) -> str:
    return f".{path.name}."


def _write_envelope(path: Path, envelope: Mapping[str, Any]) -> None:
    """Write an encrypted envelope atomically with private permissions."""

    data = json.dumps(envelope, indent=2).encode("utf-8")
    parent = path.parent
    temp = path.with_name(
        f"{_temp_prefix(path)}{os.getpid()}.{secrets.token_hex(8)}.tmp"
    )
    existed = parent.exists()
    try:
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not existed:
            try:
                os.chmod(parent, 0o700)
            except OSError:
                pass
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(temp, flags, 0o600)
        try:
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
            with os.fdopen(fd, "wb") as handle:
                fd = -1
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
        finally:
            if fd != -1:
                os.close(fd)
        os.replace(temp, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        if hasattr(os, "O_DIRECTORY"):
            try:
                dir_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
            except OSError:
                pass
    except OSError as exc:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        raise VaultError("The vault could not be saved on this device.") from exc


def empty_payload() -> dict[str, Any]:
    return {
        "records": [],
        "dsm_entries": [],
        "safety_plan": {},
        "settings": {},
        "cultural_context": {},
        "notes": "",
    }


def _normalize_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    clean = empty_payload()
    for key in ("records", "dsm_entries"):
        value = payload.get(key)
        if isinstance(value, list):
            clean[key] = [dict(item) for item in value if isinstance(item, Mapping)]
    for key in ("safety_plan", "settings", "cultural_context"):
        value = payload.get(key)
        if isinstance(value, Mapping):
            clean[key] = dict(value)
    notes = payload.get("notes")
    if isinstance(notes, str):
        clean["notes"] = notes
    return clean


class EphemeralStore:
    """In-memory session store. Never opens, creates or writes files."""

    persistent = False

    def __init__(self) -> None:
        self._payload = empty_payload()

    @property
    def mode(self) -> str:
        return "ephemeral"

    def records(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self._payload["records"])

    def add_record(self, record: Mapping[str, Any]) -> None:
        item = dict(record)
        item.setdefault("id", secrets.token_hex(8))
        item.setdefault("timestamp", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self._payload["records"].append(copy.deepcopy(item))

    def dsm_entries(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self._payload["dsm_entries"])

    def add_dsm_entry(self, entry: Mapping[str, Any]) -> None:
        item = dict(entry)
        item.setdefault("id", secrets.token_hex(8))
        item.setdefault("timestamp", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self._payload["dsm_entries"].append(copy.deepcopy(item))

    def clear_dsm_entries(self) -> None:
        self._payload["dsm_entries"] = []

    def safety_plan(self) -> dict[str, Any]:
        return copy.deepcopy(self._payload["safety_plan"])

    def set_safety_plan(self, plan: Mapping[str, Any]) -> None:
        self._payload["safety_plan"] = copy.deepcopy(dict(plan))

    def cultural_context(self) -> dict[str, Any]:
        return copy.deepcopy(self._payload["cultural_context"])

    def set_cultural_context(self, context: Mapping[str, Any]) -> None:
        self._payload["cultural_context"] = copy.deepcopy(dict(context))

    def settings(self) -> dict[str, Any]:
        return copy.deepcopy(self._payload["settings"])

    def set_settings(self, settings: Mapping[str, Any]) -> None:
        self._payload["settings"] = copy.deepcopy(dict(settings))

    def notes(self) -> str:
        return str(self._payload.get("notes") or "")

    def set_notes(self, text: str) -> None:
        self._payload["notes"] = str(text or "")

    def clear(self) -> None:
        self._payload = empty_payload()


class Vault:
    """Opt-in local encrypted vault with an explicit passphrase."""

    persistent = True

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path).expanduser() if path is not None else default_vault_path()
        self._passphrase: str | None = None
        self._payload: dict[str, Any] | None = None

    @property
    def mode(self) -> str:
        return "vault"

    @property
    def exists(self) -> bool:
        try:
            return self.path.is_file()
        except OSError:
            return False

    @property
    def unlocked(self) -> bool:
        return self._payload is not None and self._passphrase is not None

    @property
    def locked(self) -> bool:
        return not self.unlocked

    def _require_unlocked(self) -> dict[str, Any]:
        if self._payload is None or self._passphrase is None:
            raise VaultLockedError("Unlock the vault with its passphrase first.")
        return self._payload

    def create(self, passphrase: str, *, overwrite: bool = False) -> None:
        if not isinstance(passphrase, str) or len(passphrase) < MIN_PASSPHRASE_LENGTH:
            raise VaultError(
                f"Use a passphrase with at least {MIN_PASSPHRASE_LENGTH} characters."
            )
        if self.exists and not overwrite:
            raise VaultError("A vault already exists. Unlock it or wipe it first.")
        clean = empty_payload()
        envelope = _seal(passphrase, clean)
        _write_envelope(self.path, envelope)
        self._payload = clean
        self._passphrase = passphrase

    def unlock(self, passphrase: str) -> None:
        if not isinstance(passphrase, str) or not passphrase:
            raise InvalidPassphraseError("Enter the vault passphrase.")
        # A failed unlock must never leave a previous vault unlocked in memory.
        self._passphrase = None
        self._payload = None
        try:
            size = self.path.stat().st_size
            if size > MAX_VAULT_BYTES:
                raise VaultFormatError("The vault file is too large.")
            raw = self.path.read_bytes().decode("utf-8")
            envelope = json.loads(raw)
        except FileNotFoundError as exc:
            raise VaultError("No vault exists at the local vault path.") from exc
        except VaultFormatError:
            raise
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise VaultFormatError("The vault file could not be read.") from exc
        if not isinstance(envelope, dict):
            raise VaultFormatError("The vault file is not valid.")
        payload = _open(passphrase, envelope)
        self._payload = _normalize_payload(payload)
        self._passphrase = passphrase
        # Existing vaults copied from an older install may still be group/world
        # readable; tighten the file as soon as it is successfully opened.
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def lock(self) -> None:
        self._passphrase = None
        self._payload = None

    def save(self) -> None:
        payload = self._require_unlocked()
        passphrase = self._passphrase
        if passphrase is None:
            raise VaultLockedError("Unlock the vault with its passphrase first.")
        envelope = _seal(passphrase, payload)
        _write_envelope(self.path, envelope)

    def _commit(self, change: Callable[[dict[str, Any]], None]) -> None:
        payload = self._require_unlocked()
        snapshot = copy.deepcopy(payload)
        try:
            change(payload)
            self.save()
        except Exception:
            self._payload = snapshot
            raise

    def wipe(self) -> None:
        """Delete the local vault file and clear all in-memory vault data."""

        self._passphrase = None
        self._payload = None
        temps = [self.path.with_name(self.path.name + ".tmp")]
        try:
            parent = self.path.parent
            if parent.exists():
                temps.extend(parent.glob(f"{_temp_prefix(self.path)}*.tmp"))
        except OSError:
            pass
        errors: list[OSError] = []
        for target in (self.path, *temps):
            try:
                target.unlink(missing_ok=True)
            except OSError as exc:
                errors.append(exc)
        if errors:
            raise VaultError("The vault file could not be removed.") from errors[0]

    def records(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self._require_unlocked()["records"])

    def add_record(self, record: Mapping[str, Any], *, save: bool = True) -> None:
        self._require_unlocked()
        item = dict(record)
        item.setdefault("id", secrets.token_hex(8))
        item.setdefault("timestamp", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        stored = copy.deepcopy(item)

        def change(payload: dict[str, Any]) -> None:
            payload["records"].append(copy.deepcopy(stored))

        if save:
            self._commit(change)
        else:
            change(self._require_unlocked())

    def dsm_entries(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self._require_unlocked()["dsm_entries"])

    def add_dsm_entry(self, entry: Mapping[str, Any], *, save: bool = True) -> None:
        self._require_unlocked()
        item = dict(entry)
        item.setdefault("id", secrets.token_hex(8))
        item.setdefault("timestamp", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        stored = copy.deepcopy(item)

        def change(payload: dict[str, Any]) -> None:
            payload["dsm_entries"].append(copy.deepcopy(stored))

        if save:
            self._commit(change)
        else:
            change(self._require_unlocked())

    def clear_dsm_entries(self) -> None:
        self._commit(lambda payload: payload.__setitem__("dsm_entries", []))

    def safety_plan(self) -> dict[str, Any]:
        return copy.deepcopy(self._require_unlocked()["safety_plan"])

    def set_safety_plan(self, plan: Mapping[str, Any]) -> None:
        value = copy.deepcopy(dict(plan))
        self._commit(lambda payload: payload.__setitem__("safety_plan", copy.deepcopy(value)))

    def cultural_context(self) -> dict[str, Any]:
        return copy.deepcopy(self._require_unlocked()["cultural_context"])

    def set_cultural_context(self, context: Mapping[str, Any]) -> None:
        value = copy.deepcopy(dict(context))
        self._commit(lambda payload: payload.__setitem__("cultural_context", copy.deepcopy(value)))

    def settings(self) -> dict[str, Any]:
        return copy.deepcopy(self._require_unlocked()["settings"])

    def set_settings(self, settings: Mapping[str, Any], *, save: bool = True) -> None:
        value = copy.deepcopy(dict(settings))
        if save:
            self._commit(lambda payload: payload.__setitem__("settings", copy.deepcopy(value)))
        else:
            self._require_unlocked()["settings"] = copy.deepcopy(value)

    def notes(self) -> str:
        return str(self._require_unlocked().get("notes") or "")

    def set_notes(self, text: str) -> None:
        value = str(text or "")
        self._commit(lambda payload: payload.__setitem__("notes", value))
