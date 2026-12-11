"""Tamper-evident audit log for every operation that changes physical state.

Flashing already refused to start without a writable log. The same guarantee now
covers serial writes, GPIO changes, and any actuation added later, because the
first question after an incident on real equipment is what moved, when, and with
what value.

Records are chained: each line carries the SHA-256 of the line before it.
Verification detects edits that break this internal chain. Without an external
trusted checkpoint it cannot detect tail truncation, deletion of the entire log,
or a rewrite with recomputed hashes by a process that can write the file.

Payload *contents* are deliberately not stored. A serial write records its length
and a SHA-256 of the bytes, which is enough to confirm or refute "this exact
command was sent" without turning the log into a plaintext record of everything
the user's devices ever received.

Every Claude Code session starts its own MCP server, so several processes can
append to the same log. Each append holds an exclusive `flock` on the file and
reads the chain head under it, so concurrent writers extend one chain instead of
forking it.
"""

from __future__ import annotations

import fcntl
import json
import os
import threading
import time
from hashlib import sha256
from pathlib import Path
from typing import Any

from . import errors
from .config import STATE_DIR
from .errors import ToolError

LOG_NAME = "audit.log"
GENESIS = "0" * 64
_DUMP = {"separators": (",", ":"), "sort_keys": True}

_lock = threading.Lock()


class _Chain:
    """The tail of the log, cached so appending does not re-read the whole file.

    The cache is keyed by the file's identity and size, so an append from another
    process -- or pointing STATE_DIR somewhere else -- invalidates it instead of
    chaining a new record onto a stale hash.
    """

    def __init__(self) -> None:
        self.head: str | None = None
        self.key: tuple[Path, int, int, int] | None = None

    def tail(self, path: Path, st: os.stat_result) -> str:
        key = (path, st.st_dev, st.st_ino, st.st_size)
        if self.head is None or self.key != key:
            self.head = _read_head(path)
        return self.head

    def advance(self, path: Path, digest: str, st: os.stat_result) -> None:
        self.head = digest
        self.key = (path, st.st_dev, st.st_ino, st.st_size)

    def reset(self) -> None:
        """Forget the cached head, as a fresh process would."""
        self.head = None
        self.key = None


_chain = _Chain()


def log_path() -> Path:
    return STATE_DIR / LOG_NAME


def _line_hash(previous: str, body: str) -> str:
    return sha256(f"{previous}\n{body}".encode()).hexdigest()


def _read_head(path: Path) -> str:
    """Recover the chain head from disk so a restart continues the same chain."""
    head = GENESIS
    try:
        # Bytes, decoded per line: one damaged byte must not make every audited
        # tool fail with a UnicodeDecodeError.
        with path.open("rb") as handle:
            for raw in handle:
                stripped = raw.strip()
                if not stripped:
                    continue
                try:
                    head = json.loads(stripped.decode("utf-8"))["hash"]
                except (ValueError, KeyError, TypeError, RecursionError):
                    # A truncated or edited tail must not silently restart the
                    # chain: keep the last good hash so verify() still reports
                    # the damage rather than accepting a fresh genesis.
                    continue
    except FileNotFoundError:
        return GENESIS
    return head if isinstance(head, str) else GENESIS


def record(event: str, **fields: Any) -> str:
    """Append one chained record. Raises OSError if the log cannot be written."""
    with _lock:
        path = log_path()
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        os.chmod(STATE_DIR, 0o700)

        # Read access too: the last byte is checked before appending.
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "ab+") as handle:
            os.chmod(path, 0o600)
            # Held until the file is closed: another server process appending
            # between our read of the head and our write would fork the chain.
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)

            size = os.fstat(handle.fileno()).st_size
            if size and os.pread(handle.fileno(), 1, size - 1) != b"\n":
                # A write cut off mid-line (power loss, full disk) would otherwise
                # glue this record onto the broken one and hide it from verify().
                handle.write(b"\n")
            previous = _chain.tail(path, os.fstat(handle.fileno()))
            payload = {"at": time.time(), "event": event, "pid": os.getpid(), "prev": previous, **fields}
            digest = _line_hash(previous, json.dumps(payload, **_DUMP))

            handle.write((json.dumps({**payload, "hash": digest}, **_DUMP) + "\n").encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
            _chain.advance(path, digest, os.fstat(handle.fileno()))

        return digest


def require(event: str, action: str, **fields: Any) -> None:
    """Record, or refuse the operation outright.

    Called before anything that moves hardware: an unauditable actuation is worse
    than a refused one.
    """
    try:
        record(event, **fields)
    except OSError as exc:
        raise ToolError(
            errors.AUDIT_LOG_FAILED,
            f"Refusing to {action} because the audit log is unavailable.",
            f"Fix permissions for {log_path()} and try again.",
        ) from exc
    except ValueError as exc:
        raise ToolError(
            errors.AUDIT_LOG_FAILED,
            f"Refusing to {action} because the audit log cannot be read.",
            f"Run audit_status to see the damaged record, then move {log_path()} aside "
            "(keep it as evidence) so a new log starts.",
        ) from exc


def note(event: str, **fields: Any) -> None:
    """Record the outcome of an operation that has already happened.

    The actuation cannot be undone at this point, so a failure here is reported
    by the caller rather than raised over the result the user needs to see.
    """
    record(event, **fields)


def payload_digest(payload: bytes) -> str:
    return sha256(payload).hexdigest()


def verify(path: Path | None = None) -> dict[str, Any]:
    """Walk the chain and report the first record that does not follow."""
    target = path or log_path()
    previous = GENESIS
    count = 0

    try:
        handle = target.open("rb")
    except FileNotFoundError:
        return {"ok": True, "records": 0, "path": str(target)}

    with handle:
        for number, raw_bytes in enumerate(handle, start=1):
            try:
                raw = raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                # A tampered or corrupted byte is a break in the chain, not a crash.
                return _broken(target, count, number, "record is not valid UTF-8")
            stripped = raw.strip()
            if not stripped:
                continue
            try:
                entry = json.loads(stripped)
                digest = entry.pop("hash") if isinstance(entry, dict) else None
            except (ValueError, KeyError):
                digest = None
            if not isinstance(digest, str):
                return _broken(target, count, number, "record is not a chained JSON object")
            if entry.get("prev") != previous or _line_hash(previous, json.dumps(entry, **_DUMP)) != digest:
                return _broken(target, count, number, "record does not follow the one before it")
            previous = digest
            count += 1

    return {"ok": True, "records": count, "path": str(target)}


def _broken(target: Path, count: int, line: int, reason: str) -> dict[str, Any]:
    return {
        "ok": False,
        "records": count,
        "broken_at_line": line,
        "reason": reason,
        "path": str(target),
    }
