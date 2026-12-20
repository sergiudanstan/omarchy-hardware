"""Back up and restore the whole flash of an ESP32, with esptool.

Before a probe or an experiment overwrites a board, its current firmware can be
saved and put back later. ESP32 boards only: the ROM bootloader can read its own
flash, esptool ships with the Arduino ESP32 core, and the ROM cannot be
overwritten, so a failed restore can always be retried.

Identity comes from the chip's factory MAC address, read by esptool, not from
the USB bridge: CP210x bridges often all report serial "0001". A restore writes
only when the MAC of the connected chip equals the backup's.

Identity and flash access belong to one device session. A backup is filed under
the MAC that the read itself reported, and is discarded if that differs from the
pre-check or the USB device re-enumerated. A restore opens the tty once and
keeps that file descriptor pinned across both the MAC check (--after no-reset)
and the write (--before no-reset) via /dev/fd/<fd>: the kernel cannot reassign
the tty while it is held open, a disconnect hangs up the descriptor so the
write cannot reach another board, and a chip swapped behind the same bridge is
running its firmware and cannot sync without a reset.

Backups are stored per chip MAC under the journal directory, 0600, the last KEEP
per chip. Keying on the USB adapter would let two boards behind identical CP210x
bridges share a folder, and pruning one would delete the other's backups. Every
call is a fixed argv: esptool's absolute path, a validated port and fixed verbs.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import errors, journal
from .errors import ToolError

# The esptool runner lives in espchip; these are the pieces backup uses.
from .espchip import (
    CONTINUE_SESSION,
    _esptool,
    _failed,
    _identity,
    identify,
    identify_and_hold,
    open_pinned,
    usb_instance,
)

KEEP = 3
# A 32 MB flash at 460800 baud takes well over ten minutes to read.
READ_TIMEOUT = 1800
# USB-serial bridges put a CP210x/CH340/FTDI/PL2303 serial number, often a shared
# "0001", in front of the chip. The live chip MAC distinguishes their targets.
UART_BRIDGE_VIDS = frozenset({"10c4", "1a86", "0403", "067b"})
BACKUP_ID = re.compile(r"\d{8}-\d{6}-[0-9a-f]{12}")
MAC_TEXT = re.compile(r"[0-9a-f]{2}(?::[0-9a-f]{2}){5,7}")


def is_esp(board: dict[str, Any], fingerprinted: bool) -> bool:
    fqbn = board.get("suggested_fqbn") or ""
    return fingerprinted or fqbn.startswith("esp32:") or "esp32" in (board.get("board_type") or "")


def behind_uart_bridge(board: dict[str, Any]) -> bool:
    return (board.get("vid") or "").lower() in UART_BRIDGE_VIDS


def backups_root() -> Path:
    return journal.journal_dir() / "esp-backups"


def _dir(mac: str) -> Path:
    if not MAC_TEXT.fullmatch(mac):
        raise ToolError(errors.ARTIFACT_INVALID, "A backup names an invalid chip MAC.")
    return backups_root() / mac.replace(":", "")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _replaced(port: str) -> ToolError:
    return ToolError(
        errors.BOARD_MISMATCH,
        f"The board on {port} changed during the operation, so nothing was stored or written.",
        "Keep the board connected and call it again.",
    )


def create(port: str) -> dict[str, Any]:
    # A quick check first, so a wrong or missing chip fails before a long read.
    expected = identify(port)
    instance = usb_instance(port)
    root = backups_root()
    root.mkdir(parents=True, exist_ok=True)
    os.chmod(root, 0o700)
    temp = root / f".reading-{os.getpid()}.bin"
    try:
        result = _esptool(port, "read-flash", "--no-progress", "0", "ALL", str(temp), timeout=READ_TIMEOUT)
        if result.returncode != 0 or not temp.is_file():
            raise _failed(result, "read the flash")
        # The chip this image came from is the one the read session connected to.
        chip = _identity(result)
        if chip["mac"] != expected["mac"] or usb_instance(port) != instance:
            raise _replaced(port)
        directory = _dir(chip["mac"])
        directory.mkdir(mode=0o700, exist_ok=True)
        os.chmod(temp, 0o600)
        digest = _sha256(temp)
        backup_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{digest[:12]}"
        target = directory / f"{backup_id}.bin"
        os.replace(temp, target)
    finally:
        # A timeout or a failed read leaves a partial image the size of the flash.
        temp.unlink(missing_ok=True)
    meta = {"backup_id": backup_id, "mac": chip["mac"], "chip": chip["chip"], "bytes": target.stat().st_size,
            "sha256": digest, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    meta_path = directory / f"{backup_id}.json"
    meta_path.write_text(json.dumps(meta, indent=1))
    os.chmod(meta_path, 0o600)
    for old in list_backups(chip["mac"])[KEEP:]:
        (directory / f"{old['backup_id']}.bin").unlink(missing_ok=True)
        (directory / f"{old['backup_id']}.json").unlink(missing_ok=True)
    return meta


def list_backups(mac: str | None = None) -> list[dict[str, Any]]:
    """Stored backups, newest first; only those of one chip when mac is given."""
    root = backups_root()
    directories = [_dir(mac)] if mac else sorted(root.iterdir()) if root.is_dir() else []
    backups = []
    for directory in directories:
        for meta_path in directory.glob("*.json") if directory.is_dir() else []:
            try:
                meta = json.loads(meta_path.read_text())
            except (OSError, ValueError):
                continue
            # The folder is the chip: a record that claims another MAC is ignored.
            if (isinstance(meta, dict) and BACKUP_ID.fullmatch(str(meta.get("backup_id", "")))
                    and str(meta.get("mac", "")).replace(":", "") == directory.name):
                backups.append(meta)
    return sorted(backups, key=lambda meta: meta["backup_id"], reverse=True)


def load(backup_id: str) -> tuple[dict[str, Any], Path]:
    if not isinstance(backup_id, str) or not BACKUP_ID.fullmatch(backup_id):
        raise ToolError(errors.INVALID_ARGUMENT, f"{backup_id!r} is not a backup id.", "Call firmware_backups.")
    meta = next((m for m in list_backups() if m["backup_id"] == backup_id), None)
    image = _dir(meta["mac"]) / f"{backup_id}.bin" if meta else None
    if meta is None or image is None or not image.is_file() or image.is_symlink():
        raise ToolError(errors.ARTIFACT_INVALID, f"Backup {backup_id} is not stored.", "Call firmware_backups.")
    if _sha256(image) != meta["sha256"]:
        raise ToolError(errors.ARTIFACT_INVALID, f"Backup {backup_id} no longer matches its checksum.")
    return meta, image


def restore(port: str, meta: dict[str, Any], image: Path,
            before_write: Callable[[], None] | None = None,
            *, usb_jtag: bool = False) -> dict[str, Any]:
    with open_pinned(port) as pinned:
        chip = identify_and_hold(pinned.fd_path, pass_fds=(pinned.fd,), usb_jtag=usb_jtag)
        if chip["mac"] != meta["mac"]:
            raise ToolError(
                errors.BOARD_MISMATCH,
                f"The chip on {port} is {chip['mac']}, but backup {meta['backup_id']} came from {meta['mac']}.",
                "A backup is only written back to the chip it was read from.",
            )
        if not pinned.is_alive():
            raise _replaced(port)
        if before_write is not None:
            before_write()
        # Checked again after the budget and audit step, right before esptool writes.
        if not pinned.is_alive():
            raise _replaced(port)
        # Same open device descriptor (/dev/fd/<fd>) and same ROM bootloader session:
        # no pathname re-open and no reset, so only the verified chip can answer.
        result = _esptool(
            pinned.fd_path, "write-flash", "0x0", str(image),
            timeout=READ_TIMEOUT, options=CONTINUE_SESSION, pass_fds=(pinned.fd,),
        )
        if result.returncode != 0:
            raise _failed(result, "write the flash")
    return {"backup_id": meta["backup_id"], "mac": chip["mac"], "bytes": meta["bytes"]}
