import json
import os
import stat
from contextlib import suppress

import pytest

from omarchy_hardware import audit, backup, errors, espchip, fingerprint, server
from omarchy_hardware.config import Config

ESP = {"port": "/dev/ttyUSB0", "vid": "10c4", "pid": "ea60", "serial": "0001", "board_type": "unknown",
       "friendly_name": "Silicon Labs CP210x", "suggested_fqbn": None, "busy": False}
FAKE_ESPTOOL = """#!/bin/sh
echo "$@" >> "$FAKE_LOG"
port=""
while :; do
  case "$1" in
    --port) port="$2"; shift; shift;;
    --baud|--before|--after) shift; shift;;
    --no-stub) shift;;
    *) break;;
  esac
done
# Verify an inherited /dev/fd/<N> port is actually open in this child process.
case "$port" in
  /dev/fd/*) [ -c "$port" ] || exit 3;;
esac
# esptool v5 prints this on connecting, before every command.
echo "Connected to ESP32 on $port:"
echo "Chip type:          ESP32-D0WD-V3 (revision v3.1)"
mac=$FAKE_MAC
[ "$1" = read-flash ] && mac=${READ_MAC:-$FAKE_MAC}
echo "MAC:                $mac"
case "$1" in
  read-mac) ;;
  read-flash) head -c 4096 /dev/zero | tr '\\0' 'F' > "$5"; echo "Read 4096 bytes";;
  write-flash) cp "$3" "$FAKE_FLASHED"; echo "Hash of data verified.";;
  *) exit 2;;
esac
"""


@pytest.fixture
def esp_pty():
    master_fd, slave_fd = os.openpty()
    try:
        yield master_fd, os.ttyname(slave_fd)
    finally:
        for fd in (master_fd, slave_fd):
            # The hangup test closes master_fd early before fixture teardown.
            with suppress(OSError):
                os.close(fd)


@pytest.fixture
def esp(tmp_path, monkeypatch, esp_pty):
    _, pty_port = esp_pty
    board = {**ESP, "port": pty_port}
    tool = tmp_path / "esptool"
    tool.write_text(FAKE_ESPTOOL)
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("OMARCHY_HARDWARE_ESPTOOL", str(tool))
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "calls.log"))
    monkeypatch.setenv("FAKE_MAC", "24:0a:c4:aa:bb:cc")
    monkeypatch.setenv("FAKE_FLASHED", str(tmp_path / "flashed.bin"))
    monkeypatch.setattr(audit, "STATE_DIR", tmp_path / "state")
    audit._chain.reset()
    monkeypatch.setattr(server, "_flash_budget", None)
    monkeypatch.setattr(server.policy, "resolve_port", lambda port: pty_port)
    monkeypatch.setattr(server.policy, "check_readable", lambda port: None)
    monkeypatch.setattr(server, "enumerate_boards", lambda: [board])
    cache = fingerprint.Cache()
    cache.store(board, fingerprint.analyse(b"ets Jun  8 2016 00:22:57\r\n"))
    monkeypatch.setattr(server, "fingerprints", cache)
    monkeypatch.setattr(server, "_config", lambda: Config(allow_flash=True, sketch_roots=("/s",)))
    return tmp_path


def test_backup_reads_the_whole_flash_privately(esp, esp_pty):
    _, pty_port = esp_pty
    result = server.firmware_backup("/dev/ttyUSB0")
    assert result["ok"] is True
    assert result["mac"] == "24:0a:c4:aa:bb:cc" and result["chip"] == "ESP32" and result["bytes"] == 4096
    calls = (esp / "calls.log").read_text().splitlines()
    assert calls[0].startswith(f"--port {pty_port} --baud 460800 read-mac")
    assert " read-flash --no-progress 0 ALL " in calls[1]
    [image] = list(backup.backups_root().glob("*/*.bin"))
    assert stat.S_IMODE(image.stat().st_mode) == 0o600
    assert stat.S_IMODE(image.parent.stat().st_mode) == 0o700
    listed = server.firmware_backups("/dev/ttyUSB0")["backups"]
    assert [b["backup_id"] for b in listed] == [result["backup_id"]]


def test_only_the_last_three_are_kept(esp, monkeypatch):
    ids = []
    for n in range(5):
        def stamp(fmt, n=n):
            return f"2026091{n}-120000" if fmt == "%Y%m%d-%H%M%S" else "2026-09-19T12:00:00+0000"

        monkeypatch.setattr(backup.time, "strftime", stamp)
        ids.append(server.firmware_backup("/dev/ttyUSB0")["backup_id"])
    kept = [b["backup_id"] for b in server.firmware_backups("/dev/ttyUSB0")["backups"]]
    assert kept == ids[:1:-1] and len(kept) == 3


def test_restore_writes_only_to_the_same_chip(esp, monkeypatch):
    made = server.firmware_backup("/dev/ttyUSB0")
    assert server.firmware_restore("/dev/ttyUSB0", made["backup_id"])["error"]["code"] == errors.UNCONFIRMED

    monkeypatch.setenv("FAKE_MAC", "24:0a:c4:00:00:01")
    other = server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)
    assert other["error"]["code"] == errors.BOARD_MISMATCH
    assert not (esp / "flashed.bin").exists()

    monkeypatch.setenv("FAKE_MAC", "24:0a:c4:aa:bb:cc")
    restored = server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)
    assert restored["ok"] is True
    assert (esp / "flashed.bin").read_bytes() == b"F" * 4096
    events = [json.loads(line)["event"] for line in audit.log_path().read_text().splitlines()]
    assert events[-2:] == ["firmware_restore_started", "firmware_restore_done"]


def test_restore_refuses_tampered_or_unknown_backups(esp):
    made = server.firmware_backup("/dev/ttyUSB0")
    [image] = list(backup.backups_root().glob("*/*.bin"))
    image.write_bytes(b"tampered")
    assert server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)["error"]["code"] == \
        errors.ARTIFACT_INVALID
    for bad in ("../../etc/passwd", "20260919-120000-zzzzzzzzzzzz"):
        assert server.firmware_restore("/dev/ttyUSB0", bad, confirm=True)["error"]["code"] in (
            errors.INVALID_ARGUMENT, errors.ARTIFACT_INVALID)


def test_restore_respects_flash_settings(esp, monkeypatch):
    made = server.firmware_backup("/dev/ttyUSB0")
    monkeypatch.setattr(server, "_config", Config)
    assert server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)["error"]["code"] == \
        errors.FLASH_DISABLED
    monkeypatch.setattr(server, "_config",
                        lambda: Config(allow_flash=True, sketch_roots=("/s",), max_uploads_per_hour=1))
    server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)
    again = server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)
    assert again["error"]["code"] == errors.RATE_LIMITED


def test_non_esp_boards_and_busy_ports_are_refused(esp, esp_pty, monkeypatch):
    _, pty_port = esp_pty
    uno = {**ESP, "port": pty_port, "board_type": "arduino_uno", "suggested_fqbn": "arduino:avr:uno",
           "vid": "2341", "pid": "0043"}
    monkeypatch.setattr(server, "enumerate_boards", lambda: [uno])
    monkeypatch.setattr(server, "fingerprints", fingerprint.Cache())
    assert server.firmware_backup("/dev/ttyUSB0")["error"]["code"] == errors.UNSUPPORTED_OPERATION
    assert not (esp / "calls.log").exists(), "esptool never ran against a non-ESP board"

    native = {**ESP, "port": pty_port, "vid": "303a", "pid": "1001",
              "board_type": "esp32_native_usb", "suggested_fqbn": None}
    monkeypatch.setattr(server, "enumerate_boards", lambda: [native])
    class Live:
        def status(self):
            return {"open": True}

    monkeypatch.setattr(server.sessions, "by_port", lambda port: Live())
    assert server.firmware_backup("/dev/ttyUSB0")["error"]["code"] == errors.PORT_BUSY


def test_esptool_lookup(tmp_path, monkeypatch):
    monkeypatch.setenv("OMARCHY_HARDWARE_ESPTOOL", "esptool")
    with pytest.raises(errors.ToolError, match="absolute"):
        espchip.esptool_path()
    monkeypatch.delenv("OMARCHY_HARDWARE_ESPTOOL")
    monkeypatch.setenv("OMARCHY_HARDWARE_ARDUINO_DATA", str(tmp_path))
    with pytest.raises(errors.ToolError) as caught:
        espchip.esptool_path()
    assert caught.value.code == errors.TOOL_MISSING
    tool = tmp_path / "packages" / "esp32" / "tools" / "esptool_py" / "5.3.1" / "esptool"
    tool.parent.mkdir(parents=True)
    tool.write_text("#!/bin/sh\n")
    tool.chmod(0o755)
    assert espchip.esptool_path() == str(tool)


def test_mac_parsing_matches_esptool_5_output():
    classic = "Connected to ESP32 on /dev/ttyUSB0:\nChip type:          ESP32-D0WD-V3 (revision v3.1)\n" \
              "MAC:                24:0a:c4:aa:bb:cc\n"
    assert espchip.MAC.search(classic).group(1) == "24:0a:c4:aa:bb:cc"
    assert espchip.CHIP.search(classic).group(1) == "ESP32-D0WD-V3 (revision v3.1)"
    eui64 = "MAC:                40:4c:ca:ff:fe:12:34:56\nBASE MAC:           40:4c:ca:12:34:56\n"
    assert espchip.MAC.search(eui64).group(1) == "40:4c:ca:ff:fe:12:34:56"
    assert espchip.MAC.search("BASE MAC:           40:4c:ca:12:34:56\n") is None


def test_two_chips_behind_identical_adapters_keep_separate_backups(esp, monkeypatch):
    # Both CP210x bridges report USB serial 0001: only the chip MAC tells them apart.
    ticks = iter(range(100))

    def stamp(fmt):
        return f"20260919-12{next(ticks):04d}" if fmt == "%Y%m%d-%H%M%S" else "2026-09-19T12:00:00+0000"

    monkeypatch.setattr(backup.time, "strftime", stamp)
    for _ in range(4):
        monkeypatch.setenv("FAKE_MAC", "24:0a:c4:aa:bb:cc")
        server.firmware_backup("/dev/ttyUSB0")
    monkeypatch.setenv("FAKE_MAC", "24:0a:c4:00:00:01")
    other = server.firmware_backup("/dev/ttyUSB0")
    macs = [b["mac"] for b in server.firmware_backups("/dev/ttyUSB0")["backups"]]
    assert macs.count("24:0a:c4:aa:bb:cc") == backup.KEEP
    assert macs.count("24:0a:c4:00:00:01") == 1
    for _ in range(4):
        monkeypatch.setenv("FAKE_MAC", "24:0a:c4:aa:bb:cc")
        server.firmware_backup("/dev/ttyUSB0")
    assert other["backup_id"] in [b["backup_id"] for b in server.firmware_backups("/dev/ttyUSB0")["backups"]], \
        "pruning one chip's backups never touches another chip's"


def test_restore_budget_is_only_charged_for_a_real_write(esp, monkeypatch):
    made = server.firmware_backup("/dev/ttyUSB0")
    monkeypatch.setattr(server, "_config",
                        lambda: Config(allow_flash=True, sketch_roots=("/s",), max_uploads_per_hour=1))
    monkeypatch.setenv("FAKE_MAC", "24:0a:c4:00:00:01")
    for _ in range(3):
        assert server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)["error"]["code"] == \
            errors.BOARD_MISMATCH
    monkeypatch.setenv("FAKE_MAC", "24:0a:c4:aa:bb:cc")
    assert server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)["ok"] is True
    events = [json.loads(line)["event"] for line in audit.log_path().read_text().splitlines()]
    assert events.count("firmware_restore_started") == 1, "refused restores leave no 'started' record"


def test_backup_is_filed_under_the_chip_the_read_itself_reported(esp, monkeypatch):
    # The pre-check saw one chip, but a different chip answered the read: a board
    # was swapped in between. The image must not be filed under either MAC.
    monkeypatch.setenv("READ_MAC", "24:0a:c4:00:00:99")
    result = server.firmware_backup("/dev/ttyUSB0")
    assert result["error"]["code"] == errors.BOARD_MISMATCH
    assert not list(backup.backups_root().glob("*/*.bin"))
    assert not list(backup.backups_root().glob(".reading-*"))


def test_backup_discards_an_image_when_the_usb_device_reenumerated(esp, monkeypatch):
    instances = iter([("1-2", "1", "7"), ("1-2", "1", "8")])
    monkeypatch.setattr(backup, "usb_instance", lambda port: next(instances))
    assert server.firmware_backup("/dev/ttyUSB0")["error"]["code"] == errors.BOARD_MISMATCH
    assert not list(backup.backups_root().glob("*/*.bin"))


def test_restore_identifies_and_writes_in_one_bootloader_session(esp, monkeypatch):
    made = server.firmware_backup("/dev/ttyUSB0")
    (esp / "calls.log").write_text("")
    assert server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)["ok"] is True
    identify, write = (esp / "calls.log").read_text().splitlines()
    # Both calls operate on the same pinned /dev/fd/<N> descriptor (never re-resolving
    # the tty path) and keep the chip in its ROM bootloader without a reset between them.
    id_port = identify.split()[1]
    wr_port = write.split()[1]
    assert id_port.startswith("/dev/fd/") and id_port == wr_port
    assert "--no-stub --after no-reset read-mac" in identify and "--baud 115200" in identify
    assert "--before no-reset write-flash 0x0 " in write


def test_restore_refuses_when_the_usb_device_reenumerated_before_the_write(esp, monkeypatch):
    made = server.firmware_backup("/dev/ttyUSB0")
    instances = iter([("1-2", "1", "7"), ("1-2", "1", "9")])
    monkeypatch.setattr(espchip, "usb_instance", lambda port: next(instances))
    result = server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)
    assert result["error"]["code"] == errors.BOARD_MISMATCH
    assert not (esp / "flashed.bin").exists()
    events = [json.loads(line)["event"] for line in audit.log_path().read_text().splitlines()]
    assert "firmware_restore_started" not in events, "refused before the budget and the audit record"


def test_restore_refuses_when_the_pinned_tty_hangs_up_before_the_write(esp, esp_pty):
    master_fd, pty_port = esp_pty
    made = server.firmware_backup("/dev/ttyUSB0")
    meta, image = backup.load(made["backup_id"])

    def disconnect_board() -> None:
        os.close(master_fd)

    with pytest.raises(errors.ToolError) as caught:
        backup.restore(pty_port, meta, image, before_write=disconnect_board)
    assert caught.value.code == errors.BOARD_MISMATCH
    assert not (esp / "flashed.bin").exists()


def test_restore_uses_usb_reset_for_native_usb_jtag_on_pinned_fd(esp, esp_pty, monkeypatch):
    _, pty_port = esp_pty
    made = server.firmware_backup("/dev/ttyUSB0")
    native = {**ESP, "port": pty_port, "vid": "303a", "pid": "1001",
              "board_type": "esp32_native_usb", "suggested_fqbn": None}
    monkeypatch.setattr(server, "enumerate_boards", lambda: [native])
    (esp / "calls.log").write_text("")
    assert server.firmware_restore("/dev/ttyUSB0", made["backup_id"], confirm=True)["ok"] is True
    identify, write = (esp / "calls.log").read_text().splitlines()
    assert "--before usb-reset --baud 115200 --no-stub --after no-reset read-mac" in identify
    assert "--before no-reset write-flash 0x0 " in write
