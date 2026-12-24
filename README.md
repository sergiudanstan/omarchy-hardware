# Hardware — Arduino & Raspberry Pi for Omarchy

An Omarchy bar widget that shows the development boards plugged into your machine,
plus an MCP server that lets Claude Code actually talk to them.

Omarchy ships no serial support and no MCP servers, so this adds both:

- **In the bar** — connected Arduino / ESP32 / Pico boards, their ports, and whether
  they're accessible.
- **In Claude Code** — MCP tools for enumerating boards, reading and writing serial,
  compiling and flashing sketches, driving Raspberry Pi GPIO pins over SSH, and
  querying the [support matrix](docs/support-matrix.md).

[![Release](https://img.shields.io/github/v/release/sergiudanstan/omarchy-hardware)](https://github.com/sergiudanstan/omarchy-hardware/releases)
[![License](https://img.shields.io/github/license/sergiudanstan/omarchy-hardware)](LICENSE)

**Start here:** [Install](#install) · [Using it](#using-it) · [Support matrix](docs/support-matrix.md) · [Hardware validation](docs/hardware-validation.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

![Omarchy Hardware plugin preview](preview.png)

## Requirements

| Dependency | Needed for | Installed by |
|---|---|---|
| Python 3.11+ | everything | already on Omarchy |
| `mcp`, `pyserial`, `asyncua` (LGPL-3.0+, unmodified) | the MCP server; `asyncua` for Weintek OPC UA | `setup.sh`, into `~/.local/share/omarchy-hardware/venv` |
| membership of `uucp` (`dialout` on Debian-likes) | serial access | `setup.sh` (`sudo usermod`) |
| `arduino-cli` and a board core | compiling and flashing | you: `sudo pacman -S arduino-cli` (or a pinned release in `/usr/local/bin`) |
| `openssh` | Raspberry Pi GPIO | already on Omarchy |
| Claude Code | the MCP tools | already on Omarchy |

Board listing, serial monitoring and the panel work without `arduino-cli`. GPIO needs a Pi
you can already reach over SSH with key-based login, and the Pi's host key must already be
in `~/.ssh/known_hosts`; new keys are not accepted automatically.

## Install

1. **Add the plugin** and put it on the bar:

   ```bash
   omarchy plugin add https://github.com/sergiudanstan/omarchy-hardware --enable
   ```

2. **Run setup.** It adds you to the serial group (one `sudo`), creates the Python
   environment from the hash-pinned lock, and writes a default config:

   ```bash
   ~/.config/omarchy/plugins/io.github.sergiudanstan.hardware/bin/setup.sh
   ```

3. **Log out and back in**, so the new group membership applies. The panel says so until
   you do.

4. **Give Claude Code the hardware tools.** `setup.sh` never edits Claude Code's settings;
   it prints this command for you to run once:

   ```bash
   claude mcp add --scope user omarchy-hardware -- ~/.config/omarchy/plugins/io.github.sergiudanstan.hardware/bin/hardware-mcp
   claude mcp list    # omarchy-hardware should say "connected"
   ```

   Restart any Claude Code session that was already open. With several Omarchy agent
   accounts, run it once per account.

5. **Optional: compiling and flashing.** Install `arduino-cli` and the core for your board,
   then allow flashing in `~/.config/omarchy-hardware/config.toml` (see
   [Configuration](#configuration)):

   ```bash
   sudo pacman -S arduino-cli
   arduino-cli core update-index
   arduino-cli core install arduino:avr      # Uno, Nano, Mega, Leonardo
   arduino-cli config add board_manager.additional_urls \
     https://espressif.github.io/arduino-esp32/package_esp32_index.json
   arduino-cli core update-index && arduino-cli core install esp32:esp32   # ESP32 boards
   ```

   The Pico (`rp2040:rp2040`) and STM32 (`STMicroelectronics:stm32`) cores need their own
   board-manager URLs the same way; the panel lists the core a plugged-in board needs.

`setup.sh` is idempotent; re-run it any time. `--check` prints the current state as JSON
without changing anything, `--dry-run` prints what would run, and the panel's "Run setup"
button opens it in a terminal so you can watch it. It installs Python dependencies only
from `mcp/requirements.lock`, with hashes, and fetches nothing unpinned. The MCP server
runs `arduino-cli` from `/usr/local/bin`, then `/usr/bin`, and `ssh` from `/usr/bin`;
`OMARCHY_HARDWARE_ARDUINO_CLI` and `OMARCHY_HARDWARE_SSH` override them with absolute paths.

## Using it

**The bar.** The chip icon appears when a board is plugged in (or always, with
`showWhenNoBoards`). Click it for the panel: each board with its port, what it was last
flashed with, and a **Start with Claude** button. In the panel, <kbd>R</kbd> rescans and
<kbd>S</kbd> runs setup; a middle click on the icon rescans too. To open the panel from the
keyboard, add a binding to `~/.config/hypr/bindings.lua`:

```lua
o.bind("SUPER + ALT + H", "Hardware panel", "omarchy-shell shell toggle io.github.sergiudanstan.hardware")
```

**Plugging in a board** shows a notification with **Start with Claude** and **Serial
monitor**. Start with Claude creates `~/Projects/hw/<board>-<time>/` and opens Claude Code
there with the board's facts and these commands:

| Command | What it does |
|---|---|
| `/hw-propose` | suggests projects from the board and your parts (`~/.config/omarchy-hardware/parts.toml`) |
| `/hw-wire` | plans the wiring and checks it against the board's pin profile |
| `/hw-build` | writes the firmware, compiles it, asks you, flashes it, and checks its self-test |
| `/hw-probe` | flashes a read-only I2C scanner to see what is connected |
| `/hw-display` | identifies, wires and tests a display on the board |
| `/hw-dashboard` | streams the board's readings into the MING stack (MQTT, InfluxDB, Grafana) |

**In any Claude Code session** you can simply ask, for example:

- "Which boards are connected?" (`list_boards`, `describe_board`)
- "Open the serial port of the Uno at 9600 and show me what it prints." (`serial_open`, `serial_read`)
- "Compile ~/Projects/hw/blink for the Nano and flash it." (`compile_sketch`, then `upload_sketch`)
- "What is this ESP32? Back up its firmware before we flash anything." (`board_probe`, `firmware_backup`)
- "Check this wiring before I power it: BME280 on SDA/SCL, LED on D3." (`wiring_check`)

**Claude asks before anything that changes a board.** Flashing, writing to a serial port,
running MicroPython code, driving a GPIO pin, restoring a backup, and resetting a board to
identify it (`board_probe`, `fingerprint_board`) all need your go-ahead, which Claude
passes as `confirm=true`. Flashing is also off until you allow it in `config.toml`, and
every action that touches hardware is written to an audit log (`audit_status` checks it).

**Boards behind a USB-serial chip.** Classic ESP32 boards and Nano clones sit behind a
CH340, CP210x or FTDI chip, so USB cannot say what they are, and the panel hides such
adapters by default. Ask Claude to label the board (`board_label`) or identify it
(`board_probe` for an ESP32), and it shows up from then on. To list every adapter instead:

```bash
omarchy bar set io.github.sergiudanstan.hardware hideUnknownSerial false --json
```

**Widget settings**: `scanIntervalSec` (5), `showWhenNoBoards` (false),
`showSupportedBoards` (true), `hideUnknownSerial` (true), `notifyOnArrival` (true) and
`notifyUnknownAdapters` (false), each set with `omarchy bar set
io.github.sergiudanstan.hardware <key> <value> --json`.

## Update

```bash
omarchy plugin update io.github.sergiudanstan.hardware
~/.config/omarchy/plugins/io.github.sergiudanstan.hardware/bin/setup.sh --check
```

If the check lists a problem (new pinned dependencies, or a Python upgrade), run `setup.sh`
again. Then restart open Claude Code sessions, or reconnect with `/mcp`, so the MCP server
loads the new code. If you edited files inside the plugin folder, the update refuses to
overwrite them; `git -C ~/.config/omarchy/plugins/io.github.sergiudanstan.hardware status`
shows which.

If you run the MING example stack, re-run `examples/ming-stack/bootstrap.sh` once after
updating to 0.2.3: it re-issues the server certificate with the key identifiers that
Python 3.13+ requires, keeping the same CA.

## Troubleshooting

| What you see | What to do |
|---|---|
| The panel says "Log out and back in" | Group membership only applies to new logins. |
| Claude has no hardware tools | Run the `claude mcp add` command from [Install](#install), then restart Claude Code. |
| A board is plugged in but not shown | It is behind a CH340/CP210x chip: label or probe it, or set `hideUnknownSerial` to false. |
| "arduino-cli was not found" | `sudo pacman -S arduino-cli`, or set `OMARCHY_HARDWARE_ARDUINO_CLI`. |
| `UNCONFIRMED` | Expected: Claude must ask you first and call again with `confirm=true`. |
| `FLASH_DISABLED` | Set `[flash] allow = true` and `sketch_roots` in `config.toml`. |
| `PORT_BUSY` | Close the serial monitor or other program that has the port open. |
| `TLS failed (certificate verify failed: Missing Authority Key Identifier)` | Re-issue the certificate; for the example stack, re-run `bootstrap.sh`. |
| `unknown key 'x' in config.toml` | A typo in `config.toml`; the message suggests the key it meant. |

## Remove

```bash
claude mcp remove omarchy-hardware
omarchy plugin remove io.github.sergiudanstan.hardware
```

If you installed the Slack bridge unit, also run
`systemctl --user disable --now omarchy-hardware-slack` and delete
`~/.config/systemd/user/omarchy-hardware-slack.service`.

That leaves your data. Delete it only if you no longer need it:
`~/.local/state/omarchy-hardware` holds the audit log and your ESP32 firmware backups, and
`~/.config/omarchy-hardware` your config and parts list. The Python environment is in
`~/.local/share/omarchy-hardware`.

```bash
rm -rf ~/.local/share/omarchy-hardware ~/.config/omarchy-hardware ~/.local/state/omarchy-hardware
```

Optionally `sudo gpasswd -d "$USER" uucp` to give up serial access again. The plugin
installs no udev rules, systemd units or sudoers entries of its own.

## What it can do

**Plug in, and Claude proposes something to build.** When a board appears, a
notification names it: its label, if it has one, what was last flashed and when,
and whether it has a pin profile. The notification has two buttons:
- **Start with Claude** creates `~/Projects/hw/<board>-<time>/` and opens Claude
  Code in it with `CLAUDE.md` (board facts, the rules for wiring and flashing),
  `board.json`, and the `/hw-propose`, `/hw-wire` and `/hw-build` commands.
  Claude proposes projects from your parts, plans and checks the wiring, writes
  firmware that reports on itself, and asks before every flash.
- **Serial monitor** opens `arduino-cli monitor`, when arduino-cli is installed.

The same "Start with Claude" button sits next to each board in the panel. Boards
that were already plugged in when the shell started are not announced, and
neither is a board that drops off and comes back within a minute (a reset or a
reflash). Turn the notification off with the `notifyOnArrival` setting.
`OMARCHY_HARDWARE_PROJECTS` and `OMARCHY_HARDWARE_CLAUDE` (absolute paths)
override the projects folder and the Claude binary. For uploads from those
folders to work, add the projects folder to `[flash] sketch_roots`.

**Ask from Slack** — `bin/slack-bridge.sh` lets colleagues @mention a Slack app and
get answers about the boards on this workstation. Claude's own Slack app runs in
Anthropic's cloud and can't reach your USB ports, so this bridge runs locally.
It uses Socket Mode (outbound only, no public URL), and each request is a fenced
headless `claude -p` with only the omarchy-hardware tools:
- nobody gets an answer until you list the channel and the person;
- the `read` tier gets the read-only tools, and `observe` can also open and read
  serial ports;
- nothing that writes, flashes or actuates is reachable from Slack;
- every request has a time limit and a spending cap, and is audited.

Setup is in [`docs/slack.md`](docs/slack.md).

**Capabilities** — `list_capabilities` returns the per-family support matrix
(`supported`, `experimental`, or `unsupported`). Unimplemented operations use
the `UNSUPPORTED_OPERATION` error rather than a missing tool. See
[docs/support-matrix.md](docs/support-matrix.md).

**Lab report** — `hardware_report` combines local board/session state with the
support matrix and only reports the number of configured remote hosts; hostnames,
credentials, and private configuration values are not exported.

**Model Hardware Standard preparation** — `get_hardware_reference` describes
family capabilities, existing MCP tool bindings, and a redacted policy snapshot
without contacting hardware. The same reference is available as JSON through
`python -m omarchy_hardware.reference` in the plugin environment. This is a
project-owned format; MHS compatibility is not yet implemented. See
[MHS readiness](docs/mhs-readiness.md) for Claude setup, validation, and the
work that depends on the official specification.

**Boards** — `list_boards`, `describe_board`

Arduino Uno is identified as `arduino:avr:uno`. Raspberry Pi Pico / RP2040
boards are identified over USB CDC, as HID-only devices, and in BOOTSEL as the
`RPI-RP2` UF2 volume (`upload_sketch` copies and syncs a `.uf2` onto that volume).
BOOTSEL identifies the RP2040/RP2350 chip family, not the wireless variant:
select the physical board's FQBN from `compatible_fqbns` (Pico/Pico W or
Pico 2/Pico 2 W), use it for both compile and upload, and specify `port` when
more than one compatible board is connected. The suggested FQBN is a default,
not proof of the board variant. Other RP2 carrier boards are not yet supported
by this BOOTSEL compatibility list. The
widget's supported-board catalog comes from the same detection table; ambiguous
adapters are excluded.
`showSupportedBoards` controls the catalog inside the panel. With no visible
boards, `showWhenNoBoards` controls the bar icon unless setup needs attention.

**Board profiles** — `board_profile` returns a board's pinout, logic voltage,
5 V tolerance, per-pin current limits, reserved pins (such as the ESP32 flash pins)
and caution pins (strapping pins, USB serial pins). For boards with parts soldered
on, it also returns those parts: the display (controller, size, pins, backlight
polarity), touch, buttons, LEDs, battery sense and SD card, the FQBN and options to
build with, and the library lines that drive the display. It looks the board up by
connected port, FQBN or profile id, and with no arguments lists the profiles. The
same data is readable as MCP resources at `hardware://board-profiles/{id}`, and
`describe_board` names the matching `profile_id`.

The profiles are Uno R3, Nano, Mega 2560, ESP32-DevKitC, ESP32-S3-DevKitC-1, Pico,
Pico W, Nucleo-64 F401RE/F411RE/F446RE and the Raspberry Pi 40-pin header, and ten
boards with a display: LilyGO T-QT Pro, T-Display and T-Display-S3, ESP32-2432S028R
("Cheap Yellow Display"), M5Stack AtomS3, Core2 and StickC Plus2, Heltec WiFi Kit 32
V3, Waveshare ESP32-S3-Touch-LCD-1.28 and Adafruit Feather ESP32-S3 TFT. They are
written from the Arduino core's board files and manufacturer documents, not
physically validated; the one exception is the T-QT Pro's display wiring, which the
maintainer checked on his board. Add a board by adding a TOML file in
`mcp/omarchy_hardware/profiles/`; the loader rejects unknown keys and capabilities.

A native-USB ESP32 tells USB only that it is an Espressif chip. After `board_probe`
has named the chip, `board_profile_assign` binds that physical board to a profile
(only one whose USB ID, chip and memory match, and only with `confirm=true`); the
bar and `list_boards` then show the board's name and display. A binding names a
board; it never allows an upload. `device_reference` gives one board's reference
sheet — what it can measure, what can be driven, which limits and safety rules
apply, and how to reach it by MCP tool, by `bin/hardware` on the command line, or
from Python — as JSON or Markdown. `display_reference` is the display catalog.

**What's wired to it** — every project folder gets `omarchy_probe/`, a
read-only I2C probe sketch. It compiles for AVR, ESP32, ESP32-S3, RP2040,
STM32 Nucleo and UNO R4. It scans the default bus and reads chip-ID registers,
setting the register pointer with a repeated start and never writing a data
byte. It then prints one JSON report every 5 seconds. `/hw-probe` walks
through flashing it (with confirmation, since it replaces the firmware) and
reading the report. `identify_i2c` names what answered, from a table of 34
common parts (BME/BMP280, MPU-6050/9250, SSD1306, PCF8574 LCD backpacks,
VL53L0X, ADS1115 and more). A chip ID that matches makes a part confirmed; an
address alone makes it possible. Matches are cross-checked against your
parts.toml.

**Boards and modules with displays** — `mcp/omarchy_hardware/displays.toml` is a
strictly validated catalog of display controllers, each entry carrying its kind,
logic voltage, resolutions, interfaces, I2C addresses, the wiring roles it needs,
the library classes that drive it, and its datasheet source. The catalog covers
SSD1306 and SH1106 (mono OLED, I2C, SPI or 8-bit parallel), ST7735, ST7789,
ILI9341 and GC9A01 (colour TFT, SPI or 8-bit parallel; the ST7735 is SPI only),
and HD44780 character LCDs over a 5 V I2C backpack.
[`examples/lilygo-t-qt-pro-display-hello`](examples/lilygo-t-qt-pro-display-hello/lilygo-t-qt-pro-display-hello.ino)
draws the T-QT Pro's own GC9107 (128x128); it compiles for the ESP32-S3 FQBN in
its header comment and has not been flashed in this form. Every project folder
carries a `/hw-display` command that walks through bringing a display up: plan
the wiring from the catalog roles, run `wiring_check`, offer `firmware_backup`
on an ESP32, compile and upload only after your go-ahead, read the self-test
line over serial — and then ask you what the screen shows, because the model
cannot see the screen; only the user can confirm what it shows.

**Board fingerprint** — `fingerprint_board` identifies boards that USB can't name
because they sit behind a generic CH340 or CP210x chip. It opens the port at
115200 baud for 3 seconds, which resets most boards, and matches what they print.
Because it restarts the board, Claude asks you first and calls it with
`confirm=true`; it is not available from Slack.
- ESP32 boot ROM banners (ESP32, S2, S3, C3, C6) give the chip, the FQBN and,
  for a classic ESP32, the DevKitC profile;
- MicroPython and CircuitPython banners give the runtime, board and MCU;
- the `{"fw": ...}` line of firmware built with `/hw-build` gives the sketch name.

Matching uses literal text, and the sample lines are marked untrusted. Flashing
such a board stays refused unless you set `[flash] allow_fingerprinted = true`.
Even then, the FQBN must be one the ROM banner vouches for, and the fingerprint
must be under 5 minutes old and taken from the same port and USB identity. The
relaxed check is written to the audit log before the upload starts.

**Board probe** — `board_probe` asks esptool for an ESP32's chip, MAC, flash and
PSRAM. It resets the board into its ROM bootloader and back, so running firmware
restarts; like `fingerprint_board` it needs your go-ahead (`confirm=true`). This is the way to identify an ESP32-S3, C3 or C6 on native USB, which
`fingerprint_board` cannot do: those boards do not reset when the port opens, so
there is no banner to read. The chip names a family, not a carrier pinout.

**Wiring check** — `wiring_check` tests a wiring plan against the board profile
in code, not by the model's judgement. Each connection gives a pin, part and
role, and optionally the part's voltage, the load, the current, whether a driver
switches it, its I2C address and pull-ups. The check flags:
- pins that don't exist, reserved pins, and caution pins;
- missing capabilities (PWM, analog, DAC, input-only pins);
- 5 V logic on boards that aren't 5 V tolerant, and a 5 V board driving a
  3.3 V part;
- current per pin and in total;
- relays, motors and solenoids without a driver, and servo supply advice;
- pin conflicts, a missing SDA or SCL, I2C without pull-ups, and I2C address
  clashes.

The verdict is `fail`, `check` or `pass`. `/hw-wire` runs it before any code is
written.

**Serial → MQTT bridge** — `serial_bridge_start` (needs `confirm=true`) forwards
the JSON-object lines a board prints to an allowlisted topic on a MING broker,
so readings reach InfluxDB and Grafana through your stack. Limits:
- only JSON objects are sent, re-serialised, never raw device bytes;
- at most one message per `min_interval_ms` (at least 200), keeping the newest;
- each message is charged to the MING write budget;
- it stops by itself after `duration_s` (at most an hour) or when the session
  closes;
- at most 4 bridges run at once, one per port.

It is audited at start and stop with the counts. While it runs it owns the
session's input: `serial_read`, `serial_expect`, `serial_query`, `serial_clear`
and `serial_write` refuse that port, and
`serial_bridge_status` shows the last lines. `serial_bridge_stop` ends it and
leaves the session open. `/hw-dashboard` walks through it.

**Crash decoder** — `upload_sketch` keeps a private copy of the ELF it just
flashed, from the verified snapshot, keeping the last 3 per board. When an ESP32
panics, `decode_crash` takes the report lines (`Guru Meditation Error`, Xtensa
`Backtrace:`, RISC-V `MEPC`/`RA`, or `abort() was called at PC`) and pulls out
only the hex addresses. It picks addr2line from the installed Arduino cores by
the ELF's machine type and returns the function, file and line, including
inlined callers. It was checked against a real ESP32 build: a store through a
null pointer decoded to `explode()` at `crashy.ino:4`, called from `loop()`.

**MicroPython** — `mpy_exec` runs code on a MicroPython board through its raw
REPL over an open serial session. It returns stdout, stderr and whether the code
finished in time; code that runs past its deadline gets Ctrl-C. `mpy_put` writes
a file of up to 32 KiB, in 3 KiB pieces so small boards can compile each piece.
`mpy_list` lists files. It needs no mpremote: writes go through the serial
session's port checks, byte budget and audit log. File paths and contents go to
the board as JSON and base64 literals, never as source text. `mpy_exec` and
`mpy_put` need `confirm=true`.

**ESP32 firmware backup** — `firmware_backup` reads an ESP32's whole flash with the
esptool that ships with the ESP32 core, so it can be put back after a probe or an
experiment. Backups are stored per chip, by its factory MAC, with the last 3
kept for each chip (`0600`). `firmware_backups` lists them without touching
the board. `firmware_restore` (confirmed, needs `[flash] allow`, counts against the
flash budget, audited) writes a backup back, but only when the connected chip's
factory MAC equals the one it was read from. USB serials can't be used for that,
because CP210x bridges often all report `0001`. Other board families have no
backup yet.

**Board journal** — each board is recognised by its USB vendor, product and serial
number, so its history follows it to any port. `upload_sketch` records every
successful flash: time, FQBN, sketch folder and artifact digest, keeping the last
20. `board_history` returns them newest first. `board_label` gives the board a name
such as `greenhouse-node`, and `describe_board` shows it. Boards with no USB serial
number, which covers most CH340 clones, get no history rather than a shared one.
Entries live in `~/.local/state/omarchy-hardware/boards/` (mode `0600`). Each
file name is a hash, because the serial comes from the device. A label is 1–40
letters, digits, spaces, dots, underscores or hyphens, because it is read back to
the model later.

**Parts inventory** — `parts_inventory` reads `~/.config/omarchy-hardware/parts.toml`,
which you write, so Claude can propose projects built from what you already have.
You can filter by `kind` or `interface`. Start from
[`examples/parts.toml`](examples/parts.toml). The file is validated strictly
(known kinds and interfaces, 7-bit I2C addresses, bounded one-line text, at most
500 parts). A missing file isn't an error.

**Serial** — `serial_open`, `serial_status`, `serial_read`, `serial_expect`, `serial_write`,
`serial_query`, `serial_clear`, `serial_close`, `list_sessions`

The server holds ports open between tool calls and drains them into a 256 KB ring
buffer in the background, so reads never block on a silent device — every read has a
deadline, hard-capped at 10 seconds. `serial_write` and `serial_query` require
`confirm=true`. Writes to unidentified adapters also need `[serial] allow_unknown = true`.
Reopening a port at a different baud is refused until the session is closed.
Queries discard pending input in both the reader and OS buffer before sending;
other serial reads, writes, and clears cannot consume or interrupt that query.
Serial transport cannot distinguish a late device response that arrives after a
new command; protocols needing that guarantee must include request IDs.
Disconnected sessions report closed and can be reopened with `serial_open`.
`serial_expect` waits, for up to 30 seconds, for a line that contains some text
(`literal`), starts with it (`prefix`), or is a JSON object with given keys and
values (`json`, for example `{"selftest": true}`). It returns the line plus up to
20 lines of context, and marks the result `untrusted`. It has no regular-expression
mode on purpose: a backtracking pattern cannot be interrupted and would freeze the
server.

**Flashing** — `list_fqbns`, `compile_sketch`, `upload_sketch`

**Raspberry Pi GPIO** — `pi_status`, `gpio_list_pins`, `gpio_read_pin`, `gpio_set_mode`,
`gpio_write_pin`. Mode changes and writes require `confirm=true`.

**Raspberry Pi discovery** — `pi_discover` finds Pis on the local network without
contacting them. It reads mDNS `_ssh._tcp` adverts (`avahi-browse`) and the kernel's
ARP cache, where MACs of Raspberry Pi Ltd mark a Pi even without mDNS. For each
host it says whether it is already in `[pi] hosts` and whether its SSH host key is
in `known_hosts`. It never adds a host or accepts a key: `how_to_add` tells the
user to compare the fingerprint on the Pi, connect once, and edit the config
themselves. Full MAC addresses are not returned.

**Raspberry Pi diagnostics** — `pi_inventory` reports bounded, read-only model,
generation (Pi 3/4/5), OS, kernel, GPIO backend, tool presence, temperature,
load, `vcgencmd` throttling, root filesystem usage, and eth0/wlan0/end0
operstate. GPIO writes still need `confirm=true`.

**Jetson** — `jetson_status`, `jetson_inventory`. Separate `[jetson] hosts`
allowlist. Read-only model/L4T/thermal/storage. No GPIO.

**Weintek HMI** — `weintek_hmi_identify`, `weintek_opcua_read`, `weintek_opcua_write`,
`weintek_mqtt_publish`, `weintek_mqtt_subscribe`, `weintek_modbus_read`. OPC UA, MQTT and read-only Modbus TCP, exact allowlists, writes need
`confirm=true`. OPC UA read/write (signed and encrypted, pinned HMI certificate), MQTT
publish/subscribe (TLS) and Modbus TCP reads are live and experimental.

**MING stack** (MQTT, InfluxDB, Node-RED, Grafana; local or remote) —
`ming_status`, `mqtt_subscribe`, `mqtt_publish`, `influx_measurements`,
`influx_query`, `influx_write`, `nodered_flows`, `nodered_inject`,
`grafana_dashboards`, `grafana_annotate`. Targets are named in `config.toml`
and every topic, bucket and inject node is allowlisted. InfluxDB queries are
built from typed parameters, never raw Flux. Node-RED flows can be read and
inject nodes triggered, but not deployed, since a flow can run arbitrary code.
Writes need `confirm=true`, count against `[ming] write_budget_per_min`, and are
audited. [`docs/ming-tutorial.md`](docs/ming-tutorial.md) connects an existing stack step by
step; [`examples/ming-stack`](examples/ming-stack) runs the whole stack in
Docker with TLS for a Pi or a lab machine. The
[Arduino Uno tutorial](examples/ming-stack/arduino) walks through a physical
USB echo test, verifies the full MING data path, and presents the results in
an importable Grafana dashboard.

## Native development direction

Performance-sensitive hardware work is moving toward a native architecture:
C provides portable low-level parsing and device primitives, while C# provides
typed capability records, policy orchestration, and future adapters. The
`IHardwareAdapter` contract separates Raspberry Pi, Jetson, microcontroller,
Siemens, Schneider, Omron, and Weintek device families. The existing Python
MCP server remains the compatibility surface until the native backend has
equivalent tests and hardware validation.

Jetson support starts as read-only inventory and telemetry; it is deliberately
not treated as Raspberry Pi GPIO and is not enabled until a supported Jetson
device is physically validated.

Native microcontroller support starts with typed Arduino, ESP32, and RP2040
identity contracts and is designed to expand to Adafruit Feather, Teensy,
Seeed XIAO, STM32, M5Stack, micro:bit, nRF52, and other Arduino-like boards.
Serial writes and firmware flashing are explicitly confirmed operations and
retain the existing board, FQBN, USB-serial token, sketch-root, and audit checks.

Siemens LOGO!, S7-1200, Omron, and Schneider PLC support is currently a typed,
read-only-first contract only. Weintek cMT/MT HMI support is a separate family
whose intended transports are OPC UA and MQTT, with exact endpoint/node/topic
allowlists. OPC UA, MQTT and Modbus (read-only) are live and experimental.
Unlisted targets are refused. Writes need `confirm=true`. EasyAccess and project download are out
of scope.

## Configuration

`~/.config/omarchy-hardware/config.toml`, created by `setup.sh` with mode `600`:

```toml
[pi]
hosts = ["raspberrypi.local"]   # empty by default; GPIO tools are inert until set
allowed_pins = [2, 3, 4, ...]   # BCM 0 and 1 excluded (HAT ID EEPROM)
ssh_timeout = 10

[serial]
max_write_bytes = 4096
write_timeout_ms = 2000
write_budget_bytes_per_min = 65536
allow_unknown = false

[flash]
allow = false
# sketch_roots = ["~/Arduino", "~/Projects/hw"]   # required when allow = true
# max_uploads_per_hour = 30       # per board, even when Claude may flash without asking
# allow_fingerprinted = false     # flash ESP32s behind CP210x/CH340 after fingerprint_board

[jetson]
hosts = []   # empty by default; Jetson tools are inert until set

# Weintek OPC UA / MQTT — off until allowlisted
# [weintek]
# allow = false
# [[weintek.opcua]]
# endpoint = "opc.tcp://192.168.1.50:4840"
# nodes = ["ns=2;s=Temperature"]
# [[weintek.mqtt]]
# host = "192.168.1.50"
# port = 8883
# topics = ["cMT/machine/temp"]
# [[weintek.modbus]]                # EasyBuilder Pro MODBUS Server driver; read-only
# host = "192.168.1.50"
# allow_insecure = true             # Modbus TCP has no authentication or encryption
# read = ["LW-100:16", "LB-0:32"]

# MING stack — off until allowed; see setup.sh's template for every key
# [ming]
# allow = true
# [[ming.mqtt]]
# name = "pi"
# host = "pi.local"                  # TLS on 8883 by default
# subscribe = ["sensors/#"]
# publish = ["actuators/fan"]
# security = { ca_file = "~/.config/omarchy-hardware/ming-ca.pem", username = "claude", password_file = "~/.config/omarchy-hardware/mqtt-password" }
# [[ming.influxdb]]
# name = "pi"
# url = "https://pi.local:8086"
# org = "home"
# read_buckets = ["sensors"]
# security = { ca_file = "~/.config/omarchy-hardware/ming-ca.pem", token_file = "~/.config/omarchy-hardware/influxdb-token" }
```

The file is refused if it's group- or world-readable, since it names the hosts the
plugin may reach.

## Security

Full detail: [SECURITY.md](SECURITY.md) for reporting a vulnerability, and
[docs/threat-model.md](docs/threat-model.md) for trust boundaries and accepted risks.

Omarchy plugins run **unsandboxed inside the shell process**, so it's fair to want to
know exactly what this one does. In full:

- **`sudo` is used once**, in `setup.sh`, for `usermod -aG uucp $USER`. Nothing else in
  the plugin ever escalates. The panel's setup button opens a terminal rather than a
  graphical polkit prompt, so you see the command and its output.
- **Serial paths are allowlisted.** Only `/dev/ttyACM*`, `/dev/ttyUSB*` and
  `/dev/serial/by-id/*` are accepted, and the path is re-checked *after* symlink
  resolution, so a symlinked device can't redirect a write to `/dev/sda`. `/dev/ttyS*`
  is deliberately excluded because those are often serial consoles.
- **UF2 uploads write one file to a listed Pico volume.** A Pico in BOOTSEL is flashed
  by copying a `.uf2` onto its drive. The target must resolve under `/run/media/`,
  `/media/` or `/mnt/`, be a FAT volume that the USB scan ties to a Raspberry Pi
  BOOTSEL device, and hold an `INFO_UF2.TXT` whose `Board-ID` is `RPI-RP2` or
  `RP2350`. The copy is opened with `O_NOFOLLOW`, so a symlink on the volume cannot
  redirect it.
- **There is no "run a command on the Pi" tool.** GPIO builds fixed `pinctrl` /
  `raspi-gpio` argument lists with `shell=False`. The host must be in your config
  allowlist and the pin must be in your allowed pin list. SSH also pins
  `ForwardAgent=no`, `ForwardX11=no`, `PermitLocalCommand=no`,
  `ClearAllForwardings=yes`, and `ProxyCommand=none` so `~/.ssh/config` cannot
  forward your agent or run a local command. Error text does not list allowlisted
  hostnames.
- **Flashing is double-gated and off by default.** Set `[flash] allow = true` and
  `sketch_roots`. `upload_sketch` needs a token minted by a successful
  `compile_sketch` in the same server process, `confirm=true`, a recognised board
  whose FQBN matches, and (when sysfs has one) the same USB serial the token was
  minted for. Upload verifies a private copy of the build directory and uses that
  copy throughout the operation, then removes it.
- **Serial writes are confirmed.** `serial_write` / `serial_query` need
  `confirm=true`. Unidentified adapters are refused unless `[serial] allow_unknown`.
- **Writes are capped** per call and rate-limited per port. GPIO has its own
  budget counted in operations per pin, because what wears a relay is the number
  of transitions, not the amount of data. Both follow config changes without
  restarting the server.
- **Everything that moves hardware is logged first**, to
  `~/.local/state/omarchy-hardware/audit.log` (mode `0600`): serial writes, GPIO
  mode and level changes, and firmware uploads. If the record cannot be written,
  the operation is refused rather than performed unrecorded. Each line is chained
  to the one before it with SHA-256, so `audit_status` reports a rewritten or
  truncated history instead of accepting it. Payloads are recorded by length and
  digest, never content — enough to confirm "this exact command was sent" without
  keeping a plaintext copy of everything your devices received.
- **Industrial endpoints are secure by default.** OPC UA targets sign and encrypt
  with a client certificate, MQTT targets use TLS. Reaching an HMI without that is
  possible, but needs `allow_insecure = true` on that exact target, so it is a
  decision someone made rather than one nobody noticed.
- **`confirm=true` is a second tool call, not a human dialog.** Clients that honour
  `destructive_hint` can still prompt you. A steered model can pass `confirm=true`
  on its own.
- **The MCP server never runs as root** and never calls `sudo`.

Read `bin/setup.sh` before running it — it's commented for exactly that purpose.

## Status

The automated tests run without any hardware and cover board detection, the serial stack
(against PTY pairs), configuration validation, the path-allowlist layer, GPIO parsing and
upload-token binding.

**Verified end to end:** board discovery, serial sessions, `list_fqbns`, and
`compile_sketch` — compiling a real sketch through the MCP server produces a real
`.hex`. The upload gates are verified too: a genuine token is rejected for a different
sketch or board, and a valid token plus `confirm=true` still cannot reach a
non-allowlisted device.

**Latest test results — 2026-09-22/23.** Recorded through the MCP server over stdio, on a real
Arduino Uno (v0.1.5) and on the local MING stack (`main` at `ad45528`). Full tables, setup and limitations: **[TEST-RESULTS.md](TEST-RESULTS.md)**.

| Suite | Result |
|---|---|
| Arduino Uno baseline: discovery, flashing gates, real uploads, serial | **26/26** |
| Arduino Uno extended: profiles, wiring, I2C probe, refusals, audit, serial→MQTT bridge | **31/31** |
| MING stack: TLS, secrets, broker ACLs, all ten MING tools, end-to-end paths (2026-09-23) | **24/24** |
| NIS2 Article 21 technical evidence ([what this means](docs/nis2.md)) | **38 pass · 0 fail** · 4 stated limitations · 2 n/a |

Earlier runs (2026-09-16, 2026-09-21) are in [docs/hardware-validation.md](docs/hardware-validation.md).

**Additional recorded validation:** the [Waveshare ESP32-C3-LCD-0.71 session](docs/hardware-validation.md#waveshare-esp32-c3-lcd-071--2026-12-14) on 2026-12-14 documented backup, compiling, flashing, USB serial and LCD operation. It is a historical session, not a new test of this release.

**Not yet verified against physical hardware:** unplug/reconnect, uploads to Pico or STM32 boards, and Raspberry Pi GPIO against a real Pi. Other ESP32 models should not be assumed validated by the Waveshare session. The MING tools have run end to end
against `examples/ming-stack` on x86_64, but not yet against a stack on a Pi. Treat those as experimental and
report what breaks. Online simulators cannot stand in here — they never expose a local
`/dev/ttyACM*`, and a `socat` pseudo-terminal is correctly refused by the allowlist.

**One manual report, no evidence file:** the maintainer's
[issue #96](https://github.com/sergiudanstan/omarchy-hardware/issues/96) describes a
manual check of an Arduino Nano ESP32 on 2026-11-09 — the board was detected, a
sketch compiled and uploaded, and serial worked. Nothing was recorded, so this
stays a maintainer report, not a validation row.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full setup and the boundaries a change must
not weaken.

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=mcp ~/.local/share/omarchy-hardware/venv/bin/python -m pytest mcp/tests/ -q   # no board needed; PYTHONPATH=mcp tests this checkout, not the installed plugin
omarchy plugin validate .
omarchy-shell shell rescanPlugins
```

CI runs on every push: the test suite on Python 3.11-3.14 and again in an Arch Linux
container (Omarchy's Python and OpenSSL, without `USER` set), `ruff` (including the
flake8-bandit security ruleset), `shellcheck`, `pip-audit`, and `zizmor` to audit the
workflows; the lock files are also audited daily. Actions are pinned to commit SHAs and
dependencies are hash-pinned in `mcp/requirements.lock`.

**QML is not statically linted in CI.** `qmllint` needs Qt plus Quickshell's type
registrations, which a hosted runner does not have; `BoardsModel.js` is syntax-checked and
unit-tested, and `Panel.qml` is reviewed by hand and checked locally with
`omarchy agent look plugin .`, which renders the widget and lists any QML errors.

This project targets the [OpenSSF OSPS Baseline](https://baseline.openssf.org/) **Level 1**.
It is not certified against any regulation, and makes no claim of NIS2 or Cyber Resilience Act
compliance -- see the closing section of [SECURITY.md](SECURITY.md).

## License

MIT — see [LICENSE](LICENSE).
