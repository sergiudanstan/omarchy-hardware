"""USB VID/PID identification for development boards and USB-serial bridge chips."""

from typing import NamedTuple


class BoardInfo(NamedTuple):
    board_type: str
    friendly_name: str
    fqbn: str | None
    baud: int


ESP_NATIVE_USB = "esp32_native_usb"
# Verified against arduino-esp32 3.3.12 boards.txt (name and build.mcu).
ESP_CHIP_FQBNS = {
    "ESP32": "esp32:esp32:esp32",
    **{f"ESP32-{chip}": f"esp32:esp32:esp32{chip.lower()}"
       for chip in ("S2", "S3", "C3", "C6", "H2", "C2", "C5", "P4")},
}


# Exact (vid, pid) matches for boards we can name confidently.
BOARDS: dict[tuple[str, str], BoardInfo] = {
    ("2341", "0043"): BoardInfo("arduino_uno", "Arduino Uno", "arduino:avr:uno", 9600),
    ("2341", "0001"): BoardInfo("arduino_uno", "Arduino Uno", "arduino:avr:uno", 9600),
    ("2a03", "0043"): BoardInfo("arduino_uno", "Arduino Uno (arduino.org)", "arduino:avr:uno", 9600),
    ("2341", "0243"): BoardInfo("arduino_uno", "Arduino Uno", "arduino:avr:uno", 9600),
    ("2341", "006a"): BoardInfo("arduino_uno", "Arduino Uno", "arduino:avr:uno", 9600),
    ("2341", "0010"): BoardInfo("arduino_mega", "Arduino Mega 2560", "arduino:avr:mega", 9600),
    ("2341", "0042"): BoardInfo("arduino_mega", "Arduino Mega 2560 R3", "arduino:avr:mega", 9600),
    ("2341", "0242"): BoardInfo("arduino_mega", "Arduino Mega 2560 R3", "arduino:avr:mega", 9600),
    ("2341", "0210"): BoardInfo("arduino_mega", "Arduino Mega 2560", "arduino:avr:mega", 9600),
    ("2a03", "0010"): BoardInfo("arduino_mega", "Arduino Mega 2560 (arduino.org)", "arduino:avr:mega", 9600),
    ("2a03", "0042"): BoardInfo("arduino_mega", "Arduino Mega 2560 R3 (arduino.org)", "arduino:avr:mega", 9600),
    ("2341", "8036"): BoardInfo("arduino_leonardo", "Arduino Leonardo", "arduino:avr:leonardo", 9600),
    ("2341", "8037"): BoardInfo("arduino_micro", "Arduino Micro", "arduino:avr:micro", 9600),
    ("2341", "8237"): BoardInfo("arduino_micro", "Arduino Micro", "arduino:avr:micro", 9600),
    ("2a03", "8036"): BoardInfo("arduino_leonardo", "Arduino Leonardo (arduino.org)", "arduino:avr:leonardo", 9600),
    ("2a03", "8037"): BoardInfo("arduino_micro", "Arduino Micro (arduino.org)", "arduino:avr:micro", 9600),
    ("2341", "0058"): BoardInfo("arduino_nano_every", "Arduino Nano Every", "arduino:megaavr:nona4809", 9600),
    ("2341", "8057"): BoardInfo("arduino_nano_33_iot", "Arduino Nano 33 IoT", "arduino:samd:nano_33_iot", 9600),
    ("2341", "805a"): BoardInfo("arduino_nano_33_ble", "Arduino Nano 33 BLE", "arduino:mbed_nano:nano33ble", 9600),
    ("2341", "003d"): BoardInfo("arduino_due", "Arduino Due", "arduino:sam:arduino_due_x", 115200),
    ("2341", "804d"): BoardInfo("arduino_zero", "Arduino Zero", "arduino:samd:arduino_zero_native", 9600),
    ("2341", "804e"): BoardInfo("arduino_mkr1000", "Arduino MKR1000", "arduino:samd:mkr1000", 9600),
    ("2341", "8054"): BoardInfo("arduino_mkrwifi1010", "Arduino MKR WiFi 1010", "arduino:samd:mkrwifi1010", 9600),
    ("2341", "0069"): BoardInfo("arduino_uno_r4", "Arduino UNO R4 Minima", "arduino:renesas_uno:minima", 115200),
    ("2341", "1002"): BoardInfo("arduino_uno_r4_wifi", "Arduino UNO R4 WiFi", "arduino:renesas_uno:unor4wifi", 115200),
    ("2341", "0070"): BoardInfo("arduino_nano_esp32", "Arduino Nano ESP32", "arduino:esp32:nano_nora", 115200),
    ("2341", "0266"): BoardInfo("arduino_giga", "Arduino GIGA R1 WiFi", "arduino:mbed_giga:giga", 115200),
    ("2341", "025b"): BoardInfo("arduino_portenta_h7", "Arduino Portenta H7", "arduino:mbed_portenta:envie_m7", 115200),
    ("2341", "804f"): BoardInfo("arduino_mkrzero", "Arduino MKR ZERO", "arduino:samd:mkrzero", 9600),
    ("2341", "8050"): BoardInfo("arduino_mkrfox1200", "Arduino MKR FOX 1200", "arduino:samd:mkrfox1200", 9600),
    ("2341", "8052"): BoardInfo("arduino_mkrgsm1400", "Arduino MKR GSM 1400", "arduino:samd:mkrgsm1400", 9600),
    ("2341", "8053"): BoardInfo("arduino_mkrwan1300", "Arduino MKR WAN 1300", "arduino:samd:mkrwan1300", 9600),
    ("2341", "8055"): BoardInfo("arduino_mkrnb1500", "Arduino MKR NB 1500", "arduino:samd:mkrnb1500", 9600),
    ("2341", "8056"): BoardInfo("arduino_mkrvidor4000", "Arduino MKR Vidor 4000", "arduino:samd:mkrvidor4000", 9600),
    ("2341", "8059"): BoardInfo("arduino_mkrwan1310", "Arduino MKR WAN 1310", "arduino:samd:mkrwan1310", 9600),
    ("2e8a", "0005"): BoardInfo("rp2040", "Raspberry Pi Pico", "rp2040:rp2040:rpipico", 115200),
    ("2e8a", "000a"): BoardInfo("rp2040", "Raspberry Pi Pico", "rp2040:rp2040:rpipico", 115200),
    ("2e8a", "000b"): BoardInfo("rp2040", "Raspberry Pi Pico", "rp2040:rp2040:rpipico", 115200),
    ("2e8a", "000f"): BoardInfo(
        "rp2350_bootloader", "Raspberry Pi Pico 2 (BOOTSEL)", "rp2040:rp2040:rpipico2", 115200
    ),
    ("2e8a", "0003"): BoardInfo("rp2040_bootloader", "Raspberry Pi Pico (BOOTSEL)", "rp2040:rp2040:rpipico", 115200),
    ("303a", "0002"): BoardInfo(ESP_NATIVE_USB, "ESP32 (native USB, TinyUSB)", None, 115200),
    ("303a", "1001"): BoardInfo(ESP_NATIVE_USB, "ESP32 (native USB)", None, 115200),
    ("239a", "800b"): BoardInfo(
        "adafruit_feather_m0", "Adafruit Feather M0", "adafruit:samd:adafruit_feather_m0", 115200
    ),
    ("239a", "8022"): BoardInfo(
        "adafruit_feather_m4", "Adafruit Feather M4 Express", "adafruit:samd:adafruit_feather_m4", 115200
    ),
    ("239a", "80f1"): BoardInfo(
        "adafruit_feather_rp2040", "Adafruit Feather RP2040", "rp2040:rp2040:adafruit_feather", 115200
    ),
    ("239a", "80f7"): BoardInfo("adafruit_qtpy_rp2040", "Adafruit QT Py RP2040", "rp2040:rp2040:adafruit_qtpy", 115200),
    ("239a", "80cb"): BoardInfo("adafruit_qtpy_m0", "Adafruit QT Py SAMD21", "adafruit:samd:adafruit_qtpy_m0", 115200),
    ("239a", "801e"): BoardInfo(
        "adafruit_trinket_m0", "Adafruit Trinket M0", "adafruit:samd:adafruit_trinket_m0", 115200
    ),
    ("239a", "8018"): BoardInfo(
        "adafruit_circuitplayground_m0",
        "Adafruit Circuit Playground Express",
        "adafruit:samd:adafruit_circuitplayground_m0",
        115200,
    ),
    # From the esp32 core's boards.txt (vid.0/pid.0 of each Adafruit ESP32 board).
    ("239a", "8111"): BoardInfo(
        "adafruit_qtpy_esp32s2", "Adafruit QT Py ESP32-S2", "esp32:esp32:adafruit_qtpy_esp32s2", 115200
    ),
    ("239a", "811b"): BoardInfo(
        "adafruit_feather_esp32s3", "Adafruit Feather ESP32-S3", "esp32:esp32:adafruit_feather_esp32s3", 115200
    ),
    ("239a", "8113"): BoardInfo(
        "adafruit_feather_esp32s3_nopsram", "Adafruit Feather ESP32-S3 (no PSRAM)",
        "esp32:esp32:adafruit_feather_esp32s3_nopsram", 115200
    ),
    ("239a", "811d"): BoardInfo(
        "adafruit_feather_esp32s3_tft", "Adafruit Feather ESP32-S3 TFT",
        "esp32:esp32:adafruit_feather_esp32s3_tft", 115200
    ),
    ("239a", "8119"): BoardInfo(
        "adafruit_qtpy_esp32s3_nopsram", "Adafruit QT Py ESP32-S3",
        "esp32:esp32:adafruit_qtpy_esp32s3_nopsram", 115200
    ),
    ("239a", "8143"): BoardInfo(
        "adafruit_qtpy_esp32s3_n4r2", "Adafruit QT Py ESP32-S3 (4 MB flash, 2 MB PSRAM)",
        "esp32:esp32:adafruit_qtpy_esp32s3_n4r2", 115200
    ),
    ("2886", "802f"): BoardInfo("seeed_xiao", "Seeed XIAO SAMD21", "Seeeduino:samd:seeed_XIAO_m0", 115200),
    ("2886", "8030"): BoardInfo("seeed_xiao_rp2040", "Seeed XIAO RP2040", "rp2040:rp2040:seeed_xiao_rp2040", 115200),
    ("2886", "8029"): BoardInfo("seeed_xiao_nrf52840", "Seeed XIAO nRF52840", "Seeeduino:nrf52:xiaoblesense", 115200),
    ("2886", "802d"): BoardInfo(
        "seeed_wio_terminal", "Seeed Wio Terminal", "Seeeduino:samd:seeed_wio_terminal", 115200
    ),
    ("1b4f", "9206"): BoardInfo("sparkfun_promicro", "SparkFun Pro Micro 5V", "SparkFun:avr:promicro", 9600),
    ("1b4f", "9204"): BoardInfo("sparkfun_promicro", "SparkFun Pro Micro 3.3V", "SparkFun:avr:promicro", 9600),
    ("1b4f", "0026"): BoardInfo(
        "sparkfun_promicro_rp2040", "SparkFun Pro Micro RP2040", "rp2040:rp2040:sparkfun_promicrorp2040", 115200
    ),
    ("0483", "374b"): BoardInfo("unknown", "STM32 ST-LINK V2-1 (board not identified)", None, 115200),
    ("0483", "374e"): BoardInfo("unknown", "STM32 ST-LINK V3 (board not identified)", None, 115200),
    ("0483", "374f"): BoardInfo("unknown", "STM32 ST-LINK V3 (board not identified)", None, 115200),
    ("0483", "3752"): BoardInfo("unknown", "STM32 ST-LINK V2-1 (board not identified)", None, 115200),
    ("0483", "3753"): BoardInfo("unknown", "STM32 ST-LINK V3 (board not identified)", None, 115200),
    ("0483", "3754"): BoardInfo("unknown", "STM32 ST-LINK V3 (board not identified)", None, 115200),
    ("0483", "5740"): BoardInfo("unknown", "STM32 USB CDC serial (board not identified)", None, 115200),
    ("0d28", "0204"): BoardInfo("unknown", "BBC micro:bit (version not identified)", None, 115200),
}

# USB-serial bridge chips and ambiguous IDs. These identify the adapter, not a
# flashable board, so board_type stays unknown and fqbn is None.
CHIPS: dict[tuple[str, str], str] = {
    ("2e8a", "000c"): "Raspberry Pi Debug Probe",
    ("1a86", "7523"): "CH340 USB-serial",
    ("1a86", "5523"): "CH341 USB-serial",
    ("1a86", "55d4"): "CH9102 USB-serial",
    ("0403", "6001"): "FTDI FT232R",
    ("0403", "6010"): "FTDI FT2232",
    ("0403", "6015"): "FTDI FT231X",
    ("10c4", "ea60"): "Silicon Labs CP210x",
    ("10c4", "ea70"): "Silicon Labs CP2105",
    ("067b", "2303"): "Prolific PL2303",
}

# Raspberry Pi RP2040/RP2350 in the UF2 bootloader (BOOTSEL). No tty; a mass
# storage volume named RPI-RP2 / RP2350 is the programmer.
RP_VID = "2e8a"
# https://github.com/raspberrypi/usb-pid/blob/main/Readme.md
RP2_BOOT_PIDS = frozenset({"0003", "000f"})
# The ROM identifies the chip, not whether its carrier has wireless hardware.
# Keep the supported choices explicit rather than trusting an arbitrary FQBN.
RP2_BOOT_FQBNS = {
    "0003": ("rp2040:rp2040:rpipico", "rp2040:rp2040:rpipicow"),
    "000f": ("rp2040:rp2040:rpipico2", "rp2040:rp2040:rpipico2w"),
}

# A running RP2040/RP2350 sketch. arduino-pico sets the PID per board
# (build.usbpid in boards.txt), and each HID library XORs a bit of 0x0007 into it
# (Keyboard 1, Mouse 2, Joystick 4), so Pico + Keyboard + Joystick (000a ^ 5)
# reads as 000f, the Pico 2's PID. The product string the core also sets per
# board ("Pico", "Pico W", "Pico 2", "Pico 2W") is therefore checked first.
RP2_APP_BOARDS: dict[str, BoardInfo] = {
    "rpipico": BoardInfo("rp2040", "Raspberry Pi Pico", "rp2040:rp2040:rpipico", 115200),
    "rpipicow": BoardInfo("rp2040", "Raspberry Pi Pico W", "rp2040:rp2040:rpipicow", 115200),
    "rpipico2": BoardInfo("rp2350", "Raspberry Pi Pico 2", "rp2040:rp2040:rpipico2", 115200),
    "rpipico2w": BoardInfo("rp2350", "Raspberry Pi Pico 2 W", "rp2040:rp2040:rpipico2w", 115200),
}
RP2_APP_PRODUCTS = {"pico": "rpipico", "pico w": "rpipicow", "pico 2": "rpipico2", "pico 2w": "rpipico2w",
                    "pico 2 w": "rpipico2w"}
# Each board's base PID in arduino-pico's boards.txt; the HID bits change only the
# low three bits of it.
RP2_APP_BASE_PIDS = {"rpipico": 0x000A, "rpipicow": 0xF00A, "rpipico2": 0x000F, "rpipico2w": 0xF00F}
# Something running on a Raspberry Pi chip that does not say which board it is:
# MicroPython (0005, the same on RP2040 and RP2350), pico-sdk firmware (0009, 000a
# with its own product string), or a board this table does not know. The family
# is not guessed either.
RP2_UNKNOWN_APP = BoardInfo("rp2", "Raspberry Pi RP2040/RP2350 board", None, 115200)
# PIDs on the Raspberry Pi VID that are something else unless the product string
# names a Pico: the RP2040 BOOTSEL ROM, and the Debug Probe (000c, which is also a
# Pico 2 with Keyboard and Mouse, 000f ^ 3).
RP2_NOT_APP_PIDS = frozenset({"0003", "000c"})
# Both chips' FQBN choices: USB cannot always tell a board from its wireless twin.
RP2_FAMILY_FQBNS = {
    "rp2040": ("rp2040:rp2040:rpipico", "rp2040:rp2040:rpipicow"),
    "rp2350": ("rp2040:rp2040:rpipico2", "rp2040:rp2040:rpipico2w"),
}
RP2_FAMILY_FQBNS["rp2"] = RP2_FAMILY_FQBNS["rp2040"] + RP2_FAMILY_FQBNS["rp2350"]


def identify_rp2_app(pid: str, product: str | None) -> BoardInfo | None:
    """Name a running Raspberry Pi RP2040/RP2350 board (not BOOTSEL), or None for other devices.

    A specific board only when arduino-pico's product string names it and the PID
    fits that board (its base PID with HID bits flipped): with HID libraries every
    PID in 0008-000f fits both a Pico and a Pico 2, and MicroPython uses 0005 on
    both chips, so the PID alone names neither the board nor the chip.
    """
    pid = pid.lower()
    key = RP2_APP_PRODUCTS.get((product or "").strip().lower())
    try:
        fits = key is not None and int(pid, 16) ^ RP2_APP_BASE_PIDS[key] <= 0x7
    except ValueError:
        fits = False
    if fits:
        return RP2_APP_BOARDS[key]
    return None if pid in RP2_NOT_APP_PIDS else RP2_UNKNOWN_APP


# STMicroelectronics devices that expose no serial port, so the tty scan never
# sees them: standalone debug probes and the ROM DFU bootloader.
STM32_VID = "0483"
STM32_USB_ONLY: dict[str, str] = {
    "3744": "ST-LINK V1",
    "3748": "ST-LINK V2",
    "df11": "STM32 DFU bootloader",
}

# ST-LINK V2-1/V3 PIDs built into Nucleo boards. The USB ID only names the probe;
# the board shows up in the volume label of the probe's drive ("NODE_F411RE", or
# "NOD_F411RE" on some firmware). Older ST-LINK firmware labels it just "NUCLEO".
STLINK_ONBOARD_PIDS = frozenset({"374b", "3752", "374e", "374f", "3753", "3754"})
NUCLEO_LABEL_PREFIX = "NOD_"

# Part numbers physically on the label, to (stm32duino board id, pnum). Unlisted
# labels are still named but get no FQBN rather than a guessed one.
NUCLEO_PARTS: dict[str, tuple[str, str]] = {
    # Nucleo-64
    "F030R8": ("Nucleo_64", "NUCLEO_F030R8"),
    "F072RB": ("Nucleo_64", "NUCLEO_F072RB"),
    "F091RC": ("Nucleo_64", "NUCLEO_F091RC"),
    "F103RB": ("Nucleo_64", "NUCLEO_F103RB"),
    "F302R8": ("Nucleo_64", "NUCLEO_F302R8"),
    "F303RE": ("Nucleo_64", "NUCLEO_F303RE"),
    "F401RE": ("Nucleo_64", "NUCLEO_F401RE"),
    "F411RE": ("Nucleo_64", "NUCLEO_F411RE"),
    "F446RE": ("Nucleo_64", "NUCLEO_F446RE"),
    "G071RB": ("Nucleo_64", "NUCLEO_G071RB"),
    "G431RB": ("Nucleo_64", "NUCLEO_G431RB"),
    "G474RE": ("Nucleo_64", "NUCLEO_G474RE"),
    "L053R8": ("Nucleo_64", "NUCLEO_L053R8"),
    "L073RZ": ("Nucleo_64", "NUCLEO_L073RZ"),
    "L152RE": ("Nucleo_64", "NUCLEO_L152RE"),
    "L452RE": ("Nucleo_64", "NUCLEO_L452RE"),
    "L476RG": ("Nucleo_64", "NUCLEO_L476RG"),
    # Nucleo-144
    "F429ZI": ("Nucleo_144", "NUCLEO_F429ZI"),
    "F746ZG": ("Nucleo_144", "NUCLEO_F746ZG"),
    "F767ZI": ("Nucleo_144", "NUCLEO_F767ZI"),
    "H743ZI": ("Nucleo_144", "NUCLEO_H743ZI"),
    # Nucleo-32
    "F303K8": ("Nucleo_32", "NUCLEO_F303K8"),
    "G431KB": ("Nucleo_32", "NUCLEO_G431KB"),
    "L432KC": ("Nucleo_32", "NUCLEO_L432KC"),
}


def _nucleo_info(part: str) -> BoardInfo:
    known = NUCLEO_PARTS.get(part)
    fqbn = f"STMicroelectronics:stm32:{known[0]}:pnum={known[1]}" if known else None
    return BoardInfo("stm32_nucleo" if known else "unknown", f"STM32 Nucleo-{part}", fqbn, 115200)


def identify_nucleo(label: str | None) -> BoardInfo | None:
    """Name a Nucleo board from its ST-LINK drive label, or None for other labels."""
    if not label:
        return None
    upper = label.upper()
    # ST-LINK labels the mass-storage volume NODE_<part> or NOD_<part>.
    # NODE_ is not a prefix of NOD_ and NOD_ is not a prefix of NODE_, but
    # matching the longer label first keeps a future shorter prefix from
    # eating NODE_F401RE and leaving the part "E_F401RE".
    for prefix in ("NODE_", NUCLEO_LABEL_PREFIX):
        if upper.startswith(prefix):
            part = upper[len(prefix) :].strip()
            return _nucleo_info(part) if part else None
    if upper.strip() == "NUCLEO":
        return NUCLEO_PART_UNKNOWN
    return None


# A Nucleo whose ST-LINK firmware predates per-part drive labels.
NUCLEO_PART_UNKNOWN = BoardInfo(
    "unknown", "STM32 Nucleo (update the ST-LINK firmware to name the part)", None, 115200
)


def nucleo_boards() -> list[BoardInfo]:
    return [_nucleo_info(part) for part in NUCLEO_PARTS]


# Vendors whose boards we recognise generically when the exact PID is unlisted.
VENDORS: dict[str, str] = {
    "2341": "Arduino",
    "2a03": "Arduino",
    "2e8a": "Raspberry Pi",
    "303a": "Espressif",
    "239a": "Adafruit",
    "1b4f": "SparkFun",
    "2886": "Seeed Studio",
    "16c0": "PJRC Teensy",
    "0483": "STMicroelectronics",
    "0d28": "BBC micro:bit",
}


def identify(vid: str, pid: str) -> BoardInfo:
    vid, pid = vid.lower(), pid.lower()

    if (vid, pid) in BOARDS:
        return BOARDS[(vid, pid)]

    if (vid, pid) in CHIPS:
        return BoardInfo("unknown", CHIPS[(vid, pid)], None, 115200)

    if vid in VENDORS:
        return BoardInfo("unknown", f"{VENDORS[vid]} device {vid}:{pid}", None, 115200)

    return BoardInfo("unknown", f"Serial device {vid}:{pid}", None, 115200)


def fqbn_satisfies(fqbn: str, required: str | None) -> bool:
    """True when `fqbn` is the `required` board with at least its menu options.

    Extra options are the user's build choices (esp32:esp32:esp32s3:PSRAM=opi);
    an option the identification fixed, such as a Nucleo's pnum, must match.
    """
    if not required or not isinstance(fqbn, str):
        return False
    parts, wanted = fqbn.split(":"), required.split(":")
    if parts[:3] != wanted[:3]:
        return False

    def options(items: list[str]) -> dict[str, str]:
        pairs = (item.partition("=") for item in ":".join(items[3:]).split(",") if item)
        return {name: value for name, _, value in pairs}

    given = options(parts)
    return all(given.get(name) == value for name, value in options(wanted).items())
