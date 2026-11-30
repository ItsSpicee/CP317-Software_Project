"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      storage.py
Purpose:     Coordinate optional encrypted persistence and application locking.

Description:
    Preserve logical JSON records in an atomically replaced, authenticated vault.
    Key material is held only in this server module, never in Reflex state.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

from __future__ import annotations

import base64
import asyncio
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from functools import wraps
from fnmatch import fnmatchcase
import inspect
import json
import os
import re
from pathlib import Path, PurePosixPath
import secrets
from threading import Condition, RLock
import time
from uuid import uuid4

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from ..paths import USER_DATA_FOLDER, APP_ROOT

VAULT_NAME = '.nutrispoke-vault'
MARKER_NAME = '.nutrispoke-storage'
FORMAT = 1
KDF = {'algorithm': 'argon2id', 'memory_kib': 65536, 'iterations': 3, 'lanes': 4}
_depth = ContextVar('nutrispoke_storage_operation', default=0)
_services: dict[Path, Vault] = {}
_cache_clearers = []


class StorageError(RuntimeError):
    """Report storage/authentication failures without missing-file fallback."""


class LockedError(StorageError):
    """Reject personal-data access while the vault is locked or changing."""


def _json_bytes(value) -> bytes:
    """Serialize finite JSON values consistently for disk and authentication."""
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')


def _atomic(path: Path, content: bytes) -> None:
    """Flush a sibling temporary file before atomically replacing its target."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f'.{path.name}.{uuid4().hex}.tmp')
    try:
        with temporary.open('xb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _derive(password: str, salt: bytes) -> bytes:
    """Derive a 256-bit key with bounded Argon2id settings and a public salt."""
    if not isinstance(password, str) or not password or len(password) > 1024:
        raise StorageError('Enter a password of at most 1,024 characters.')
    return Argon2id(salt=salt, length=32, iterations=KDF['iterations'],
                    lanes=KDF['lanes'], memory_cost=KDF['memory_kib']).derive(password.encode('utf-8'))


class Vault:
    """Own one local installation's data, key, and operation coordinator."""

    def __init__(self, root: Path):
        """Create a locked service without reading or changing personal records."""
        self.root = root.resolve()
        self.path = self.root / VAULT_NAME
        self.marker = self.root / MARKER_NAME
        self.mutex = RLock()
        self.condition = Condition(self.mutex)
        self.active = 0
        self.transitioning = False
        self.epoch = 0
        self.key: bytes | None = None
        self.records: dict | None = None
        self.header: dict | None = None
        self.revision = None
        self.failed_unlocks = 0
        self.retry_after = 0.0

    def _envelope(self) -> dict | None:
        """Read bounded-format metadata, refusing missing or damaged vaults."""
        if self.marker.exists() and self.marker.read_bytes() == b'NutriSpoke reset incomplete\n':
            raise StorageError('Data reset is incomplete. Erase data again to finish.')
        if not self.path.exists():
            if self.marker.exists():
                raise StorageError('Saved data is missing. Restore your vault backup or erase data to start over.')
            return None
        try:
            envelope = json.loads(self.path.read_bytes())
            if envelope['format'] != FORMAT or type(envelope['encrypted']) is not bool:
                raise ValueError()
            if envelope['encrypted']:
                if type(envelope['cleanup_pending']) is not bool:
                    raise ValueError()
                if envelope['kdf'] != KDF or len(base64.b64decode(envelope['salt'], validate=True)) != 16:
                    raise ValueError()
                if len(base64.b64decode(envelope['nonce'], validate=True)) != 12:
                    raise ValueError()
                base64.b64decode(envelope['ciphertext'], validate=True)
            elif not isinstance(envelope['records'], dict):
                raise ValueError()
            return envelope
        except (ValueError, KeyError, TypeError, UnicodeError) as exc:
            raise StorageError('Saved data or encryption settings are damaged. Restore a backup or erase data to start over.') from exc

    def status(self) -> dict:
        """Return only nonsecret security status, including recovery errors."""
        with self.mutex:
            try:
                envelope = self._envelope()
                encrypted = bool(envelope and envelope['encrypted'])
                return {'enabled': encrypted, 'locked': encrypted and self.key is None,
                        'changing': self.transitioning, 'epoch': self.epoch,
                        'error': ('Plaintext cleanup is pending. Unlock to finish it before sharing the data folder.'
                                  if encrypted and envelope['cleanup_pending'] else '')}
            except (StorageError, OSError):
                return {'enabled': True, 'locked': True, 'changing': self.transitioning,
                        'epoch': self.epoch, 'error': 'Saved data cannot be opened. Restore a backup or erase data to start over.'}

    def _key_for(self, path: Path) -> str:
        """Constrain every logical record path to this installation's root."""
        try:
            relative = path.resolve().relative_to(self.root)
        except ValueError as exc:
            raise StorageError('Saved data must remain inside User Data.') from exc
        if relative.suffix != '.json':
            raise StorageError('Only application JSON records belong in the vault.')
        return relative.as_posix()

    def _signature(self):
        """Identify external file replacements so cached decrypted data is not reused."""
        try:
            stat = self.path.stat()
            return (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)
        except FileNotFoundError:
            return None

    def _load(self):
        """Load the current dataset or fail closed when encryption is locked."""
        if self.transitioning and not _depth.get():
            raise LockedError('Data security is changing. Please wait.')
        signature = self._signature()
        if signature == self.revision and self.records is not None:
            if self.header and self.header['encrypted'] and self.key is None:
                raise LockedError('Unlock NutriSpoke to access saved data.')
            return self.records
        envelope = self._envelope()
        if envelope is None:
            return None
        if envelope['encrypted']:
            if self.key is None:
                raise LockedError('Unlock NutriSpoke to access saved data.')
            records = self._decrypt(envelope, self.key)
        else:
            records = envelope['records']
        self._validate_records(records)
        self.records, self.header, self.revision = records, envelope, signature
        return records

    @staticmethod
    def _validate_records(records):
        """Reject invalid logical paths before any record can be exposed."""
        if not isinstance(records, dict):
            raise StorageError('Saved data must contain a record mapping.')
        for name in records:
            path = PurePosixPath(name)
            if not name or path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name or path.suffix != '.json':
                raise StorageError('Saved data contains an invalid record path.')

    @staticmethod
    def _decrypt(envelope, key):
        """Authenticate the complete dataset and public format/KDF metadata."""
        metadata = {name: envelope[name] for name in ('format', 'encrypted', 'kdf', 'salt', 'cleanup_pending')}
        try:
            plain = AESGCM(key).decrypt(base64.b64decode(envelope['nonce']),
                                       base64.b64decode(envelope['ciphertext']), _json_bytes(metadata))
            return json.loads(plain)
        except (InvalidTag, ValueError, UnicodeError) as exc:
            raise StorageError('Incorrect password or damaged encrypted data.') from exc

    def _commit(self, records, *, key=None, salt=None, cleanup_pending=False):
        """Replace the whole dataset atomically; failures preserve the prior version."""
        self._validate_records(records)
        if key is not None:
            metadata = {'format': FORMAT, 'encrypted': True, 'kdf': KDF,
                        'salt': base64.b64encode(salt).decode('ascii'),
                        'cleanup_pending': cleanup_pending}
            nonce = secrets.token_bytes(12)
            ciphertext = AESGCM(key).encrypt(nonce, _json_bytes(records), _json_bytes(metadata))
            envelope = {**metadata, 'nonce': base64.b64encode(nonce).decode('ascii'),
                        'ciphertext': base64.b64encode(ciphertext).decode('ascii')}
            # Verify staged output before its single atomic commit point.
            if self._decrypt(envelope, key) != records:
                raise StorageError('Encrypted data verification failed.')
        else:
            envelope = {'format': FORMAT, 'encrypted': False, 'records': records}
        _atomic(self.path, _json_bytes(envelope))
        self.records, self.header, self.revision = records, envelope, self._signature()
        # Marker detects accidental deletion of the active vault. Presence of the
        # vault itself also fails closed if interruption occurs before this write.
        if not self.marker.exists():
            _atomic(self.marker, b'NutriSpoke managed storage v1\n')

    def _persist(self, records):
        """Save in the currently committed mode without exposing plaintext temps."""
        envelope = self.header or self._envelope()
        encrypted = envelope and envelope['encrypted']
        self._commit(records, key=self.key if encrypted else None,
                     salt=base64.b64decode(envelope['salt']) if encrypted else None)

    def _legacy_files(self):
        """Enumerate confined legacy files, refusing symlink escapes."""
        paths = list(self.root.rglob('*.json')) if self.root.exists() else []
        for path in paths:
            self._key_for(path)
            if path.is_symlink():
                raise StorageError('Remove linked user-data files before changing encryption.')
        return paths

    def _cleanup_legacy(self):
        """Finish removing superseded plaintext, including after interrupted migration."""
        for path in self._legacy_files():
            path.unlink(missing_ok=True)
        for path in self.root.rglob('*.tmp'):
            if re.fullmatch(r'\..+\.json\.[0-9a-f]{32}\.tmp|\.\.nutrispoke-(vault|storage)\.[0-9a-f]{32}\.tmp', path.name):
                if path.is_symlink() or not path.resolve().is_relative_to(self.root):
                    raise StorageError('A temporary data file points outside User Data.')
                path.unlink(missing_ok=True)
        # Reflex previously persisted personal browser state under .states.
        # The app now uses memory-only state; remove old files before reporting
        # successful protection. Never follow links out of these known folders.
        if self.root == (APP_ROOT / 'User Data').resolve():
            for directory in (APP_ROOT / '.states', APP_ROOT.parent / '.states'):
                if directory.is_symlink():
                    raise StorageError('Remove linked .states folders before enabling encryption.')
                if directory.exists():
                    cache_root = directory.resolve()
                    for path in directory.rglob('*'):
                        if path.is_symlink() or not path.resolve().is_relative_to(cache_root):
                            raise StorageError('State cache contains a linked path; cleanup is blocked.')
                    for path in directory.rglob('*'):
                        if path.is_file():
                            path.unlink()

    @contextmanager
    def operation(self):
        """Keep background operations alive until all their updates have finished."""
        nested = _depth.get()
        with self.condition:
            if not nested:
                status = self.status()
                if status['locked'] or status['changing']:
                    raise LockedError('Unlock the app or wait for the security operation to finish.')
                self.active += 1
            token = _depth.set(nested + 1)
        try:
            yield
        finally:
            _depth.reset(token)
            if not nested:
                with self.condition:
                    self.active -= 1
                    self.condition.notify_all()

    def begin_transition(self):
        """Block new operations before waiting for work already in flight."""
        with self.condition:
            if self.transitioning:
                raise StorageError('Another data-security operation is already running.')
            self.transitioning = True

    def end_transition(self):
        """Release the global barrier after client state has also been cleared."""
        with self.condition:
            self.transitioning = False
            self.condition.notify_all()

    def change(self, action, password='', *, prepared=False):
        """Wait for active work, then migrate, lock, unlock, or erase the dataset."""
        if not prepared:
            self.begin_transition()
        try:
            with self.condition:
                self.condition.wait_for(lambda: self.active == 0)
                if action == 'reset':
                    self._reset()
                elif action == 'lock':
                    if not self.status()['enabled']:
                        raise StorageError('Encryption is not enabled.')
                    self.key = self.records = self.header = None
                elif action == 'unlock':
                    self._unlock(password)
                elif action == 'enable':
                    self._enable(password)
                elif action == 'disable':
                    self._disable(password)
                else:
                    raise StorageError('Unknown data-security operation.')
                self.epoch += 1
        finally:
            clear_caches()
            if not prepared:
                self.end_transition()

    def _unlock(self, password):
        """Authenticate a candidate password and finish pending plaintext cleanup."""
        if time.monotonic() < self.retry_after:
            raise StorageError('Wait a few seconds before trying another password.')
        envelope = self._envelope()
        if not envelope or not envelope['encrypted']:
            raise StorageError('Encryption is not enabled.')
        candidate = _derive(password, base64.b64decode(envelope['salt']))
        try:
            records = self._decrypt(envelope, candidate)
            self._validate_records(records)
            self._cleanup_legacy()
            if envelope['cleanup_pending']:
                self._commit(records, key=candidate, salt=base64.b64decode(envelope['salt']))
                envelope = self.header
        except Exception:
            self.failed_unlocks += 1
            self.retry_after = time.monotonic() + min(30, 2 ** min(self.failed_unlocks - 1, 5))
            raise
        self.key, self.records, self.header = candidate, records, envelope
        self.revision = self._signature()
        self.failed_unlocks = 0
        self.retry_after = 0

    def _enable(self, password):
        """Commit encrypted records first, then remove obsolete plaintext files."""
        if len(password) < 5:
            raise StorageError('Use a password or passphrase of at least 5 characters.')
        envelope = self._envelope()
        if envelope and envelope['encrypted']:
            raise StorageError('Encryption is already enabled.')
        salt = secrets.token_bytes(16)
        candidate = _derive(password, salt)
        records = envelope['records'] if envelope else {
            self._key_for(path): json.loads(path.read_bytes()) for path in self._legacy_files()
            if not re.fullmatch(r'\..+\.[0-9a-f]{32}\.tmp\.json', path.name)
        }
        self._commit(records, key=candidate, salt=salt, cleanup_pending=True)
        try:
            self._cleanup_legacy()
            self._commit(records, key=candidate, salt=salt)
        except Exception:
            self.key = self.records = self.header = None
            raise StorageError('Data was encrypted, but old plaintext cleanup failed. Unlock to retry cleanup; do not share the data folder.') from None
        self.key = candidate

    def _disable(self, password):
        """Authenticate again, then atomically replace ciphertext with plaintext."""
        self._unlock(password)
        self._commit(deepcopy(self.records))
        self.key = None

    def _reset(self):
        """Remove all managed and legacy data, keeping a failure marker until done."""
        self.root.mkdir(parents=True, exist_ok=True)
        # Commit a fail-closed reset marker before deleting any personal files.
        _atomic(self.marker, b'NutriSpoke reset incomplete\n')
        self.key = self.records = self.header = None
        self._cleanup_legacy()
        self.path.unlink(missing_ok=True)
        self.marker.unlink(missing_ok=True)
        self.revision = None
        self.failed_unlocks = 0
        self.retry_after = 0


def service(root: Path | None = None) -> Vault:
    """Return the server-only vault service for an installation or isolated test."""
    root = (root or USER_DATA_FOLDER).resolve()
    if root not in _services:
        _services[root] = Vault(root)
    return _services[root]


def _owner(path):
    """Find a registered owner without changing unrelated fixture filesystem paths."""
    path = Path(path).resolve()
    service()
    for root, owner in sorted(_services.items(), key=lambda item: len(item[0].parts), reverse=True):
        if path.is_relative_to(root):
            return owner
    return None


def read_json(path: Path):
    """Read a logical JSON record, decrypting only inside server memory."""
    owner = _owner(path)
    if owner is None:
        return json.loads(path.read_text(encoding='utf-8'))
    with owner.mutex:
        records = owner._load()
        if records is None:
            return json.loads(path.read_text(encoding='utf-8'))
        key = owner._key_for(path)
        if key not in records:
            raise FileNotFoundError(path)
        return deepcopy(records[key])


def write_json(path: Path, data):
    """Save a logical record atomically in the active plaintext or encrypted mode."""
    owner = _owner(path)
    if owner is None:
        _atomic(path, _json_bytes(data))
        return
    with owner.mutex:
        records = owner._load()
        if records is None:
            owner._key_for(path)
            _atomic(path, _json_bytes(data))
        else:
            updated = deepcopy(records)
            updated[owner._key_for(path)] = deepcopy(data)
            owner._persist(updated)


def exists(path: Path) -> bool:
    """Check logical existence without bypassing the storage lock."""
    owner = _owner(path)
    if owner is None:
        return path.exists()
    with owner.mutex:
        records = owner._load()
        return path.exists() if records is None else owner._key_for(path) in records


def delete(path: Path):
    """Remove one logical record while preserving atomic vault saves."""
    owner = _owner(path)
    if owner is None:
        path.unlink(missing_ok=True)
        return
    with owner.mutex:
        records = owner._load()
        if records is None:
            owner._key_for(path)
            path.unlink(missing_ok=True)
        elif owner._key_for(path) in records:
            updated = deepcopy(records)
            del updated[owner._key_for(path)]
            owner._persist(updated)


def glob(folder: Path, pattern: str) -> list[Path]:
    """List logical JSON paths in both legacy folders and managed vaults."""
    owner = _owner(folder)
    if owner is None:
        return sorted(folder.glob(pattern))
    with owner.mutex:
        records = owner._load()
        if records is None:
            return sorted(folder.glob(pattern))
        base = folder.resolve().relative_to(owner.root)
        result = []
        for name in records:
            relative = PurePosixPath(name)
            try:
                child = relative.relative_to(base.as_posix()) if base.parts else relative
            except ValueError:
                continue
            if len(child.parts) == len(PurePosixPath(pattern).parts) and child.match(pattern):
                result.append(owner.root / name)
        return sorted(result)


def signature(path: Path):
    """Return a cache token for a logical record, including security transitions."""
    owner = _owner(path)
    if owner is not None:
        with owner.mutex:
            records = owner._load()
            if records is not None:
                return (owner.epoch, *owner._signature()) if owner._key_for(path) in records else None
    try:
        stat = path.stat()
        return (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)
    except FileNotFoundError:
        return None


def manifest(folder: Path, pattern: str) -> tuple:
    """Build history cache metadata without statting every logical vault record."""
    owner = _owner(folder)
    if owner is not None:
        with owner.mutex:
            records = owner._load()
            if records is not None:
                token = (owner.epoch, *owner._signature())
                return tuple((path.name, token) for path in glob(folder, pattern))
    try:
        with os.scandir(folder) as entries:
            result = []
            for entry in entries:
                if entry.is_file() and fnmatchcase(entry.name, pattern):
                    stat = entry.stat()
                    result.append((entry.name, (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)))
            return tuple(sorted(result))
    except FileNotFoundError:
        return ()


def clear_caches():
    """Discard all registered decrypted report and record-index caches."""
    for clear in _cache_clearers:
        clear()


async def run_in_thread(fn):
    """Carry an in-flight operation's context into its worker thread."""
    return await asyncio.to_thread(fn)


def operation(fn):
    """Coordinate synchronous, coroutine, and async-generator work with locking."""
    if inspect.isasyncgenfunction(fn):
        @wraps(fn)
        async def stream(*args, **kwargs):
            with service().operation():
                async for update in fn(*args, **kwargs):
                    yield update
        return stream
    if inspect.iscoroutinefunction(fn):
        @wraps(fn)
        async def coroutine(*args, **kwargs):
            with service().operation():
                return await fn(*args, **kwargs)
        return coroutine
    @wraps(fn)
    def call(*args, **kwargs):
        with service().operation():
            return fn(*args, **kwargs)
    return call
