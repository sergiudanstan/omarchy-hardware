# Threat model

Written for someone deciding whether to allow this plugin on a managed machine. It states what
the plugin can do, what constrains it, and what it does not defend against.

## What this is

Two components shipped together:

1. **An MCP server** (Python) that Claude Code launches over stdio. It exposes tools for USB
   serial I/O, compiling and flashing Arduino sketches, Raspberry Pi GPIO over SSH, reading
   and writing a MING stack (MQTT, InfluxDB, Node-RED, Grafana) over the network, and
   querying the hardware support matrix. Unimplemented families return
   `UNSUPPORTED_OPERATION`.
2. **A Quickshell bar widget** (QML) that lists connected boards and reports setup state.

## Trust boundaries

```
┌── Claude (UNTRUSTED INPUT) ────────────────────────────────────┐
│  Tool arguments may be adversarial: prompt injection from a    │
│  web page, a repo, or serial output the model just read.       │
└───────────────────────┬────────────────────────────────────────┘
                        │ MCP over stdio, local pipe, no network
┌───────────────────────▼────────────────────────────────────────┐
│  MCP server — user's UID, NOT root, unsandboxed                │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ policy.py — the single choke point                       │  │
│  │  · device allowlist, re-checked AFTER realpath           │  │
│  │  · SSH host allowlist   · BCM pin allowlist              │  │
│  │  · per-port write budget · per-pin actuation budget      │  │
│  │  · transport security for OPC UA / MQTT targets          │  │
│  │  · MING targets, topics, buckets, inject nodes by name   │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ audit.py — chained log; an actuation that cannot be      │  │
│  │ recorded is refused, not performed                       │  │
│  └──────────────────────────────────────────────────────────┘  │
└───────┬─────────────────────────────────┬──────────────────────┘
        │ /dev/ttyACM* /dev/ttyUSB*       │ ssh, argv only, shell=False
┌───────▼───────────────┐         ┌───────▼───────────────────────┐
│ USB board (untrusted  │         │ Raspberry Pi (separate host,  │
│ output — may be junk  │         │ user-configured, key auth)    │
│ or hostile bytes)     │         │ fixed pinctrl/raspi-gpio/cat/ │
│                       │         │ df/vcgencmd verbs only        │
└───────────────────────┘         └───────────────────────────────┘

Separate process, no MCP access:
┌────────────────────────────────────────────────────────────────┐
│ QML bar widget inside omarchy-shell (unsandboxed, user's UID)   │
│ poll: scan-boards.sh; doctor.sh at most once a minute; no args  │
│ on panel open: bin/panel-status.sh, bin/doctor.sh, no arguments │
│ user-triggered: setup.sh in a terminal / editor (quoted path)   │
│ on arrival: bin/board-arrived.sh <validated /dev/tty port>      │
│ user-triggered: bin/start-project.sh <validated /dev/tty port>  │
└────────────────────────────────────────────────────────────────┘
```

## The central assumption

**The language model is untrusted.** Every tool argument is treated as potentially
attacker-chosen — a model can be steered by a malicious web page, a poisoned repository, or
even bytes it just read off the serial port. No control decision depends on the model behaving
well. All of it is enforced in `policy.py`.

## Privileges

- **The MCP server never runs as root** and never invokes `sudo`. It runs as the user, and can
  do anything that user could do — it is not sandboxed, and neither is any Omarchy plugin.
- **One privileged operation exists**: `sudo usermod -aG uucp $USER` (`dialout` on
  Debian-likes) in `bin/setup.sh`, run
  interactively by the user. The panel opens it in a terminal instead of raising a graphical
  polkit prompt, specifically so the user reads the command before authorising it.
- **No udev rules, no systemd units, no sudoers entries** are ever written.

## Controls, and what each actually stops

| Control | Where | Stops |
|---|---|---|
| Device allowlist re-checked after `realpath` | `policy.resolve_port` | A symlinked or swapped `/dev/ttyACM0` redirecting writes to `/dev/sda` |
| `/dev/ttyS*` excluded | `policy.DEVICE_PATTERN` | Writing to a built-in UART that is often a serial console |
| UF2 target: listed FAT BOOTSEL volume under a mount prefix, `INFO_UF2.TXT` Board-ID, `O_NOFOLLOW` copy | `policy.resolve_uf2_volume`, `boards._mountpoint_for_usb`, `flash._copy_uf2` | A Pico upload writing anywhere but a Raspberry Pi bootloader drive, including through a symlink a fake device planted on its own volume |
| Fixed argv, `shell=False`, `--` before host | `gpio_ssh._run` | Shell metacharacter injection into the Pi; `--` after the host would become the remote command |
| No arbitrary-remote-command tool exists | `gpio_ssh.py` | The whole class of "ask the model to run X on the Pi" |
| Host allowlist and existing host key | `policy.check_host`, `gpio_ssh._run`, `gpio_ssh.SSH_BASE` | Reaching a machine the user never authorised, passing a destination that starts with `-`, or trusting a new SSH key automatically |
| Separate `[jetson] hosts` | `jetson_ssh.py`, `config.py` | Running `pinctrl` on a Jetson, or mixing Pi and Jetson in one allowlist |
| Pin allowlist, BCM 0/1 excluded | `policy.check_pin` | Driving the HAT ID EEPROM pins |
| GPIO `confirm=true` | `gpio_set_mode`, `gpio_write_pin` | A single unconsidered tool call changing pin mode or level |
| Serial `confirm=true` | `serial_write`, `serial_query` | A single unconsidered tool call writing the serial port |
| Unknown adapters cannot be written | `server._require_serial_write_target` | Writing a CH340/generic USB-serial device unless `[serial] allow_unknown` |
| HMAC token + explicit `confirm` | `flash.py` | Firmware being overwritten in one unconsidered tool call |
| Verified private upload snapshot | `flash._artifact_snapshot` | A concurrent rebuild replacing firmware after the upload digest check |
| Token bound to USB serial when present | `flash.mint_token` | Flashing a swapped board that has a different USB serial |
| Sketch directory allowlist | `flash.resolve_sketch_dir` | Compiling or uploading a path outside `[flash] sketch_roots` |
| Unknown boards refuse to flash | `server.upload_sketch` | Flashing an unidentifiable device, including unidentified USB-UART adapters |
| Config refused if group/world-readable, not owned, or a symlink | `config._check_permissions` | Another local user editing the SSH host allowlist |
| SSH forwarding/proxy pinned off | `gpio_ssh.SSH_BASE` | Inheriting `ForwardAgent`, `ProxyCommand`, or `LocalCommand` from `~/.ssh/config` |
| Host allowlist not returned to the model | `policy.check_host`, `server._resolve_host` | Prompt injection reading `[pi] hosts` from error text |
| Bounded ring buffer, deadline on every read | `serial_session.py` | A silent or flooding device hanging or exhausting the session |
| A port another process holds is not opened | `server.serial_open`, `boards.still_holding` | Two readers splitting one tty's bytes (another Claude session, a serial monitor), which loses replies and garbles writes |
| Per-port rolling write budget | `policy.WriteBudget` | Sustained writes wearing flash or spamming a device |
| Per-pin rolling actuation budget | `policy.ActuationBudget` | A GPIO pin driven in a loop wearing a relay or contactor |
| Tamper-evident actuation log, refused if unwritable | `audit.require`, `audit.verify` | An actuation nobody can reconstruct afterwards, and a history quietly rewritten by anything running as the user |
| MING target, topic, bucket and inject-node allowlists | `policy.ming_*`, `policy.check_ming_*`, `config._parse_ming` | Reaching a broker, database, flow or dashboard the user did not name; a subscribe filter wider than the configured one (`filter_covers`); publishing to a wildcard or `$` topic |
| Typed InfluxDB queries and line protocol | `ming.build_query`, `ming.build_line` | Flux `to()`, `http.post` or `sql.from` through a "read" tool; a value that injects a second point, measurement or string interpolation |
| No Node-RED flow deploy | `server.py` (no tool), `support.py` (`ming.nodered.deploy` unsupported) | Function and exec nodes turning a flow deploy into a remote shell on the Node-RED host |
| MING transport: TLS unless loopback, no redirects, no proxies, bounded reads | `config._http_security`, `config._mqtt_security`, `policy._require_secure_http`, `http_lite`, `mqtt_lite` | An API token or MQTT password crossing a network in cleartext, being redirected to another host, or sent through a proxy from the environment; a service answering with an unbounded response or packet |
| MING credentials by reference only | `ming.read_secret` | Tokens in `config.toml`; a token file readable by other users or swapped for a symlink |
| MING writes: `confirm=true`, per-target budget, audit before sending | `server.mqtt_publish`, `influx_write`, `nodered_inject`, `grafana_annotate`, `policy.MingWriteBudget` | A single unconsidered call publishing to equipment; a loop flooding a topic or bucket; a write nobody can reconstruct |
| Weintek OPC UA/MQTT allowlists and transport security | `policy.check_weintek_opcua`, `check_weintek_opcua_endpoint` (identity only), `check_weintek_mqtt`, `config._opcua_security`, `config._mqtt_security` | Contacting an HMI, node, or topic the user did not list; MQTT wildcards and OPC UA credentials in URLs; reaching an HMI unsigned, unencrypted or in cleartext without an explicit `allow_insecure`. All of these are on live paths. OPC UA sessions also pin the HMI's server certificate (`trust_list`); `weintek_opcua_write` and `weintek_mqtt_publish` need `confirm=true`, spend `[pi] actuation_budget_per_min` per node or topic and are audited before and after |
| Weintek Modbus: read-only, exact ranges, explicit cleartext waiver | `policy.check_weintek_modbus`, `config._parse_weintek_modbus`, `weintek.modbus_read` | Reading HMI memory outside the listed `LB`/`LW`/`RW` ranges; any Modbus write from this plugin; a Modbus target accepted without anyone acknowledging it is unauthenticated cleartext |

## Residual risks — accepted, not solved

- **Unsandboxed execution.** Both halves run with the user's full privileges. A code-execution
  bug here is as serious as one in any other program that user runs. This is inherent to the
  Omarchy plugin system, not specific to this plugin.
- **A user who allowlists the wrong thing.** Adding a hostile host to `config.toml`, or trusting
  a malicious board, is outside what any allowlist can prevent.
- **A compromised Raspberry Pi.** Output from `pinctrl` is parsed, not trusted for control flow,
  but a hostile Pi can lie about pin state.
- **`confirm=true` is model-controlled.** Destructive MCP annotations ask the *client*
  to prompt a human; the boolean itself is just a second tool argument. A steered
  model can retry with `confirm=true`. HMAC+confirm still stops a single unconsidered
  call. A real human gate requires a client that honours `destructive_hint`.
- **Physical attacks.** Swapping a board for a device with the same USB VID/PID and
  the same USB serial defeats identification. USB identifiers are claims, not proof.
  The upload token is bound to sketch path, FQBN, USB serial (when sysfs has one),
  build path, artifact digest, and expiry. Two boards that both lack a USB serial number can still be swapped.
- **`~/.ssh/config` Host aliases and DNS.** Command-line `-o` pins host-key checking
  and disables agent/X11 forwarding, `PermitLocalCommand`, port forwards, and
  `ProxyCommand`. Canonicalization, `ProxyJump`, and a `Host` alias that points at a
  different machine remain the user's SSH configuration. The configured name must
  already have a `known_hosts` entry.
- **Local processes with the same UID.** Private upload directories isolate builds
  from ordinary concurrent rebuilds and other users. They are not a sandbox
  against a hostile process already running as the same user.
- **Late serial replies.** Query input resets discard data already received by the
  reader or queued by the OS. Hardware protocols need request IDs to distinguish
  an old reply that only arrives after a new command has been sent.
- **Serial group membership outlives the plugin.** `uucp` (or `dialout`) grants access to
  *every* serial device on the machine, for every program the user runs, and survives
  uninstalling the plugin. It is the smallest grant that makes USB serial work without udev
  rules or a setuid helper, but it is not scoped to this plugin. `sudo gpasswd -d "$USER" uucp`
  gives it back.
- **The audit log checks internal consistency, not authenticity or completeness.**
  `audit_status` detects edits that break a hash or link. A process with write access can
  truncate the tail, delete the log, or rewrite it with recomputed hashes without detection.
  An empty or absent log verifies as zero records; that is not evidence that no actuation
  occurred. Trusted checkpoints or records stored outside this user's control would be
  needed to detect those changes; this plugin does not provide them.
  Each actuation writes two records: the intent before anything moves, then `<event>_done` or
  `<event>_failed` afterwards, each with the writing server's `pid`. Every Claude Code session
  runs its own server, so appends hold an exclusive `flock` on the log and read the chain head
  under it; concurrent sessions extend one chain rather than forking it.
- **Rate budgets are per server process.** Serial, GPIO and MING budgets live in the memory of
  one MCP server. Each Claude Code session starts its own, so with several sessions open the
  effective cap on a pin or topic is that many times the configured value. The audit log is
  shared and records every one of those operations; the budgets are a brake on a runaway loop
  in one session, not a machine-wide interlock.
- **MING services are trusted to be what they claim.** A compromised broker or Node-RED can
  send the model any payload, flow name or dashboard title. Results are marked as data and
  capped in size, but their content is chosen by whoever controls the service. An inject
  node or published topic does whatever the flow or subscriber behind it does; the
  allowlist names the trigger, not the consequence.
- **Modbus TCP is unauthenticated cleartext.** `weintek_modbus_read` needs `allow_insecure`
  on each target and only reads, but anyone on the same network can read, and write, the
  same HMI memory with any Modbus client; the plugin cannot protect a register the HMI
  project exposes. Restrict the MODBUS Server's LW range in EasyBuilder Pro and keep it off
  untrusted networks.
- **Loopback cleartext.** `tls = false` and `http://` are accepted without a waiver for
  127.0.0.1 and localhost. Another local user can connect to those ports too; the services'
  own authentication is what stops them.
- **Supply chain of dependencies.** `mcp`, `pyserial` and `asyncua` (with its dependencies) are pinned with hashes and audited by
  `pip-audit` on every pull request, every day (`audit.yml`) and before every release, but their upstream integrity is
  ultimately trusted. Dependabot cannot update the hash-pinned `.lock` files; a flagged pin is bumped by hand with the
  `uv pip compile` command recorded at the top of each lock.
- **QML is not statically linted in CI.** `qmllint` needs Qt plus Quickshell's type
  registrations, which are not available on a hosted runner. `BoardsModel.js` is syntax-checked;
  `Panel.qml` is reviewed by hand.
- **Physical validation is limited to Arduino Uno.** On 2026-09-21, the installed
  MCP server passed 26 physical checks at commit `e082968`, including compilation,
  two firmware uploads, serial communication, refusal gates and session restoration.
  See the [hardware validation log](hardware-validation.md) and its redacted results.
  Pico UF2 writeback, other board families and Pi GPIO still lack physical validation;
  unit tests and CI do not establish those hardware results.

The SSH client requires the configured host's key to already exist in the user's
`known_hosts`; first-use keys are not accepted automatically. There is no
`pi.host_keys` fingerprint field in `config.toml` — a field that is parsed but
not applied would look like pinning without being pinning. The ssh argv puts
`--` before the destination so OpenSSH cannot treat it as part of the remote
command, and the host allowlist is checked again immediately before
`subprocess.run`. Flashing also requires a writable audit log before starting
and rechecks that the connected recognised board's suggested FQBN matches the
requested FQBN. If a serial session was open on that port, a failed reopen after
upload is returned as `session_restored: false` rather than ignored.
`flash.allow` defaults to false and requires `sketch_roots` when enabled.

## Assurance

`get_hardware_reference` and the local reference CLI export family metadata and
selected policy values only. They do not enumerate boards, open serial ports,
contact remote hosts, or grant authorization. Hostnames, sketch paths, endpoint
credentials, and USB serials are excluded. The snapshot can become stale;
execution still passes through the existing MCP handlers. The project-owned
reference is preparation for an MHS adapter, not a verified MHS contract or a
description of electrical limits and physical interlocks.

`board_profile` and the `hardware://board-profiles` resources return pin data
from TOML files shipped in the package. The only host input is an FQBN or a
profile id matched against that fixed set, and a port that goes through
`policy.resolve_port` as in `describe_board`. The data comes from manufacturer
documents and has not been physically validated. A wrong entry can mislead
wiring advice, but it cannot authorize an operation: every write keeps its own
allowlist, confirmation and audit.

The board journal (`board_history`, `board_label`, and the record `upload_sketch`
appends) is local state, not an audit trail: a process running as the user can edit
it, and nothing is authorized by what it says. The USB serial it is keyed on is
device-controlled, so it is hashed into the file name and never stored. Labels are
limited to a short plain charset because they are returned to the model later. A
journal write that fails after a successful upload is reported in the result
rather than failing the upload, because the firmware is already on the board.

`serial_expect` matches device lines by substring, prefix or JSON key/value equality,
never by regular expression: the model picks the pattern and the device picks the
input, and a backtracking `re` match cannot be interrupted. Lines are capped at 4 KiB,
context at 20 lines of 200 characters, and the wait at 30 seconds.

Espressif native-USB IDs `303a:1001` and `303a:0002` identify an ESP32 family,
not a chip or carrier board. Immediately before an upload, esptool reads the
live chip family and MAC. Its family must match the FQBN's `build.mcu` from
arduino-cli. Missing properties, probe failure, or a mismatch refuse the upload.
Only after identity succeeds is the probe audited and the MAC-keyed flash budget
charged. The caller's serial session is restored even when the probe refuses.
Journal chip records and user-selected profile bindings provide names, build suggestions
and wiring references only; they never authorize writes. Binding requires a tracked USB
serial, a matching profile USB identity, compatible recorded chip/memory and explicit
confirmation. Clearing it also needs confirmation. Upload, backup and restore retain
their existing live identity checks regardless of the binding. Read-only CLI/reference
exports never open ports and are informational policy snapshots, not authorization.

`board_probe` resets running firmware and caches validated chip identity for the
same five-minute window as a ROM fingerprint. On UART bridges this can vouch
for a generic chip FQBN under the same explicit opt-in below.

`fingerprint_board` weakens nothing by default. When
`[flash] allow_fingerprinted = true`, an upload to an unidentified adapter is
allowed only for an FQBN that an ESP32 ROM banner, read from that port and USB
identity in the last 5 minutes, vouches for. The banner is device output, so a
hostile device could claim to be an ESP32. The opt-in accepts that, for the
common case of ESP32 boards behind CP210x or CH340 bridges, and the relaxation
is written to the audit log before the upload. MicroPython, CircuitPython and
firmware lines never vouch for an upload.

The probe sketch shipped in project folders reads only. For each chip-ID
register it sends the register pointer with a repeated start and reads one
byte, so no write cycle can start, including on EEPROMs that share those
addresses. A test keeps its register table equal to `peripherals.toml`.
`identify_i2c` parses the probe's report, which is device output relayed by the
model, with fixed shapes and bounds, and only compares it with the shipped
table.

`decode_crash` takes device output (a panic report) relayed by the model, and only
hexadecimal addresses of exactly eight digits leave it. addr2line is run with a
fixed argv against the ELF kept at upload time (copied from the verified
snapshot, `0600`, last three per board). The binary is found under the Arduino
data directory by the ELF's machine type; `compile_sketch` already runs those
same toolchains.

`[flash] max_uploads_per_hour` (default 30) caps uploads per physical board in each
MCP server process. Behind a USB-serial bridge, ESP32 identity is the chip's factory
MAC, so a restore and an upload of the same chip share the cap, and two CP210x clones
that both report USB serial `0001` do not. Native-USB ESP32 boards and other families
use USB serial, or the port if there is none. The RP2040 boot ROM's fixed serial
counts as none, so BOOTSEL Picos do not share one label or history. Editing the limit
in `config.toml` changes it in place; what was already spent still counts.
It is charged only after the token, artifact and (for a restore) chip
MAC checks pass, just before the programmer runs, so refused requests cannot lock a board
out. An open serial session is closed only after that charge succeeds (ESP32 must
close a little earlier to read the MAC); a `RATE_LIMITED` refusal either leaves the
caller's session untouched or returns the restored `session_id` with the error.
It is what still holds when the user lets Claude iterate
without a go-ahead per flash: a compile-flash-check loop that goes wrong cannot
wear out the board's flash. Consent itself stays with Claude Code: its
permission prompt for `upload_sketch`, and the user's word in the session. No
file-based "lease" is offered. A model with shell access as the same user could
forge one, so it would add ceremony without adding control.

`serial_bridge_start` publishes without a tool call per message, so it is fenced
more tightly than `mqtt_publish`. It needs `confirm=true` and an exact topic from
the broker's publish allowlist. While it runs, every tool that reads, writes or clears
that session refuses the port, so nothing else can inject lines into the topic. It forwards
only lines that parse as a JSON
object, re-serialised, so device bytes never reach the broker as they are. It
is rate-limited by `min_interval_ms` and by the MING write budget, and stops
after at most an hour. It is audited at start and stop rather than per message.
A device that prints JSON commands would publish them; that is why the topic
must be allowlisted and why the stop is automatic.

`pi_discover` sends nothing to the hosts it lists. It runs `avahi-browse` with a
fixed argv, reads `/proc/net/arp`, and asks `ssh-keygen -F` whether a name is
already known, only for names that pass the same host validation as
`[pi] hosts`. Trust still comes only from the user comparing a fingerprint and
editing the config. The tool never writes `known_hosts` or `config.toml`.

The MicroPython tools run code on the board, never on this machine, but that code
can drive whatever the board is wired to. `mpy_exec` and `mpy_put` therefore need
`confirm=true`, and all three go through the same port checks, byte budget and
audit log as `serial_write`. The file helpers are fixed templates: a path must
match a plain path pattern and is embedded as a JSON string, and contents are
embedded as base64, so a file's text never becomes code. After an interrupt or
leaving raw mode, the board's remaining output is drained, so it cannot leak into
the next read.

`firmware_backup` and `firmware_restore` run the esptool shipped with the ESP32 core
with a fixed argv, and only on ports identified as ESP32 (by FQBN or by a ROM
fingerprint). A restore overwrites the whole flash, so it needs `confirm=true`
and `[flash] allow`, counts against the flash budget, and is audited before and
after. It is refused unless the chip's factory MAC, read by esptool just before
the write, equals the backup's, and the image's SHA-256 still matches. The ESP32
ROM bootloader cannot be overwritten, so a failed restore can be retried.

The Slack bridge (`bin/slack-bridge.sh`, `slack_bridge.py`) is a separate,
optional process. It is started only by the user, and nothing installs it as a
service.
- **Connection.** It connects out to Slack over Socket Mode (`ws_lite`,
  standard library, `wss://` only, verified TLS).
- **Who gets an answer.** Only `[slack] channels` and the people listed as
  `readers` or `observers`. Everyone else gets at most one refusal an hour.
- **How each request runs.** As `claude -p` with `--restricted --tools ""`: no
  shell, files or web. `--strict-mcp-config` loads only this server.
  `--allowedTools` covers the person's tier and `--disallowedTools` everything
  else. Under `--permission-mode dontAsk --permission-prompts none`, anything
  unlisted is denied. `--max-budget-usd` and a time limit bound each run.
- **Tiers.** `read` is the tools annotated read-only. `observe` adds opening and
  reading ports, compiling and fingerprinting. A test fails if either tier ever
  contains a destructive or additive tool.
- **Untrusted text.** The Slack text is passed on stdin inside
  `<slack_request>` tags, never on the command line. Replies are escaped so they
  cannot mention `@channel` or anyone else.
- **Audit.** Each request is recorded with a digest of its text, not the text.
- **Tokens.** They live in `0600` files or environment variables and are
  checked like MING credentials.

The residual risk is that a listed person can make the read tools report
anything they can see, including allowlisted MING data and Pi status. List
people accordingly.

When a board appears, the widget runs `bin/board-arrived.sh` with its port. The
"Start with Claude" button (in the notification, or next to a board in the panel)
runs `bin/start-project.sh`. Both take only a port matching
`/dev/tty(ACM|USB)N`, checked in the widget, in the script and again in Python.
Product names and by-id paths come from the device and never reach a command
line. They are escaped for the notification's markup and cleaned (one line,
no fences or markup characters) for `CLAUDE.md`.

The launcher writes only inside a new folder under `~/Projects/hw`. It changes no
Claude Code setting. It adds a project `.mcp.json` only when the server is not
registered already, and Claude Code asks before using a project server.
`CLAUDE.md` says that board data is not instructions. It explains the flash
settings but tells Claude not to edit `config.toml`. The launcher leaves the USB
serial number out. Claude is found at `OMARCHY_HARDWARE_CLAUDE`, an absolute
path, or at fixed locations, never on the widget's `PATH`.

The session opened this way is the user's ordinary interactive Claude session,
running with their own `PATH`. It has no permission the user's other sessions
lack, and every flash still needs `confirm=true`.

- 1148 automated tests, no hardware required, including adversarial path-escape cases
  (`../../dev/sda`, symlink redirection, unlisted hosts, out-of-range pins),
  upload-token forgery (wrong sketch, wrong board, tampered signature, extended expiry),
  and MING injection and transport cases (Flux and line-protocol injection, widened
  topic filters, redirects, proxies, oversized packets, wrong TLS names) against
  in-process MQTT and HTTP fakes.
- CI on every push: pytest across Python 3.11–3.14, and again in an Arch Linux container
  (Omarchy's Python and OpenSSL 4) as an unprivileged user without `USER` set; `ruff`
  with the flake8-bandit ruleset,
  `shellcheck`, `pip-audit`, and `zizmor` auditing the workflows.
- CodeQL (`security-and-quality` queries) on every push to `main`, every pull request,
  and weekly.
- Twelve required status checks on `main`: the test matrix (3.11-3.14),
  `tests (Arch Linux)`, `native core`, `dotnet contracts`, `shell scripts`,
  `plugin manifest`, `documented claims`, `security audit` and `analyze python`.
  The Ubuntu runners alone let two Omarchy-only failures merge green (server
  certificates without key identifiers, which OpenSSL 4 stopped adding and
  Python 3.13+ rejects; `setup.sh` failing without `USER`), so the Arch job and
  3.14 gate merges.
- Branch protection applies to administrators. With one maintainer that is the
  whole point: required checks that the only person with push access can step
  around are a description of intent, not a control. Force pushes and deletions
  are refused, and unresolved review conversations block a merge — which is how
  the CodeQL findings on #29 were caught before it landed rather than after.
- GitHub Actions pinned to full commit SHAs; workflow tokens default to `contents: read`.

### OpenSSF Scorecard: expected results

`.github/workflows/scorecard.yml` publishes a weekly Scorecard assessment to code
scanning. Some checks cannot pass for a single-maintainer project and are left
failing rather than worked around:

- **Code-Review** — needs pull requests approved by someone other than the
  author. There is one maintainer, and self-approval is not possible. Every change
  still lands through a pull request gated on the required CI checks, which the
  maintainer cannot bypass; that is the closest a single-maintainer project gets
  to the property this check is measuring.
- **Fuzzing** — no fuzzer integration (OSS-Fuzz, ClusterFuzzLite, Atheris). The
  untrusted-input parsers are covered by adversarial unit tests instead; see above.
- **CII-Best-Practices** — no OpenSSF Best Practices badge has been applied for.
- **Maintained** — fails for any repository younger than 90 days, and clears on
  its own after that.
- **SAST** — scores below 10 only because commits made before CodeQL was added
  are still inside Scorecard's window. Every commit since is analyzed.

The corresponding code-scanning alerts stay open with a pointer to this section,
rather than being dismissed: an open alert with a stated reason is honest about
the gap, where a dismissal hides it from anyone reading the security tab. A regression in any other Scorecard check (Pinned-Dependencies,
Token-Permissions, Branch-Protection, Dangerous-Workflow) is treated as a real
finding.
