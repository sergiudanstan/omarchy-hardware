# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.4] - 2026-12-26

Fixes the plugin marketplace review's finding on `wiring_check`.

### Fixed
- `wiring_check` fails a plan that swaps power and ground (a part's ground on a supply pin,
  or its power on a ground pin). It used to report a pass, although such wiring can damage
  the part and the board.
- `wiring_check` fails a plan that powers or grounds a part from a control or reference pin
  (`EN`, `3V3_EN`, `RUN`, `AREF`, `ADC_VREF`, `IOREF`). These used to pass as supplies.

## [0.2.3] - 2026-12-24

Fixes from a full review of 0.2.2 on current Omarchy (4.6, Python 3.14, OpenSSL 4), and
the two findings of the plugin marketplace's review. See the README's new "Using it",
"Update" and "Troubleshooting" sections. MING users: re-run `bootstrap.sh` once.

### Fixed
- A failed `compile_sketch` shows the compiler's errors; it used to show the end of
  arduino-cli's JSON, which is build properties.
- `upload_sketch` refuses a port another program holds open, and after a flash it waits a
  few seconds for a native-USB board to come back before reopening its serial session.
- A damaged audit log no longer blocks every tool with a decoding error, and a record cut
  off mid-line can no longer swallow the next one.
- Weintek OPC UA: `~/…` certificate paths and a PEM key named `client.key` work.
- The Slack bridge notices a connection that died silently (after suspend) and reconnects,
  and logs why a request failed.
- Classic ESP32 boards and Nano clones (behind a CH340/CP210x/FTDI bridge) appear in the bar
  and are announced once you label the board, probe its chip or bind a profile; before, the
  default settings hid them for good. Identifying a board that is already plugged in does
  not announce it.
- With more than one monitor, only one copy of the widget scans and posts plug-in
  notifications; each monitor used to scan on its own and announce every board twice.
- Widget settings typed into `shell.json` as text (`"10"`, `"true"`) work, and a value that
  is not a number no longer stops the scan timer.
- Boards that were missing or misnamed: STM32 Nucleo drives labelled `NODE_<part>` (most
  ST-LINK firmware) or just `NUCLEO`; genuine Arduino Uno, Mega, Leonardo and Micro IDs; the
  Adafruit Feather ESP32-S3 / TFT / no-PSRAM and QT Py ESP32-S2/S3 (the table named a QT Py
  S2 "Feather ESP32-S3"); the Feather RP2040. The IDs are checked against a snapshot of the
  cores' `boards.txt`.
- A Raspberry Pi Pico running MicroPython or pico-sdk firmware is no longer called a Pico
  (RP2040) on its PID alone; it is offered all four Pico FQBNs.
- "Start with Claude" and the plug-in notification use the profile you bound to the board,
  and no longer give a bare ESP32-S3 the DevKitC pinout.
- The Feather ESP32-S3 TFT's STEMMA QT, SPI and UART header pins are usable in wiring checks.
- `sketch_roots` written as `~/…` count when a project folder is checked against them.
- Firmware backup and restore keep the chip identity and the flash access in one device
  session (marketplace review). A backup is filed under the MAC that the read itself
  reported; a restore checks the MAC with the chip held in its ROM bootloader and writes in
  the same session, so a board swapped in between is never written. A USB device that
  re-enumerated is refused.
- ESP32 chips are identified from esptool's own chip name, so ESP8685/ESP8684 packages and
  variants such as ESP32-S3R8 or ESP32-S2FH4 work with board_probe, backups and uploads.
- MING stack over TLS on Omarchy: `examples/ming-stack/bootstrap.sh` now writes the key
  identifiers into the server certificate. OpenSSL 4 stopped adding them by itself, and
  Python 3.13+ rejects a certificate without an Authority Key Identifier, so every TLS
  connection from the MCP server failed with `CERTIFICATE_VERIFY_FAILED`. Re-running
  `bootstrap.sh` on an existing stack re-issues the server certificate with the same key,
  names and CA, and restarts the services.
- TLS errors give OpenSSL's reason ("Missing Authority Key Identifier", "IP address
  mismatch") instead of only `CERTIFICATE_VERIFY_FAILED`, and MING tools suggest re-issuing
  a certificate that fails the strict checks.
- `setup.sh` no longer stops when `USER` is unset, and rebuilds the virtualenv after an Arch
  Python upgrade (3.14 to 3.15) instead of leaving one whose packages no longer import;
  `doctor.sh` reports that case as "Python was upgraded".
- Arch's packaged arduino-cli (`/usr/bin/arduino-cli`) is found when `/usr/local/bin` has
  none. A relative `OMARCHY_HARDWARE_ARDUINO_CLI` no longer stops the whole MCP server at
  start; the tools that need arduino-cli report it instead.
- Every Python launcher runs with `-P`, so a `json.py` (or any module name) in a project
  folder or `$HOME` can no longer replace a module inside the MCP server or the bar helpers.

### Changed
- A misspelt key in `config.toml` is an error that names it, instead of being ignored (which
  let a restricting setting fall back to its default).
- The lock files are audited daily and before every release.
- `board_probe` and `fingerprint_board` restart the board, so they now need `confirm=true`
  (Claude asks first) and are no longer reachable from Slack (marketplace review).
- The widget uses `Commons.Color` (Omarchy's Qt 6.12 QML check).
- arduino-cli and the board cores are optional, so the panel lists them as advice instead of
  showing a permanent "setup incomplete" warning that "Run setup" could not clear.
- `setup.sh` prints the exact `claude mcp add` command that registers the MCP server.
- CI: the `filelock` CVEs in the CI lock are fixed, Python 3.14 gates merges, and the suite
  also runs in an Arch Linux container without `USER`, matching Omarchy.

- MING example images updated to Grafana 13.4.0, InfluxDB 2.10.3 and Node-RED 5.0.12-24, pinned by digest.
- Claude Code Action updated to 1.0.298, pinned by commit.
- Documented the maintainer's December 14 Waveshare ESP32-C3 LCD validation and clarified the limits of device identification.
- Added a README navigation panel for installation, capabilities, verification and security.

## [0.2.2] - 2026-11-26

### Changed
- Dependency updates: `ossf/scorecard-action` 2.5.0 to 2.6.0 (pinned by commit SHA, checked against the
  v2.6.0 tag), and the `nodered/node-red` (5.0.10-24) and `eclipse-mosquitto` (2.0.23) images in
  `examples/ming-stack`. No code behaviour changed.

## [0.2.1] - 2026-11-26

### Fixed
- Removed the maintainer's e-mail address and home-directory paths from the published
  hardware-validation records (`docs/hardware-validation/*.json`) and from test fixtures. No
  code behaviour changed.

## [0.2.0] - 2026-11-14

### Added
- ESP32-S3, C3, C6 and other Espressif boards on native USB (`303a:1001`, `303a:0002`) are
  recognised as "ESP32 (native USB)" instead of an unknown serial adapter. They show up in the
  bar, serial access works, and `firmware_backup` accepts them. USB cannot say which chip or
  board it is, so the new `board_probe` tool asks the chip through esptool: chip family, MAC,
  flash size, embedded PSRAM and USB mode. It resets the board. The chip is remembered for
  boards with a USB serial number, so the bar and `list_boards` then say "ESP32-S3 (native
  USB)" and suggest the generic FQBN. `board_probe` also identifies an ESP32 behind a
  CH340/CP210x adapter.
- A catalog of display controllers for modules wired to any board (SSD1306, SH1106, ST7735,
  ST7789, ILI9341, GC9A01, HD44780 with a PCF8574 backpack): interface, logic voltage, wiring
  roles and library classes, each with its source. `wiring_check` knows the display lines
  (`display_dc`, `display_rst`, `display_backlight`) and reports a 3.3 V display driven from a
  5 V board. Hardware projects get a `/hw-display` command.
- `examples/lilygo-t-qt-pro-display-hello`: a GC9107 display test for the LilyGO T-QT Pro,
  derived from a sketch that ran on the maintainer's board. This file compiles; it has not
  been flashed in this form.
- The bar shows a probed board's chip, and the size of its display when the board model is
  known.
- Board profiles can describe what is soldered on the board: display (controller, size,
  pins, backlight polarity), touch, buttons, LEDs, battery sense, SD card, sensors, plus the
  FQBN and options to build with and the library lines that drive the display. Every pin a
  part uses is marked, so `wiring_check` flags a plan that reuses it.
- Ten profiles for boards with a display: LilyGO T-QT Pro, T-Display and T-Display-S3,
  ESP32-2432S028R ("Cheap Yellow Display"), M5Stack AtomS3, Core2 and StickC Plus2, Heltec
  WiFi Kit 32 V3, Waveshare ESP32-S3-Touch-LCD-1.28 and Adafruit Feather ESP32-S3 TFT, and a
  profile for the ESP32-S3-DevKitC-1. They come from the Arduino core's board files and
  manufacturer documents and are not physically validated. Only the T-QT Pro's display
  wiring was checked on a real board, by the maintainer, outside the plugin.
- `board_profile_assign` binds a physical board to a profile, for boards USB cannot name. It
  needs a board with a USB serial number, a profile whose USB ID, chip and memory match what
  `board_probe` found, and `confirm=true`. The bar and `list_boards` then show the board's
  name and display. A binding never allows an upload.
- `device_reference`: one board's reference sheet as JSON or Markdown — what it can measure,
  what can be driven, which electrical limits and safety rules apply, and which tools reach
  it. Also an MCP resource, `hardware://devices/{id}`. `display_reference` exposes the
  display catalog.
- A read-only command line, `bin/hardware` (`python -m omarchy_hardware`): `boards`,
  `profiles`, `profile <id>`, `reference`, `displays`. It never opens a port.
- A new marketplace preview picture, built from sources in `docs/preview/`.
- `doctor.sh` reports a missing ESP32 Arduino core while an Espressif board is plugged in.
- `list_boards` includes the user's label for each board (from `board_label`), as the
  bar panel already did, so Claude sees "greenhouse-node" and not just a port.

### Changed
- Uploading to a native-USB ESP32 needs a live check: just before writing, the chip is probed
  and must match the MCU of the chosen FQBN (as arduino-cli reports it). The remembered chip
  is used for names and suggestions only, never to allow an upload. The check is written to
  the audit log, and a refused upload does not use up the flash budget.
- `303a:0002` is no longer taken for an ESP32-S2: it is the default TinyUSB ID of S2 and S3
  boards alike.
- `docs/mhs-readiness.md` is rewritten: how this plugin maps to the ideas of the Model
  Hardware Standard research preview, and that it claims no compatibility, since no
  specification is public.
- README, support matrix and hardware-validation log corrected where they had drifted from
  the code; the log gains a checklist for the T-QT Pro that has not been run yet.
- esptool is chosen by version number (5 or newer), not by file date.
- The bar panel has a new layout: a large title with a one-line summary, then grouped
  cards for connected boards, the supported-board catalog, remote targets and
  diagnostics. Each board row has a letter for its model (U for an Uno, M for a Mega)
  or its label, and a status capsule: green ready (a mounted BOOTSEL volume too),
  orange in use, red no access, grey for an unmounted BOOTSEL volume or an HID-only
  board, whose details go in the line under the name. Starting a Claude session is still a
  separate "Start with Claude" button next to the board, not a click on the row,
  because it creates a project folder. The setup buttons are labelled "Run setup",
  "View script" and "Refresh", with tooltips. The title has a one-line summary of what
  the panel is waiting on ("Ready for a board", "Setup needed"). The catalog is left out when the scan returned none, and the
  `S` hint shows only when setup has something to do; `S` itself works as before.
- Runtime dependencies refreshed in `mcp/requirements.lock` (hash-pinned, Linux, Python
  3.11+): httpx2 and httpcore2 2.13.0, idna 3.20, PyJWT 2.15.0, uvicorn 0.53.0,
  opentelemetry-api 1.45.2 and setuptools 84.2.1. The last three replace versions with
  published advisories (PYSEC-2026-4141, CVE-2026-114603, GHSA-xmj3-9gf7-h52w). The CI
  tool lock moved to certifi 2026.10.23, filelock 4.2.10 and msgpack 1.2.4 for the same
  reason. As of 2026-11-13 `pip-audit` finds no known vulnerabilities in either lock, and
  the full test suite passes on exactly these versions. Existing installs pick them up on
  the next `setup.sh`, which now notices the changed lock. The MING stack images
  (Mosquitto 2.0.22, InfluxDB 2.9.1, Node-RED 5.0.7, Grafana 13.2.2) are unchanged.
- The MING tutorial's Node-RED example reads its API token from a mounted file and
  compares it in constant time, like the example stack.
- `mcp/hardware_validation/run_ming.py`: a full check of the example MING stack in three layers:
  - the stack: loopback-only ports, image digests, TLS 1.1 refused and 1.2/1.3 verified,
    where the CA key and secrets are visible
  - the services' own authentication and ACLs
  - all ten MING tools through the MCP server, with their refusals, and the
    greenhouse → MQTT → Node-RED → InfluxDB and fan-command paths

  Recorded 2026-09-23: 24/24, with the evidence of the first run kept.
- `[[weintek.opcua]] security.password_file`: the HMI user's password can come from a
  mode-600 file, as for MQTT, instead of only an environment variable.
- [TEST-RESULTS.md](TEST-RESULTS.md) at the repository root: the 2026-09-22 results on v0.1.5
  with every check listed. It covers the Uno baseline (26/26), the extended run with MING
  (31/31) and the NIS2 evidence (38 pass, 0 fail), with setup, diagnostic MQTT payloads,
  stated limitations and what was not tested. It is generated from the recorded JSON.
  The README's Status section now shows the headline results and links to it.
- `mcp/hardware_validation/run_uno_extended.py` covers every Uno-applicable tool that
  `run_uno.py` does not:
  - profiles, wiring checks and labels
  - the I2C bench probe with `identify_i2c` and `fingerprint_board`
  - `serial_expect`, the correct refusals, and the journal and audit pairing
  - optionally, the serial→MQTT bridge end to end
- NIS2 evidence suite. `mcp/hardware_validation/run_nis2.py` and
  [docs/nis2.md](docs/nis2.md) map 44 checks to Article 21(2)(a)–(j) and Article 23:
  - audit integrity and tamper detection
  - supply chain (hash lock, `pip-audit`, pinned actions, SBOM, attestations)
  - branch protection and signed tags
  - config hygiene, and TLS positive and negative tests against the MING stack
  - allowlists and budgets

  It is evidence, not certification. A test keeps the mapping and the runner in step.
- Recorded runs on 2026-09-22 against v0.1.5: Uno baseline 26/26, extended 31/31
  with MING, and NIS2 38 pass / 0 fail / 2 not applicable / 4 limitations.

### Fixed
- "Flashing is disabled" now says which settings the user changes, and where.
- `fingerprint_board` no longer claims to work on native-USB ESP32 boards, which do not reset
  when the port opens; it points to `board_probe`, and its use is written to the audit log.
- Panel: a failed status check with no message says so instead of "No remote targets
  configured"; a mounted BOOTSEL volume without write access is no longer shown as ready; the
  title says "Log out to finish setup" when that is all that is left; the key hint matches
  the "Run setup" button.
- The panel says "Status check failed: no output" when `panel-status.sh` prints
  nothing. Before, the targets and audit lines were left out without a word.
  `scan-boards.sh` and `panel-status.sh` now report a failure to create their
  temporary file as JSON too, instead of exiting with no output.
- MING example stack:
  - The CA private key moved from `certs/`, which every container mounts, to an unmounted
    `ca/`. Node-RED, InfluxDB and Mosquitto could read it, and that CA is trusted by the
    browser for `localhost`. Re-running `bootstrap.sh` migrates an existing stack.
  - Node-RED's admin password, API token and credential secret now come from mounted
    files instead of environment variables, so `docker inspect` no longer shows them.
  - The demo flow validates each reading before building InfluxDB line protocol. A device
    could previously write arbitrary extra points into `sensors` with a payload containing
    a newline.
- `serial_open` refuses a port that another process holds, such as another Claude
  session's server or a serial monitor. Two readers on one tty split its bytes, so
  replies went missing and looked like timeouts. The cached holder scan is re-checked
  against `/proc` first, so a process that has just let go does not block.
- Closing a serial session no longer drops a newer session on the same port from the
  registry. A `serial_open` during the up-to-2-second close used to leave that new
  session holding the port while invisible to `list_sessions`.
- `mpy_exec` refuses code that contains raw-REPL control characters (Ctrl-B/C/D and
  similar). They used to end or interrupt the submission partway through.
- `setup.sh` records which `requirements.lock` the venv was installed from, and
  reinstalls when it changes. `doctor.sh` reports a stale venv as "Update the MCP
  server dependencies". Before, an update that bumped a pin (a security fix) left the
  old versions in place, because they still imported.
- `parts.toml` is refused when group or others can write it. Its contents reach the
  `board.json` and `CLAUDE.md` a hardware session reads.
- CI shellchecks the example stack's scripts too.
- Tests no longer write into the user's real audit log. One test had added a fake
  `firmware_restore_failed` record on every run since 2026-09-19. The audit log, the
  journal and the Slack workspace are now isolated for every test.

## [0.1.5] - 2026-09-22

### Added
- RP2040 / Pico boards without a serial port show up in `list_boards` and the
  bar: BOOTSEL (`2e8a:0003`, the `RPI-RP2` UF2 volume) and HID-only Pico
  enumerations. `upload_sketch` copies a compiled `.uf2` onto a mounted
  bootloader volume. Arduino-pico HID+CDC (`2e8a:000b`) is identified as a Pico.
- A Slack bridge, `bin/slack-bridge.sh`. Colleagues @mention a Slack app, and a
  local, fenced headless Claude answers from this workstation's hardware tools.
  It uses Socket Mode (no public URL) through a new standard-library WebSocket
  client, `ws_lite`. Access is deny-by-default, with `read` and `observe` tiers
  and no writing, flashing or actuation. Each request is rate-limited, capped in
  time and spend, and audited. See `docs/slack.md`, `examples/slack/manifest.yaml`
  and an optional systemd user unit example. `config.read_raw()` now exposes the
  checked config file to the bridge.
- ESP32 firmware backup and restore with the core's esptool. `firmware_backup`
  saves the whole flash (the last 3 per board). `firmware_restore` (confirmed,
  flash-enabled, budgeted, audited) writes a backup back only to the chip with
  the same factory MAC. `/hw-probe` offers a backup first. The new matrix rows
  `firmware.backup` and `firmware.restore` are experimental with no validated
  board.
- MicroPython over the raw REPL, with no new dependency. `mpy_exec` (confirmed)
  runs code and returns stdout and stderr, interrupting it at the deadline.
  `mpy_put` (confirmed) writes files of up to 32 KiB in chunks. `mpy_list` lists
  them. They share serial_write's port checks, budget and audit. The new matrix
  rows `micropython.*` are experimental with no validated board.
- The bar panel shows each board's journal label ("greenhouse-node · Arduino
  Uno"). `scan-boards.sh` output now carries `label`.
- `pi_discover` lists Raspberry Pis on the LAN from mDNS SSH adverts and Raspberry
  Pi MAC vendors in the ARP cache. It is read-only, reports whether each host is
  configured and its host key known, and never adds or trusts anything. The new
  matrix row `pi.discover` is experimental.
- Serial → MQTT bridge. `serial_bridge_start` (confirmed), `serial_bridge_status`
  and `serial_bridge_stop` forward a board's JSON lines to an allowlisted MING
  topic. They are rate-limited, budgeted, stop themselves within an hour, and
  are audited at start and stop. The new matrix row `ming.mqtt.bridge` is
  experimental. `/hw-dashboard` walks through getting readings into
  InfluxDB/Grafana.
- `[flash] max_uploads_per_hour` (default 30, 1-1000) caps uploads per physical
  board, including failed ones, which still erase flash. `CLAUDE.md` now lets
  Claude flash without a go-ahead each time only after the user says so in the
  session, and the cap still applies. Rolling budgets now take a window, and the
  existing one-minute budgets are unchanged.
- `decode_crash` turns ESP32 panic and abort reports (Xtensa backtraces, RISC-V
  MEPC/RA) into function, file and line, with inlined callers. It uses the
  toolchain's addr2line and the ELF that `upload_sketch` now keeps from each
  flash (the last 3 per board). `/hw-build` sends crashes to it.
- `wiring_check` checks a wiring plan against the board profile
  deterministically: pins, reserved and caution pins, capabilities, voltage
  domains, current limits, inductive loads, pin conflicts, and I2C pull-ups,
  lines and addresses. `/hw-wire` now runs it before any code is written.
- A read-only I2C bench probe (`omarchy_probe`, copied into each project folder;
  compiles for AVR, ESP32/S3, RP2040, STM32 and UNO R4), the `/hw-probe` command,
  and `identify_i2c`. The tool names devices from their address and chip-ID
  register using `peripherals.toml` (34 common parts) and cross-checks
  parts.toml.
- `fingerprint_board` identifies boards behind generic USB bridges from what they
  print at reset. It recognises ESP32/S2/S3/C3/C6 ROM banners, MicroPython and
  CircuitPython banners, and the `/hw-build` firmware line. With the new
  `[flash] allow_fingerprinted = true`, `upload_sketch` accepts a recently
  fingerprinted ESP32 for an FQBN its ROM vouches for, and logs the relaxation to
  the audit log first. The matrix row `board.fingerprint` is experimental.
- Plug in → Claude proposes. The bar widget notices newly plugged boards and
  posts a notification with **Start with Claude** and **Serial monitor**
  buttons. It skips boards present at startup and anything back within 60 s.
  The panel shows the same button next to each board. `bin/start-project.sh`
  creates a project folder with `CLAUDE.md`, `board.json` and the `/hw-propose`,
  `/hw-wire` and `/hw-build` commands plus a `hardware-project` skill, then opens
  Claude Code in it. New widget settings are `notifyOnArrival` (default on) and
  `notifyUnknownAdapters` (default off).
- `parts_inventory` reads the user's `~/.config/omarchy-hardware/parts.toml` (see
  `examples/parts.toml`), so project suggestions start from parts on hand. It
  can filter by kind and interface. The file must be a regular file you own,
  symlinks are refused, and every field is validated and bounded.
- `serial_expect` waits for a device line that contains some text, starts with
  it, or is a JSON object with given keys and values, and returns the line with
  bounded context and `untrusted: true`. It is how Claude checks a board after
  flashing it. Waits are capped at 30 s. There is no regex mode, because a
  backtracking pattern could freeze the server.
- Board journal. `upload_sketch` records each successful flash (time, FQBN,
  sketch folder, artifact digest) against the physical board, recognised by USB
  vendor, product and serial number. `board_history` returns the record and
  `board_label` names the board; `describe_board` includes the label. Boards
  without a USB serial number are not tracked. The files are private, in
  `~/.local/state/omarchy-hardware/boards/`. The new error code is
  `JOURNAL_UNAVAILABLE`. The upload result now also carries `sketch_dir`,
  `artifact_digest` and `journal`.
- `board_profile` and the `hardware://board-profiles` MCP resources return a
  board's pinout, logic voltage, 5 V tolerance, current limits, reserved pins and
  caution pins. This lets Claude read pin facts instead of recalling them. There
  are profiles for Uno R3, Nano, Mega 2560, ESP32-DevKitC, Pico, Pico W,
  Nucleo-64 F401RE/F411RE/F446RE and the Raspberry Pi 40-pin header, written from
  manufacturer documents and not physically validated. `describe_board` now
  returns the matching `profile_id`. The new `PROFILE_NOT_FOUND` error code is
  returned rather than a guessed profile.
- `docs/ming-tutorial.md`: connecting Claude to an existing MING stack. It covers
  least-privilege credentials per service, transport rules, the `[ming]` config,
  checking with `ming_status`, common errors, and enabling writes one at a time.

### Fixed
- Bar panel: connected boards come before the supported-board catalog, which
  is collapsed to one clickable line; with 68 entries it pushed the boards out
  of view. Pico BOOTSEL volumes and HID-only boards are described ("BOOTSEL,
  not mounted", "HID only, no serial port") instead of shown as a red
  "no access". A scan error names its cause, a failure of the status script is
  no longer labelled as a `config.toml` problem, and the panel says whether
  flashing is allowed.
- Arrival notifications keep working at the slowest allowed scan interval (60 s),
  where the fixed 60 s grace window re-primed on nearly every scan. Two boards
  reporting the same USB serial are both tracked, and a board the panel hides
  is not announced.
- `doctor.sh` checks the MCP server's packages with `find_spec` instead of
  importing asyncua: about 0.05 s instead of 1.4 s of CPU. The panel runs it at
  most once a minute from the scan timer, and at once when opened. It also asks
  for the `rp2040:rp2040` core when a Pico is attached, and still prints its JSON
  when `USER` is unset.
- `scan-boards.sh` and `panel-status.sh` keep stderr out of the JSON on stdout, so
  a warning on a successful run no longer shows up as "could not scan".
- `bin/hardware-mcp` no longer writes `__pycache__` into the plugin folder the
  shell watches.
- The panel registers its IPC target, so `qs ipc call io.github.sergiudanstan.hardware
  toggle` works from a keybind.
- `bin/test-native.sh` runs from any directory; CI now runs it (plus an
  AddressSanitizer/UBSan build), shellchecks it, and lints `.github/scripts` and
  `mcp/hardware_validation`.
- README: `asyncua` in the requirements, `dialout`, read-only Modbus in the Weintek
  summary, `serial_bridge_stop`, the 2026-09-21 Uno re-run, and the UF2 write path
  in the security list (also in SECURITY.md and the threat model).
- The Slack bridge keeps running when Slack rejects a reply (rate limit,
  `not_in_channel`) or an event has an unexpected shape; a reset or stalled
  WebSocket handshake is retried with backoff and its socket closed.
- MQTT: a stalled or reset TLS handshake is reported as an MQTT error instead
  of escaping as a raw `TimeoutError` (which failed all of `ming_status` and
  ended serial bridges silently). Long subscriptions send PINGREQ at half the
  keepalive, so the broker no longer drops a 30 s listen at 15 s. A malformed
  PUBLISH no longer discards the messages collected before it.
- InfluxDB: a tag or field named `error` is data, not a failed query; a
  measurement starting with `#` (a line-protocol comment, silently dropped) is
  refused; `influx_query` reports `truncated` only when more points matched.
- A URL that answers with something other than HTTP is an `HttpError`, and one
  failing target no longer fails the whole `ming_status` report.
- Serial→MQTT bridges drop `NaN`/`Infinity` readings (not JSON), publish
  nothing after `serial_bridge_stop`, keep their port reserved until their thread
  ends, and audit `serial_bridge_started` only after the registry accepted them.
- A failed SSH connection during Pi tool detection is reported instead of being
  cached as "pinctrl not installed" until the server restarts. `pi_status`
  reports a reachable Pi without pinctrl as `backend: null`. Compute Modules
  3/4/5 get a generation, in Python and in the native core, which also rejects
  `nan`/`inf` load averages.
- `hardware_validation/run_uno.py` honours `OMARCHY_HARDWARE_ARDUINO_CLI` and
  saves the checks that ran when a step fails.
- An InfluxDB response with a bare carriage return inside a CSV field is reported
  as an `HttpError` instead of escaping as `csv.Error`. Found by the new seeded
  fuzz tests (`mcp/tests/test_fuzz_parsers.py`). They feed random input to every
  parser of device or network bytes (MQTT packets and PUBLISH, InfluxDB CSV, the
  bridge line filter, crash reports, fingerprint banners, MicroPython listings,
  Modbus replies, HTTP answers) and require each to return or raise its own
  error type.
- A running Pico W or Pico 2 W (arduino-pico PIDs `f00a`/`f00f`) is identified
  instead of refused as unknown, and a running Pico 2 (`000f`, the RP2350 BOOTSEL
  PID) is no longer listed as a BOOTSEL device when it has a serial port. HID
  sketches, which flip PID bits, are named by their USB product string. `2e8a:0009`
  is no longer called a Pico W: it is also pico-sdk's RP2350 CDC PID. Serial RP2
  boards list both FQBNs of their chip family in `compatible_fqbns`.
- `upload_sketch` accepts FQBN menu options on serial boards
  (`esp32:esp32:esp32s3:PSRAM=opi`), as it already did for BOOTSEL. Options the
  identification fixed, such as a Nucleo's `pnum`, still have to match.
- Every `upload_started` audit record is closed by `upload_finished`, including
  when arduino-cli times out or a UF2 copy fails.
- A UF2 copy whose writeback fails because the Pico already rebooted (EIO/ENODEV
  after every byte was written, with the volume gone) is reported as flashed with a
  note, not as a failed copy that invites a retry.
- UF2 copies do not follow symlinks, and only FAT volumes count as BOOTSEL drives.
- A timeout kills arduino-cli's and esptool's whole process group, so avrdude,
  picotool or esptool cannot keep writing flash after the tool gave up. A failed
  or timed-out flash backup leaves no partial image, and the read timeout covers
  32 MB flash.
- Changing a budget limit in `config.toml` no longer resets what was spent.
- A missing `/dev/ttyACM*` or a stale by-id link given to `upload_sketch` reports
  "not connected" instead of a UF2 volume error.
- All RP2040 boards in BOOTSEL report the same serial, so they no longer share
  one journal entry, label and upload history.
- Native-USB and DFU ESP32 boards upload without an esptool `read-mac`; behind a
  USB-serial bridge, a failed MAC read falls back to the USB key.
- `upload_sketch` refuses a port bridged to MQTT instead of silently stopping the
  bridge. `fingerprint_board` refuses BOOTSEL volumes and HID ids before opening
  them. A session that died on unplug no longer blocks fingerprint, backup or
  restore, and this server's own descriptor no longer counts as "another process".
- The Slack `observe` tier no longer includes `mpy_list`: listing files stops the
  board's MicroPython program.
- A `config.toml` with a TOML syntax error or invalid UTF-8, a non-table `pi`,
  `serial` or `flash` section, or an unparsable URL or port
  (`opc.tcp://hmi:99999`, `http://[zz]`) is reported as a config error naming the
  problem. Before, every tool failed with "failed unexpectedly" and the bar panel
  showed a Python traceback.
- An OPC UA target with a security mode but no `trust_list` is refused when the
  config loads, not only when each OPC UA call is made.
- An audit log with invalid UTF-8 is reported as a broken chain at that line
  instead of crashing `audit_status` and the panel.
- The arrival notification offers "Serial monitor" only for an absolute
  `OMARCHY_HARDWARE_ARDUINO_CLI`, matching the MCP server's rule.
- UF2 uploads flush and sync the destination before reporting success; writeback
  errors are reported as upload failures.
- BOOTSEL uploads accept explicit Pico W and Pico 2 W FQBNs in their matching
  RP2040/RP2350 family. Discovery lists compatible choices and explains that the
  ROM cannot identify the wireless variant; cross-family uploads stay refused.
- Pico 2 BOOTSEL devices (`2e8a:000f`) use the UF2 upload path and retain their
  RP2350 identity before the volume is mounted. Debug Probes (`2e8a:000c`) no
  longer claim to be Pico 2 W boards. HID discovery requires a known board ID
  and a HID interface, excluding unrelated Raspberry Pi USB devices.
- BOOTSEL volumes mounted under Unicode paths are listed: `/proc/mounts` is decoded
  with the four octal escapes the kernel writes, not `unicode_escape`.
- A missing or ambiguous UF2 is refused before the flash budget and `upload_started`
  audit entry, so a Pico BOOTSEL upload without a single image does not spend the
  hourly cap or close a serial session.
- UF2 volumes are accepted only when `INFO_UF2.TXT` has `Board-ID` `RPI-RP2`,
  `RPI-RP2350` or `RP2350`, not when those strings appear in another field.
- A spent flash budget no longer tears down an open serial session. The port is
  closed only after the hourly cap accepts the write; a `RATE_LIMITED` Arduino
  upload leaves the caller's session id valid. ESP32 uploads still close first
  (esptool `read-mac` needs the port) and return the restored `session_id` with
  the error so the port is not left held by an orphan.
- ESP32 uploads and restores share one hourly cap, keyed by the chip's factory
  MAC. Two boards behind CP210x bridges that both report serial `0001` no longer
  share an upload allowance, and a restore no longer gets a second cap of its own.
- ESP32 backups are keyed by chip MAC, not USB identity. Two boards behind CP210x
  bridges that both report serial `0001` no longer share a folder, where keeping
  the last 3 could delete the other chip's backups.
- The flash budget is charged only after a request passes its checks, just
  before the programmer runs. A forged or expired token, a missing artifact or a
  MAC mismatch no longer uses up a board's hourly allowance.
- While a serial→MQTT bridge runs, `serial_write`, `serial_query` and
  `serial_clear` also refuse its port, so nothing can reach the topic without
  confirmation or steal its lines.
- The bar widget no longer announces boards that were already plugged in after
  the board scan hung or failed for over a minute.
- The ELF of an upload is chosen as `<sketch>.ino.elf`, or a single ELF anywhere
  in the build. The upload result says `elf_kept`, and why when it is false,
  rather than failing silently later in `decode_crash`.
- An addr2line timeout or exec failure is reported with a fix, not as an
  unexpected error. MicroPython runs report `left_raw_mode`.

## [0.1.4] - 2026-09-18

### Added
- `weintek_hmi_identify` reads the standard OPC UA Server object of a listed Weintek
  endpoint (product, manufacturer, software version and build, server state and
  times, namespace array) over the endpoint's configured security. It needs only the
  endpoint in `[[weintek.opcua]]`, not an application node. Read-only and
  experimental; every Weintek operation in the support matrix is now implemented.

## [0.1.3] - 2026-09-18

### Added
- `weintek_opcua_read` and `weintek_opcua_write` are implemented against the HMI's
  built-in OPC UA server, using `asyncua` (LGPL-3.0-or-later, now in the hashed
  lockfile with its dependencies). Writes convert the text value to the node's own
  scalar type with range checks, return the previous and new values, need
  `confirm=true`, and are audited and rate-limited per node.
- `weintek_mqtt_publish` is implemented. It publishes one UTF-8 value (up to 4096
  bytes, QoS 0 or 1, optional retain) to a host, port and topic that exactly match
  a `[[weintek.mqtt]]` entry, over TLS unless that target sets `allow_insecure`.
  It requires `confirm=true`, spends `[pi] actuation_budget_per_min` for that
  topic, and writes `weintek_mqtt_publish` / `_done` / `_failed` audit records.
  Marked experimental: tested against an in-process broker, not a physical panel.
- `weintek_mqtt_subscribe` listens on one exact `[[weintek.mqtt]]` topic for 1-30
  seconds and returns up to 100 messages, the retained value first. Messages on
  other topics are dropped. Read-only and experimental.
- `weintek_modbus_read` reads LB bits and LW/RW words from a Weintek HMI whose
  EasyBuilder Pro project runs the MODBUS Server driver, using the manual's address
  mapping. Targets are `[[weintek.modbus]]` entries with exact `read` ranges such
  as `"LW-100:16"`; each needs `allow_insecure = true`, since Modbus TCP has no
  authentication or encryption, and no write tool is offered. The client uses the
  standard library only. The panel lists Modbus targets with the other Weintek ones.
- The bar panel has a Targets section: configured Raspberry Pi and Jetson hosts,
  MING targets by name, Weintek MQTT targets, and whether the audit log's chain is
  intact (with the first broken line if not). It comes from the new offline
  `bin/panel-status.sh`, which reads `config.toml` and `audit.log` and contacts
  nothing; the panel runs it when opened or on `r`, not on the scan timer.
- `serial_query` takes `append_newline` (default true), like `serial_write`, so a
  protocol that must not see a trailing newline can be queried in one call.

### Changed
- CI lints the test suite with `ruff` as well as the package. Fake credentials in
  tests are exempt from the hardcoded-secret rules; long lines were wrapped.

### Fixed
- `setup.sh` and `doctor.sh` check for `asyncua` as well as `mcp` and `pyserial`,
  so an existing install is told to install the new dependency (the bar panel shows
  it as a setup step) instead of skipping the step because the old ones import.

### Security
- OPC UA sessions with a security mode now require the HMI's certificate to be
  pinned with `trust_list`; without it the encrypted channel would accept any
  server answering at that address.

## [0.1.2] - 2026-09-18

### Added
- MING stack tools, for the MQTT/InfluxDB/Node-RED/Grafana setup a Pi or lab
  machine usually publishes into, on this machine or a remote one: `ming_status`,
  `mqtt_subscribe`, `mqtt_publish`, `influx_measurements`, `influx_query`,
  `influx_write`, `nodered_flows`, `nodered_inject`, `grafana_dashboards` and
  `grafana_annotate`, configured under `[ming]` with named targets. Topics,
  buckets and inject nodes are allowlisted; subscribe filters can be narrowed
  but not widened. InfluxDB is queried through typed parameters, never raw Flux,
  and written through escaped line protocol. Node-RED flows can be read and
  inject nodes triggered, but not deployed. Writes need `confirm=true`, count
  against `write_budget_per_min` and are audited before they are sent. The MQTT
  3.1.1 and HTTP clients use only the standard library, so no dependency was
  added. Experimental: tested against in-process fakes and run end to end
  against `examples/ming-stack`. Support-matrix family `ming_stack`.
- `examples/ming-stack`: a Docker Compose file running Mosquitto, InfluxDB,
  Node-RED and Grafana with TLS, digest-pinned images and a bootstrap script
  that writes the matching `config.toml` block. Claude's credentials are scoped
  on the services too: a Mosquitto ACL, bucket-scoped InfluxDB tokens, a Grafana
  Viewer service account, and a Node-RED token that can read flows and press
  inject buttons but not deploy. Its CA is name-constrained to the stack's own
  names and addresses, so it can be trusted in a browser safely.
- `examples/ming-stack/demo`: a greenhouse demo for Omarchy. A simulated device,
  a Node-RED bridge into InfluxDB, a provisioned Grafana dashboard, desktop
  notifications, and a walkthrough of Claude cooling the greenhouse with the
  plugin's tools.
- MQTT passwords can come from a mode-600 file (`password_file`) as well as an
  environment variable, since Claude Code starts the MCP server and an exported
  variable has to reach its environment.
- `audit_status` MCP tool: verifies the audit log's hash chain and names the first
  record that does not follow.
- CI builds the .NET adapter contracts, which shipped in the plugin but were never
  compiled; audits the CI toolchain's own dependencies for known vulnerabilities;
  and verifies that the countable claims in `docs/threat-model.md` still match the
  repository, so the evidence offered to third parties cannot quietly go stale.
- Releases attest an archive of the plugin tree, not only the sdist and wheel. The
  marketplace installs this repository, so provenance for the wheel alone covered
  an artifact nobody runs.
- Physical validation on an Arduino Uno through the MCP server: discovery, serial
  sessions, compile, upload with token + confirm, and upload refusal paths (26/26
  checks). Results in `docs/hardware-validation.md`, repeatable with
  `mcp/hardware_validation/run_uno.py`.
- `supported_boards` on support-matrix rows lists the exact FQBNs an operation was
  physically validated on. All six microcontroller operations list
  `arduino:avr:uno`; the family stays experimental for other boards.
- STM32 in the hardware check: `hardware_report` lists `stm32_usb_devices`
  (ST-LINK V1/V2 probes and the DFU bootloader, which have no serial port), more
  ST-LINK V2-1/V3 and STM32 USB CDC IDs are named, and `doctor.sh` reports a
  missing `STMicroelectronics:stm32` core or probe udev access while an STM32
  device is connected.
- Nucleo boards are identified from their ST-LINK drive label (`NOD_F411RE`),
  giving a named board and an `STMicroelectronics:stm32` FQBN for 24 listed
  Nucleo-32/64/144 parts; other Nucleo labels are named without an FQBN.
- `examples/stm32-servo-sweep`: continuous servo sweep on a Nucleo-F411RE (D3),
  clamped to 0..50 degrees and attached at 0 so it never passes the 90 degree
  default.
- Project-owned hardware capability reference available through the read-only
  `get_hardware_reference` MCP tool and `python -m omarchy_hardware.reference`.
  Includes existing operation bindings and a redacted policy snapshot, plus an
  MHS preparation plan; does not claim Model Hardware Standard compatibility.
- Remove automatic Claude MCP registration and unpinned executable installation;
  setup now leaves agent configuration and third-party tool installation to the user.
- Restrict setup discovery to system tool directories and use fixed absolute
  defaults for Python, sudo, usermod, SSH, and Arduino CLI.
- Add `bin/test-native.sh`, a repeatable C11 validation command used by CI.
- Read-only `jetson_status` and `jetson_inventory` on a separate `[jetson] hosts`
  allowlist. No GPIO, no `pinctrl`.
- Add USB identification and FQBN mappings for 30 additional Arduino-compatible boards
  including Arduino UNO R4 WiFi, Nano ESP32, GIGA R1, Portenta H7, MKR family, Raspberry Pi
  Pico 2 (RP2350), Adafruit Feather/QT Py/Trinket/CircuitPlayground, Seeed XIAO RP2040/nRF52840,
  SparkFun Pro Micro, STM32 Nucleo, and BBC micro:bit v2.
- USB IDs for Arduino Due/Zero/MKR/UNO R4 Minima, Pico W, and Seeed XIAO SAMD21.
  PJRC Teensy is named as a vendor but not flashable.
- `setup.sh --dry-run` prints the commands that would run and makes no changes.
  Setup also checks for `python3` (and `sudo` when a group change is needed)
  before mutating anything.
- Helper scripts resolve their plugin directory without GNU `readlink -f`.
- Regression tests for SSH argv construction, unapproved hosts, upload preflight
  (unknown/replaced/disconnected boards, confirmation, session restore), and
  setup `--dry-run`.
- `docs/hardware-validation.md` — a log to fill in when physical boards and a
  Pi are actually tested. Empty on purpose until then.

### Changed
- Reopening a serial port at a different baud is an error until the session is closed.
- GPIO `read_pin` accepts stdout only for the requested BCM number.
- Weintek tools return `UNSUPPORTED_OPERATION` until a live client is wired, without
  revealing allowlist membership.
- C# adapters require an identity allowlist before talking to a remote endpoint.
- CI installs runtime deps from the hash lockfile and runs the native C test.
- Align C# adapter operation ids with the Python support matrix, mark
  unimplemented industrial and Jetson operations unavailable, and require
  `confirm=true` for GPIO mode changes and writes.
- Deduplicate the support matrix, drop leftover Weintek generic HMI/PLC rows,
  redact board serials in `hardware_report`, and stop storing the raw config
  table on `Config`.
- Expand `pi_inventory` with Pi generation, tool presence, throttling flags,
  root filesystem usage, and eth0/wlan0/end0 operstate.
- Add a redacted read-only `hardware_report` for local lab state and capability
  reporting without exporting remote hostnames or credentials.
- Add a hardware support matrix and `list_capabilities` so each family reports
  `supported`, `experimental`, or `unsupported` operations, with
  `UNSUPPORTED_OPERATION` for work that is not implemented.
- Add `pi_inventory`, a bounded read-only Raspberry Pi capability report for
  model, OS, kernel, GPIO backend, temperature, and load.
- Add a typed capability record for hardware adapters.
- Add a C native-core foundation and C# orchestration project for the staged
  migration away from Python in performance-sensitive paths.
- Add typed C# adapter contracts with explicit read-only, state-changing, and
  destructive operation classes.
- Add a read-only C# Raspberry Pi adapter contract for bounded model, OS,
  kernel, thermal, and load diagnostics.
- Add a separate read-only Jetson adapter contract for Orin-oriented inventory
  and telemetry paths; it does not assume Raspberry Pi GPIO compatibility.
- Add native microcontroller identity and operation contracts for Arduino,
  ESP32, and RP2040 workflows while preserving existing flash gates.
- Add read-only-first Siemens LOGO! and S7-1200 PLC identity/tag contracts with
  explicit destructive-operation classification.
- Add Schneider Modicon PLC and Weintek HMI families to the support matrix as
  unsupported until typed, allowlisted adapters exist.
- Make OPC UA and MQTT the Weintek HMI transports, with exact endpoint/node/
  topic allowlists, `weintek_opcua_read` / `weintek_opcua_write` /
  `weintek_mqtt_publish` tools, and no live client until a later PR.

### Fixed
- `upload_sketch` reopens a serial session that was open before flashing with the
  configured `write_timeout_ms` instead of the 2 s default, and returns the new
  `session_id`; the id the caller held no longer exists after the reopen.
- `audit_status` reports a log line that is valid JSON but not an object as a broken
  record instead of failing with an unexpected error.
- `weintek_mqtt_publish` and `policy.check_weintek_mqtt` default to port 8883, matching
  the TLS-by-default transport.
- `docs/threat-model.md` claimed `analyze python` was a required status check on
  `main` when it was not, reported a test count that had been stale for months,
  described the OpenSSF Scorecard alerts as dismissed when they are open, and
  listed the Weintek allowlists as an active control although the tools return
  `UNSUPPORTED_OPERATION` before reaching them. All four are corrected, and
  CodeQL and the native core are now required checks.
- A comment in `gpio_ssh.py` claimed `ssh` was resolved through `PATH`; it has
  been an enforced absolute path since 0.1.1.
- Upload a verified private copy of compile artifacts so concurrent rebuilds cannot
  replace firmware after verification; remove the copy after success or failure.
- Drain and discard in-flight serial input before queries, serialize other reads,
  writes and clears with queries, and preserve ordinary read deadlines.
- Mark failed serial readers closed and let `serial_open` reconnect after a disconnect.
- Remove serial-bearing USB by-id paths from redacted hardware reports.
- Report Jetson SSH failures instead of declaring an unreachable host healthy.
- Populate the widget catalog from identified board targets, including Arduino Uno;
  omit ambiguous ST-LINK and micro:bit targets.
- Honor `showWhenNoBoards` independently of supported-catalog display.
- Install the MCP server with `--no-build-isolation` in setup and CI, and pin the
  `setuptools` build backend with hashes in `mcp/requirements.lock`, so installing no
  longer downloads an unpinned build backend from PyPI.
- Make `setup.sh` and `doctor.sh` check `arduino-cli` and `ssh` at the exact absolute
  paths the MCP server executes instead of any copy on `PATH`, and reject relative
  overrides the same way the server does.
- Stop the missing-`arduino-cli` error from telling users that `setup.sh` installs it.
- Correct stale `setup.sh` header and dry-run text left over from removed install steps.
- Address CodeQL findings: explain intentionally ignored load-average parse errors,
  move a side-effecting call out of a test `assert`, and test group- and
  world-accessible config rejection through `load()` without creating a group- or
  world-accessible file.
- Prevent serial writes from hanging indefinitely on PTYs or disconnected
  adapters by avoiding an unbounded POSIX `tcdrain()` call.
- Reject SSH hosts that start with `-` or contain `/`, so a configured destination
  cannot be parsed as an ssh option or a path.
- Re-check the GPIO host allowlist immediately before constructing the ssh argv.
- Place `--` *before* the SSH destination. OpenSSH treats `--` after the host as
  the first word of the remote command, which meant GPIO tools could never run
  `pinctrl` or `raspi-gpio` on a real Pi.
- Stop calling `Serial.flush()` after writes. On POSIX that is `tcdrain()`, which
  can block indefinitely on PTYs and some disconnected adapters.
- Close a dead serial session before opening the same port again.
- Report serial-session restore failures after an upload instead of swallowing them.
- Quote the setup script path when the panel launches a terminal or editor.

### Security
- Audit records no longer fork when several MCP servers write at once. Every Claude
  Code session starts its own server; appends now hold an exclusive `flock` on
  `audit.log` and re-read the chain head under it, so `audit_status` no longer
  reports a concurrent write as tampering. Records carry the writing process's `pid`.
- Serial writes and queries, GPIO changes and MING writes now record their outcome
  (`<event>_done` or `<event>_failed` with the error code) after the intent record,
  as firmware uploads already did. If the outcome cannot be written the result
  carries an `audit_warning` instead of hiding an operation that already happened.
- GPIO mode and level are validated before the actuation budget is charged and the
  audit record is written, so a rejected call no longer logs a change that never happened.
- Credential-file errors from the MING clients no longer include the file's path.
- Every operation that changes physical state is now recorded before it happens,
  in `~/.local/state/omarchy-hardware/audit.log`. Serial writes, GPIO mode and
  level changes and firmware uploads are refused outright if the record cannot be
  written. Records are chained with SHA-256 and the new `audit_status` tool
  reports the first line that no longer follows its predecessor, so a history
  rewritten by anything running as the user is visible rather than silent.
  Previously only flashing was audited, to `flash.log`.
- OPC UA and MQTT targets carry a transport security context, defaulting to
  `Basic256Sha256` / `SignAndEncrypt` with a client certificate, and to TLS on
  port 8883. Reaching an endpoint unsigned, unencrypted or in cleartext now
  requires `allow_insecure = true` on that exact target. `policy.check_weintek_*`
  return the validated target, so no code path can produce an authorised endpoint
  without the settings needed to reach it safely. The same shape is mirrored in
  the .NET adapter contracts, which previously could not express an authenticated
  session at all. The tools themselves remain unimplemented.
- GPIO writes are rate-limited per host and pin (`[pi] actuation_budget_per_min`,
  default 120). Only serial traffic was capped before.
- `bin/scan-boards.sh` pins `PATH` and runs `/usr/bin/python3` with `-s`, matching
  `setup.sh` and `doctor.sh`. The bar widget runs it unattended every few seconds,
  and it was the one script that still resolved its interpreter through the user's
  environment.
- FQBNs are validated against a format before reaching `arduino-cli` argv, rather
  than relying on that parser to reject a value beginning with `-`.
- Unexpected exceptions no longer return their message to the model; the type is
  reported and the detail goes to stderr. Exception text routinely carries the
  absolute paths and hostnames that `hardware_report` deliberately redacts.
- Finish compile→upload artifact binding: `compile_sketch` digests the reported
  build directory, mints a token for that path+digest, and refuses missing
  arduino-cli build output. Uploads resolve the artifact path, reject symlink
  trees, and pass only the resolved directory to `arduino-cli`.
- Open `config.toml` with `O_NOFOLLOW` and validate permissions on the open fd
  to close the symlink TOCTOU window.
- Require `confirm=true` for `serial_write` and `serial_query`; refuse writes to
  unidentified adapters unless `[serial] allow_unknown = true`.
- Default `[flash] allow` to false and require `sketch_roots` when flashing is enabled.
- Bind upload tokens to USB serial when sysfs reports one, and encode token fields
  as JSON so `|` cannot collide.
- Pin SSH `ForwardAgent`, `ForwardX11`, `PermitLocalCommand`, port forwarding, and
  `ProxyCommand` off; do not list `[pi] hosts` in tool errors.
- Treat Espressif `303a:1001` as an unknown adapter (S2/S3 share that PID).
- Refuse config files that are symlinks or owned by another user; create config and
  the flash log with mode `0600` from the start.
- Require existing SSH host keys instead of accepting new keys automatically.
- Reject unsafe hardware configuration values and custom GPIO allowlists that
  include BCM 0 or 1.
- Require a writable, fsynced flash audit log before starting an upload.
- Recheck the connected board's suggested FQBN before flashing.

## [0.1.1] - 2026-09-11

### Fixed
- **The `pinctrl` output parser was broken for almost every real format.** It assumed at most
  one optional pull token, so `26: ip -- | lo`, `26: op -- -- | lo`, `6: op dl pu | lo` and
  `17: op dh | hi` were all silently skipped — only the `a3 pu` shape parsed. On a real Pi,
  `gpio_list_pins` would have returned little or nothing and `gpio_read_pin` would have failed
  outright. The parser now reads the whole flag run, and also reports drive state (`dh`/`dl`).

### Added
- Upload-token regression tests: the token is bound to the exact sketch, board and expiry it
  was minted for, and a forged signature or extended expiry is rejected.
- GPIO parser regression tests covering the real `pinctrl` and `raspi-gpio` output formats
  (52 tests total, none requiring hardware).

### Changed
- Documentation now distinguishes what is actually verified. `compile_sketch` is verified end
  to end through the MCP server, producing a real `.hex`; only the final `upload_sketch` write
  to a board and Pi GPIO remain unverified against physical hardware.

## [0.1.0] - 2026-09-10

First release.

### Added

**The plugin**
- Quickshell bar widget listing connected USB development boards, with a panel showing
  each board's port, identity and accessibility, and a banner reporting outstanding setup.
- MCP server exposing 18 tools to Claude Code.
- Board discovery via sysfs with VID/PID identification for Arduino, ESP32, RP2040 and
  common USB-serial bridge chips.
- Serial sessions owned by the server process and drained by a background thread into a
  bounded ring buffer, so a read never blocks indefinitely on a silent device.
- Sketch compiling and flashing through `arduino-cli`, gated by a compile-minted HMAC
  token plus explicit confirmation.
- Raspberry Pi GPIO over SSH using fixed `pinctrl`/`raspi-gpio` argv against host and pin
  allowlists. No tool runs arbitrary commands on the Pi.
- `bin/setup.sh`: one-time, idempotent, user-run setup with a `--check` mode.

**Assurance**
- 26 tests requiring no hardware, using PTY pairs, including adversarial path-escape cases.
- CI on every push: the suite on Python 3.11–3.13 (3.14 non-blocking), `shellcheck`,
  manifest validation mirroring Omarchy's own validator, a symlink guard, and a check that
  the three version strings agree.
- Security tooling: `ruff` with the flake8-bandit ruleset, `pip-audit` against the
  lockfile, and `zizmor` auditing the workflows. CodeQL and OpenSSF Scorecard weekly.
- `mcp/requirements.lock`: 29 packages pinned with hashes, covering all transitives.
- GitHub Actions pinned to full commit SHAs; workflow tokens default to `contents: read`
  and no checkout persists credentials.
- `SECURITY.md` with a private reporting channel, response targets and explicit scope;
  `docs/threat-model.md`; `CONTRIBUTING.md`.
- Release artifacts carry build provenance and a CycloneDX SBOM.

### Known limitations
- Flashing and Raspberry Pi GPIO are implemented and guarded but have **not** been verified
  against physical hardware.
- QML is not statically linted in CI: `qmllint` needs Qt plus Quickshell type registrations
  that hosted runners do not provide. `BoardsModel.js` is syntax-checked instead.
- Single maintainer, so OpenSSF Scorecard's Code-Review and Contributors checks cannot pass.

[Unreleased]: https://github.com/sergiudanstan/omarchy-hardware/compare/v0.2.4...HEAD
[0.2.4]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.2.4
[0.2.3]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.2.3
[0.2.2]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.2.2
[0.2.1]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.2.1
[0.2.0]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.2.0
[0.1.5]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.1.5
[0.1.4]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.1.4
[0.1.3]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.1.3
[0.1.2]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.1.2
[0.1.1]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.1.1
[0.1.0]: https://github.com/sergiudanstan/omarchy-hardware/releases/tag/v0.1.0
