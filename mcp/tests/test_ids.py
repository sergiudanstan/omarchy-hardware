from pathlib import Path

import pytest

from omarchy_hardware.ids import fqbn_satisfies, identify, identify_nucleo, identify_rp2_app


def test_official_uno_is_flashable():
    info = identify("2341", "0043")
    assert info.board_type == "arduino_uno"
    assert info.fqbn == "arduino:avr:uno"


def test_pico_w_has_its_own_fqbn():
    info = identify_rp2_app("f00a", "Pico W")
    assert info.board_type == "rp2040"
    assert info.fqbn == "rp2040:rp2040:rpipicow"


def test_ambiguous_0009_is_not_named_a_pico_w():
    # pico-sdk's RP2350 CDC PID, and an arduino-pico Pico with Keyboard + Mouse.
    assert identify("2e8a", "0009").board_type == "unknown"
    assert identify_rp2_app("0009", None).board_type == "rp2"
    assert identify_rp2_app("0009", "Pico").fqbn == "rp2040:rp2040:rpipico"


@pytest.mark.parametrize(("pid", "product"), [
    ("0005", "Board in FS mode"),  # MicroPython, on a Pico, Pico W, Pico 2 or Pico 2 W alike
    ("000a", "My pico-sdk gadget"),
    ("000f", None),
    ("f00a", None),
    ("0005", "Pico 2"),  # MicroPython's PID is no arduino-pico board's PID
])
def test_rp2_firmware_that_does_not_name_its_board_offers_every_pico(pid, product):
    info = identify_rp2_app(pid, product)
    assert info.board_type == "rp2" and info.fqbn is None


def test_rp2_debug_probe_and_bootsel_are_not_running_boards():
    assert identify_rp2_app("000c", "Debugprobe on Pico (CMSIS-DAP)") is None
    assert identify_rp2_app("0003", None) is None


@pytest.mark.parametrize(
    ("pid", "product", "board_type", "fqbn"),
    [
        ("000a", "Pico", "rp2040", "rp2040:rp2040:rpipico"),
        ("f00a", "Pico W", "rp2040", "rp2040:rp2040:rpipicow"),
        # A running Pico 2 reuses the RP2350 BOOTSEL PID.
        ("000f", "Pico 2", "rp2350", "rp2040:rp2040:rpipico2"),
        ("f00f", "Pico 2W", "rp2350", "rp2040:rp2040:rpipico2w"),
        # HID libraries flip PID bits; the product string still names the board.
        ("000c", "Pico 2", "rp2350", "rp2040:rp2040:rpipico2"),
        ("000e", "Pico", "rp2040", "rp2040:rp2040:rpipico"),
        ("f00e", "Pico 2W", "rp2350", "rp2040:rp2040:rpipico2w"),
    ],
)
def test_running_rp2_boards_are_named_by_product_then_pid(pid, product, board_type, fqbn):
    info = identify_rp2_app(pid, product)
    assert (info.board_type, info.fqbn) == (board_type, fqbn)


def test_rp2_hid_pid_without_a_product_is_not_guessed():
    assert identify_rp2_app("000e", None).fqbn is None
    assert identify_rp2_app("000e", "Custom gadget").fqbn is None


@pytest.mark.parametrize(
    ("fqbn", "required", "expected"),
    [
        ("esp32:esp32:esp32s3", "esp32:esp32:esp32s3", True),
        ("esp32:esp32:esp32s3:PSRAM=opi", "esp32:esp32:esp32s3", True),
        ("rp2040:rp2040:rpipico:usbstack=tinyusb", "rp2040:rp2040:rpipico", True),
        ("STMicroelectronics:stm32:Nucleo_64:pnum=NUCLEO_F411RE,upload_method=swdMethod",
         "STMicroelectronics:stm32:Nucleo_64:pnum=NUCLEO_F411RE", True),
        # An option the identification fixed must not change.
        ("STMicroelectronics:stm32:Nucleo_64:pnum=NUCLEO_F030R8",
         "STMicroelectronics:stm32:Nucleo_64:pnum=NUCLEO_F411RE", False),
        ("STMicroelectronics:stm32:Nucleo_64", "STMicroelectronics:stm32:Nucleo_64:pnum=NUCLEO_F411RE", False),
        ("esp32:esp32:esp32", "esp32:esp32:esp32s3", False),
        ("esp32:esp32:esp32s3", None, False),
    ],
)
def test_fqbn_satisfies(fqbn, required, expected):
    assert fqbn_satisfies(fqbn, required) is expected


def test_seeed_xiao_samd_is_named():
    info = identify("2886", "802f")
    assert info.board_type == "seeed_xiao"
    assert info.fqbn is not None


def test_teensy_vendor_is_unknown_not_flashable():
    info = identify("16c0", "0483")
    assert info.board_type == "unknown"
    assert info.fqbn is None
    assert "Teensy" in info.friendly_name


def test_ch340_stays_unknown():
    info = identify("1a86", "7523")
    assert info.board_type == "unknown"
    assert info.fqbn is None


def test_uno_r4_wifi_is_flashable():
    info = identify("2341", "1002")
    assert info.board_type == "arduino_uno_r4_wifi"
    assert info.fqbn == "arduino:renesas_uno:unor4wifi"


def test_nano_esp32_is_flashable():
    info = identify("2341", "0070")
    assert info.board_type == "arduino_nano_esp32"
    assert info.fqbn == "arduino:esp32:nano_nora"


def test_pico_2_bootsel_has_uf2_fqbn():
    info = identify("2e8a", "000f")
    assert info.board_type == "rp2350_bootloader"
    assert info.fqbn == "rp2040:rp2040:rpipico2"


def test_debug_probe_is_not_a_flashable_pico():
    info = identify("2e8a", "000c")
    assert info.board_type == "unknown"
    assert info.friendly_name == "Raspberry Pi Debug Probe"
    assert info.fqbn is None


def test_pico_hid_cdc_composite_is_flashable():
    info = identify("2e8a", "000b")
    assert info.board_type == "rp2040"
    assert info.fqbn == "rp2040:rp2040:rpipico"


def test_pico_bootsel_has_uf2_fqbn():
    info = identify("2e8a", "0003")
    assert info.board_type == "rp2040_bootloader"
    assert info.fqbn == "rp2040:rp2040:rpipico"


def test_adafruit_feather_m4_is_flashable():
    info = identify("239a", "8022")
    assert info.board_type == "adafruit_feather_m4"
    assert info.fqbn == "adafruit:samd:adafruit_feather_m4"


def test_seeed_xiao_rp2040_is_flashable():
    info = identify("2886", "8030")
    assert info.board_type == "seeed_xiao_rp2040"
    assert info.fqbn == "rp2040:rp2040:seeed_xiao_rp2040"


def test_sparkfun_promicro_is_flashable():
    info = identify("1b4f", "9206")
    assert info.board_type == "sparkfun_promicro"
    assert info.fqbn == "SparkFun:avr:promicro"


def test_stlink_does_not_claim_a_specific_stm32_board():
    info = identify("0483", "374b")
    assert info.board_type == "unknown"
    assert info.fqbn is None


def test_microbit_version_is_not_assumed_from_usb_id():
    info = identify("0d28", "0204")
    assert info.board_type == "unknown"
    assert info.fqbn is None


def test_stm32_usb_cdc_is_named_but_not_flashable():
    info = identify("0483", "5740")
    assert "STM32" in info.friendly_name
    assert info.fqbn is None


def test_nucleo_label_names_board_and_fqbn():
    info = identify_nucleo("NOD_F411RE")
    assert info.board_type == "stm32_nucleo"
    assert info.friendly_name == "STM32 Nucleo-F411RE"
    assert info.fqbn == "STMicroelectronics:stm32:Nucleo_64:pnum=NUCLEO_F411RE"


def test_nucleo_node_label_names_f401re():
    # This machine's ST-LINK (firmware 0221) mounts as NODE_F401RE, not NOD_.
    info = identify_nucleo("NODE_F401RE")
    assert info.board_type == "stm32_nucleo"
    assert info.friendly_name == "STM32 Nucleo-F401RE"
    assert info.fqbn == "STMicroelectronics:stm32:Nucleo_64:pnum=NUCLEO_F401RE"


def test_unlisted_node_label_is_named_without_guessing_fqbn():
    info = identify_nucleo("NODE_U575ZI")
    assert info.board_type == "unknown"
    assert info.friendly_name == "STM32 Nucleo-U575ZI"
    assert info.fqbn is None


def test_unlisted_nucleo_label_is_named_without_guessing_fqbn():
    info = identify_nucleo("NOD_U575ZI")
    assert info.board_type == "unknown"
    assert info.friendly_name == "STM32 Nucleo-U575ZI"
    assert info.fqbn is None


def test_non_nucleo_labels_are_ignored():
    assert identify_nucleo(None) is None
    assert identify_nucleo("DIS_F407VG") is None
    assert identify_nucleo("NOD_") is None


def _core_usb_ids():
    path = Path(__file__).parent / "data" / "core_usb_ids.txt"
    rows = [line.split() for line in path.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
    return [(fqbn, vid, pid) for fqbn, vid, pid in rows]


# The Caterina bootloader's PIDs: a Leonardo or Micro shows them for a few seconds while uploading.
BOOTLOADER_PIDS = {"0036", "0037", "0237"}


@pytest.mark.parametrize(("fqbn", "vid", "pid"), _core_usb_ids())
def test_usb_ids_match_the_cores_boards_txt(fqbn, vid, pid):
    if pid in BOOTLOADER_PIDS:
        return
    assert identify(vid, pid).fqbn == fqbn, f"{vid}:{pid} should be {fqbn}"


def test_no_board_id_contradicts_the_cores_boards_txt():
    from omarchy_hardware.ids import BOARDS

    snapshot = {(vid, pid): fqbn for fqbn, vid, pid in _core_usb_ids()}
    covered = {fqbn.rsplit(":", 1)[0] for fqbn in snapshot.values()}
    for (vid, pid), info in BOARDS.items():
        if info.fqbn and info.fqbn.rsplit(":", 1)[0] in covered and info.fqbn in snapshot.values():
            assert snapshot.get((vid, pid)) == info.fqbn, f"{vid}:{pid} {info.friendly_name}"
    adafruit_esp32 = {key: info for key, info in BOARDS.items()
                      if key[0] == "239a" and info.fqbn and info.fqbn.startswith("esp32:")}
    assert all(snapshot.get(key) == info.fqbn for key, info in adafruit_esp32.items())


@pytest.mark.parametrize("label", ["NUCLEO", "nucleo"])
def test_a_bare_nucleo_label_names_the_board_without_guessing_the_part(label):
    info = identify_nucleo(label)
    assert info is not None and info.fqbn is None and "ST-LINK firmware" in info.friendly_name
