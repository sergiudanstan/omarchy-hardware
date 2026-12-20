"""Validated ESP chip identity from esptool v5, shared by probes and backups."""

from __future__ import annotations

import os
import re
import select
import stat
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import errors, flash
from .errors import ToolError
from .ids import ESP_CHIP_FQBNS

BAUD = "460800"
MAC = re.compile(r"^MAC:\s*([0-9a-f]{2}(?::[0-9a-f]{2}){5}(?:(?::[0-9a-f]{2}){2})?)\s*$", re.I | re.M)
CHIP = re.compile(r"^(?:Chip is|Chip type:)\s*([^\r\n]+)", re.M)
# esptool's own chip family name (CHIP_NAME), printed when it connects. The
# "Chip type" detail varies by package and revision (ESP32-S3R8, ESP8685, ...).
CONNECTED = re.compile(r"^Connected to (ESP32(?:-[A-Z0-9]+)?) on ", re.M)
# Package names of the "Chip type" line that are not prefixed with their family.
DETAIL_FAMILIES = (("ESP8685", "ESP32-C3"), ("ESP8686", "ESP32-C3"), ("ESP8684", "ESP32-C2"))
DETAIL = re.compile(r"[A-Za-z0-9 ()._/-]{1,120}")
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def esptool_path() -> str:
    configured = os.environ.get("OMARCHY_HARDWARE_ESPTOOL")
    data = os.environ.get("OMARCHY_HARDWARE_ARDUINO_DATA")
    if data and not os.path.isabs(data):
        raise ToolError(errors.CONFIG_ERROR, "OMARCHY_HARDWARE_ARDUINO_DATA must be an absolute path.")
    if configured:
        if not os.path.isabs(configured):
            raise ToolError(errors.CONFIG_ERROR, "OMARCHY_HARDWARE_ESPTOOL must be an absolute path.")
        candidates = [Path(configured)]
    else:
        root = Path(data or Path.home() / ".arduino15")
        versions = []
        for path in root.glob("packages/esp32/tools/esptool_py/*/esptool"):
            match = VERSION.fullmatch(path.parent.name)
            if match and int(match[1]) >= 5:
                versions.append((tuple(map(int, match.groups())), path))
        candidates = [path for _, path in sorted(versions, reverse=True)]
    for path in candidates:
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
    raise ToolError(errors.TOOL_MISSING, "esptool v5 or newer was not found.",
                    "Install the ESP32 core (it ships esptool), or set OMARCHY_HARDWARE_ESPTOOL to esptool v5+.")


def _esptool(port: str, *args: str, timeout: int = 60, options: tuple[str, ...] = ("--baud", BAUD),
             pass_fds: tuple[int, ...] = ()) -> subprocess.CompletedProcess:
    argv = [esptool_path(), "--port", port, *options, *args]
    try:
        if pass_fds:
            return flash.run_group(argv, timeout, pass_fds=pass_fds)
        return flash.run_group(argv, timeout)
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise ToolError(errors.SERIAL_ERROR, "esptool failed or timed out.",
                        "Hold BOOT while it connects, then retry.") from exc


def _failed(result: subprocess.CompletedProcess, what: str) -> ToolError:
    # Do not echo device-controlled stderr as instructions in an error hint.
    return ToolError(errors.SERIAL_ERROR, f"esptool could not {what}.",
                     "Hold BOOT while it connects, then retry.")


def _identity(result: subprocess.CompletedProcess) -> dict[str, str]:
    text = result.stdout or ""
    if result.returncode != 0:
        raise _failed(result, "identify the chip")
    chip = CHIP.search(text)
    detail = chip[1].strip() if chip else ""
    if not DETAIL.fullmatch(detail):
        raise ToolError(errors.UNSUPPORTED_OPERATION, "esptool did not report a supported ESP32 chip.")
    name = detail.split(" ", 1)[0]
    connected = CONNECTED.search(text)
    family = connected[1] if connected and connected[1] in ESP_CHIP_FQBNS else None
    if family is None:
        family = name if name in ESP_CHIP_FQBNS else None
    if family is None:
        family = next((fam for prefix, fam in DETAIL_FAMILIES if name.startswith(prefix)), None)
    if family is None:
        # ESP32-S3R8 -> ESP32-S3; the longest family first, so ESP32-C3 is not read as ESP32.
        family = next((fam for fam in sorted(ESP_CHIP_FQBNS, key=len, reverse=True)
                       if fam != "ESP32" and name.startswith(fam)), None)
    if family is None and re.fullmatch(r"ESP32-(?:D0WD[A-Z0-9-]*|D2WD|S0WD|U4WDH|PICO-[A-Z0-9-]+)", name):
        family = "ESP32"
    if family is None:
        raise ToolError(errors.UNSUPPORTED_OPERATION, "esptool reported an unknown chip family.")
    mac = MAC.search(text)
    if mac is None:
        raise _failed(result, "read the chip's MAC address")
    return {"chip": family, "chip_detail": detail, "mac": mac[1].lower()}


def identify(port: str) -> dict[str, str]:
    """Quick live chip family and factory MAC check, resetting running firmware."""
    return _identity(_esptool(port, "read-mac"))


# Leaves the chip in its ROM bootloader at the ROM's own baud rate, without the
# stub flasher, so the next esptool run can continue the same device session
# with --before no-reset. A board plugged in between the two runs is running its
# firmware, not the ROM bootloader, so the second run cannot sync with it.
HOLD_IN_BOOTLOADER = ("--baud", "115200", "--no-stub", "--after", "no-reset")
CONTINUE_SESSION = ("--baud", BAUD, "--before", "no-reset")


@dataclass(frozen=True)
class PinnedPort:
    """A serial port held open by file descriptor across identify and write."""

    port: str
    fd: int
    rdev: int
    instance: tuple[str, str | None, str | None] | None

    @property
    def fd_path(self) -> str:
        return f"/dev/fd/{self.fd}"

    def is_alive(self) -> bool:
        """True only while this open tty has not hung up and still matches the same device."""
        poller = select.poll()
        poller.register(self.fd, select.POLLERR | select.POLLHUP)
        if any(ev & (select.POLLHUP | select.POLLERR | select.POLLNVAL) for _, ev in poller.poll(0)):
            return False
        if usb_instance(self.port) != self.instance:
            return False
        try:
            return os.stat(self.port).st_rdev == self.rdev
        except OSError:
            return False


@contextmanager
def open_pinned(port: str) -> Iterator[PinnedPort]:
    """Open `port` once and keep the file descriptor pinned for the whole restore.

    While this descriptor stays open, the kernel cannot reassign the tty minor
    number (/dev/ttyUSB0, /dev/ttyACM0) to a newly connected board. Passing
    /dev/fd/<fd> via pass_fds binds each esptool invocation directly to this
    open tty instance rather than resolving the pathname again; if the device
    disconnects, the tty hangs up and the descriptor can never reach another board.
    """
    flags = os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(port, flags)
    except OSError as exc:
        raise ToolError(errors.SERIAL_ERROR, f"Could not open {port}.",
                        "Check that the board is connected and retry.") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISCHR(st.st_mode):
            raise ToolError(errors.SERIAL_ERROR, f"{port} is not a serial character device.")
        yield PinnedPort(port=port, fd=fd, rdev=st.st_rdev, instance=usb_instance(port))
    finally:
        os.close(fd)


def identify_and_hold(port: str, *, pass_fds: tuple[int, ...] = (), usb_jtag: bool = False) -> dict[str, str]:
    """identify(), then keep the chip in its ROM bootloader for a run with CONTINUE_SESSION."""
    options = ("--before", "usb-reset", *HOLD_IN_BOOTLOADER) if usb_jtag else HOLD_IN_BOOTLOADER
    return _identity(_esptool(port, "read-mac", options=options, pass_fds=pass_fds))


def usb_instance(port: str) -> tuple[str, str | None, str | None] | None:
    """The USB device behind a tty: its bus path plus bus and device numbers.

    The kernel gives a device a new device number every time it enumerates, so
    a board unplugged and replaced (even on the same port name and socket)
    comes back with a different tuple.
    """
    from .boards import _find_usb_device_dir, _read_attr

    name = os.path.basename(os.path.realpath(port))
    usb_dir = _find_usb_device_dir(f"/sys/class/tty/{name}/device")
    if usb_dir is None:
        return None
    return os.path.basename(usb_dir), _read_attr(usb_dir, "busnum"), _read_attr(usb_dir, "devnum")


def probe(port: str) -> dict[str, Any]:
    result = _esptool(port, "flash-id")
    info = _identity(result)
    text = result.stdout or ""

    def size(pattern: str) -> int | None:
        match = re.search(pattern, text)
        return int(match[1]) if match else None

    mode = re.search(r"^USB mode:\s*(USB-Serial/JTAG|USB-OTG)\s*$", text, re.M)
    return {**info, "flash_mb": size(r"Detected flash size:\s*(\d{1,4})MB\b"),
            "psram_mb": size(r"Embedded PSRAM (\d{1,4})MB\b"), "usb_mode": mode[1] if mode else None}
