#!/bin/bash
# Reports what still needs setting up, as one JSON line.
# Shared by the bar panel and by `setup.sh --check` so both agree.

set -uo pipefail

export PATH="/usr/bin:/bin:/usr/sbin:/sbin"
VENV="${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-hardware/venv"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy-hardware/config.toml"

# problems block the MCP server or serial access and make the panel ask for
# setup; advice is optional tooling (arduino-cli, board cores) that setup.sh
# cannot install, shown without marking setup as incomplete.
problems=()
advice=()
pending_relogin=false

add() { problems+=("{\"id\":\"$1\",\"label\":\"$2\"}"); }
note() { advice+=("{\"id\":\"$1\",\"label\":\"$2\"}"); }

# Arch uses uucp for serial device access; dialout only exists on Debian-likes.
serial_group=""
for group in uucp dialout; do
  if getent group "$group" >/dev/null 2>&1; then
    serial_group="$group"
    break
  fi
done

if [[ -n $serial_group ]]; then
  # USER can be unset under a bare service environment; set -u would then end
  # the script before it printed anything.
  if ! id -nG "${USER:-$(id -un)}" 2>/dev/null | tr ' ' '\n' | grep -qx "$serial_group"; then
    add "group" "Add your user to the '$serial_group' group for serial access"
  elif ! id -nG 2>/dev/null | tr ' ' '\n' | grep -qx "$serial_group"; then
    # The group database has it but this login session predates the change, so
    # the running shell (and the bar) still lack the permission.
    pending_relogin=true
    add "relogin" "Log out and back in to pick up '$serial_group' membership"
  fi
fi

venv_minor=""
[[ -f $VENV/pyvenv.cfg ]] && venv_minor="$(sed -n 's/^version[_info]* *= *\([0-9]*\.[0-9]*\).*/\1/p' "$VENV/pyvenv.cfg" | head -n1)"
host_minor="$(/usr/bin/python3 -I -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)"
if [[ ! -x $VENV/bin/python ]]; then
  add "venv" "Create the Python environment for the MCP server"
elif [[ -n $venv_minor && -n $host_minor && $venv_minor != "$host_minor" ]]; then
  add "venv-python" "Python was upgraded to $host_minor; run setup to rebuild the environment"
# find_spec locates the packages without importing them: importing asyncua
# alone costs over a second of CPU, and the panel runs this check regularly.
elif ! "$VENV/bin/python" -I -B -c "import importlib.util as u, sys; sys.exit(any(u.find_spec(m) is None for m in ('mcp', 'serial', 'asyncua')))" >/dev/null 2>&1; then
  add "deps" "Install the MCP server dependencies"
else
  # setup.sh records the hash of the lock it installed from; an update that
  # changes a pin leaves the old versions importable, so check the hash too.
  LOCK="$(dirname "${BASH_SOURCE[0]}")/../mcp/requirements.lock"
  STAMP="$VENV/.omarchy-hardware-lock.sha256"
  if [[ -f $LOCK ]] && { [[ ! -f $STAMP ]] || [[ $(<"$STAMP") != "$(sha256sum "$LOCK" | cut -d' ' -f1)" ]]; }; then
    add "deps-update" "Update the MCP server dependencies to the current lock (run setup)"
  fi
fi

# The path the MCP server executes (flash.arduino_cli_path): an override as
# given, else /usr/local/bin, else Arch's /usr/bin. A relative override is
# rejected there, so it counts as missing here rather than resolving against cwd.
if [[ -n ${OMARCHY_HARDWARE_ARDUINO_CLI:-} ]]; then
  ARDUINO_BIN="$OMARCHY_HARDWARE_ARDUINO_CLI"
elif [[ ! -x /usr/local/bin/arduino-cli && -x /usr/bin/arduino-cli ]]; then
  ARDUINO_BIN="/usr/bin/arduino-cli"
else
  ARDUINO_BIN="/usr/local/bin/arduino-cli"
fi
if [[ $ARDUINO_BIN != /* || ! -x $ARDUINO_BIN ]]; then
  note "arduino-cli" "Install arduino-cli (sudo pacman -S arduino-cli) to compile and flash sketches"
fi

[[ -f $CONFIG ]] || add "config" "Write the default config file"

# STM32 needs an extra arduino-cli core and, for ST-LINK/DFU (no tty), udev
# rules. Only checked while an STM32 device is plugged in, so Arduino-only
# setups are not nagged. The sysfs root is overridable for tests.
USB_SYSFS="${OMARCHY_HARDWARE_USB_SYSFS:-/sys/bus/usb/devices}"
ARDUINO_DATA="${ARDUINO_DIRECTORIES_DATA:-$HOME/.arduino15}"
stm32_present=false
stm32_no_access=false
rp2_present=false
esp32_present=false
for dev in "$USB_SYSFS"/*; do
  [[ -r $dev/idVendor ]] || continue
  vendor=$(<"$dev/idVendor")
  # Raspberry Pi RP2040/RP2350: every Pico FQBN needs the rp2040 core.
  [[ $vendor == 2e8a ]] && rp2_present=true
  [[ $vendor == 303a ]] && esp32_present=true
  [[ $vendor == 0483 ]] || continue
  stm32_present=true
  case "$(<"$dev/idProduct")" in
    3744 | 3748 | df11)
      busnum=$(<"$dev/busnum") devnum=$(<"$dev/devnum")
      node=$(printf '/dev/bus/usb/%03d/%03d' "$((10#$busnum))" "$((10#$devnum))")
      [[ -r $node && -w $node ]] || stm32_no_access=true
      ;;
  esac
done 2>/dev/null

if $stm32_present; then
  [[ -d $ARDUINO_DATA/packages/STMicroelectronics/hardware/stm32 ]] ||
    note "stm32-core" "Install the STM32 core: arduino-cli core install STMicroelectronics:stm32"
  $stm32_no_access &&
    note "stm32-access" "Install ST-LINK/DFU udev rules (stlink, dfu-util) to access the STM32 device"
fi

if $rp2_present && [[ ! -d $ARDUINO_DATA/packages/rp2040/hardware/rp2040 ]]; then
  note "rp2040-core" "Install the Raspberry Pi Pico core: arduino-cli core install rp2040:rp2040"
fi

if $esp32_present && [[ ! -d $ARDUINO_DATA/packages/esp32/hardware/esp32 ]]; then
  note "esp32-core" "Install the ESP32 core: arduino-cli core install esp32:esp32"
fi

ready=false
((${#problems[@]} == 0)) && ready=true

printf '{"ready":%s,"pending_relogin":%s,"problems":[%s],"advice":[%s]}\n' \
  "$ready" "$pending_relogin" "$(IFS=,; echo "${problems[*]-}")" "$(IFS=,; echo "${advice[*]-}")"
