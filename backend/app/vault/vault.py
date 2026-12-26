"""Encrypted, in-memory, per-session placeholder store with TTL (FR-11..13, SEC-1)."""
import hashlib
import hmac
import os
import threading
import time
from collections import defaultdict
from typing import Callable

from cryptography.fernet import Fernet


class Vault:
    def __init__(self, ttl_seconds: int, clock: Callable[[], float] = time.monotonic) -> None:
        self.ttl = ttl_seconds
        self.clock = clock
        self._fernet = Fernet(Fernet.generate_key())
        self._mac_key = os.urandom(32)
        self._entries: dict[str, tuple[bytes, float, bytes]] = {}  # placeholder -> (cipher, expiry, digest)
        self._by_digest: dict[bytes, str] = {}
        self._counters: defaultdict[str, int] = defaultdict(int)  # never reused, even after expiry
        self._lock = threading.RLock()

    def digest(self, value: str) -> bytes:
        return hmac.new(self._mac_key, value.encode(), hashlib.sha256).digest()

    def put(self, label: str, value: str, reserved: frozenset[str] = frozenset()) -> str:
        with self._lock:
            self.purge()
            digest = self.digest(value)
            expiry = self.clock() + self.ttl
            existing = self._by_digest.get(digest)
            if existing and existing not in reserved:
                cipher = self._entries[existing][0]
                self._entries[existing] = (cipher, expiry, digest)
                return existing
            while True:
                self._counters[label] += 1
                placeholder = f"<{label}_{self._counters[label]}>"
                if placeholder not in reserved:
                    break
            self._entries[placeholder] = (self._fernet.encrypt(value.encode()), expiry, digest)
            self._by_digest[digest] = placeholder
            return placeholder

    def get(self, placeholder: str) -> str | None:
        with self._lock:
            self.purge()
            entry = self._entries.get(placeholder)
            return self._fernet.decrypt(entry[0]).decode() if entry else None

    def purge(self) -> None:
        with self._lock:
            now = self.clock()
            for placeholder, (_, expiry, digest) in list(self._entries.items()):
                if expiry <= now:
                    del self._entries[placeholder]
                    if self._by_digest.get(digest) == placeholder:
                        del self._by_digest[digest]

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._by_digest.clear()

    def __len__(self) -> int:
        with self._lock:
            self.purge()
            return len(self._entries)
