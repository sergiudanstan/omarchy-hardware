"""setup.sh flags must be safe to run without hardware or sudo."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETUP = ROOT / "bin" / "setup.sh"


def _run(*args, env=None):
    merged = os.environ.copy()
    if env:
        merged.update(env)
    return subprocess.run(  # noqa: S603
        ["bash", str(SETUP), *args],  # noqa: S607  in-tree setup.sh, not user input
        capture_output=True,
        text=True,
        env=merged,
        check=False,
    )


def test_help_lists_dry_run():
    result = _run("--help")

    assert result.returncode == 0
    assert "--dry-run" in result.stdout
    assert "usermod" in result.stdout


def test_unknown_option_fails():
    result = _run("--explode")

    assert result.returncode != 0
    assert "unknown option" in result.stderr


def test_dry_run_does_not_create_venv_or_config(tmp_path):
    data = tmp_path / "data"
    config = tmp_path / "config"
    result = _run(
        "--dry-run",
        env={
            "HOME": str(tmp_path),
            "XDG_DATA_HOME": str(data),
            "XDG_CONFIG_HOME": str(config),
        },
    )

    assert result.returncode == 0, result.stderr
    assert "dry-run" in result.stdout
    assert "python3:" in result.stdout
    assert not (data / "omarchy-hardware" / "venv").exists()
    assert not (config / "omarchy-hardware" / "config.toml").exists()


DOCTOR = ROOT / "bin" / "doctor.sh"


def _doctor(env):
    """Ids doctor.sh reports, blocking problems and optional advice alike."""
    report = _doctor_report(env)
    return {item["id"] for item in report["problems"] + report["advice"]}


def _doctor_report(env):
    import json

    merged = os.environ.copy()
    merged.update(env)
    result = subprocess.run(  # noqa: S603
        ["bash", str(DOCTOR)],  # noqa: S607  in-tree doctor.sh, not user input
        capture_output=True,
        text=True,
        env=merged,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def _isolated_env(tmp_path, **extra):
    return {
        "HOME": str(tmp_path),
        "XDG_DATA_HOME": str(tmp_path / "data"),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        **extra,
    }


def _fake_executable(tmp_path, name):
    path = tmp_path / "bin" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    path.chmod(0o700)
    return path


def test_doctor_accepts_arduino_cli_at_configured_absolute_path(tmp_path):
    cli = _fake_executable(tmp_path, "arduino-cli")

    problems = _doctor(_isolated_env(tmp_path, OMARCHY_HARDWARE_ARDUINO_CLI=str(cli)))

    assert "arduino-cli" not in problems


def test_doctor_reports_arduino_cli_missing_at_configured_path(tmp_path):
    # Only the path the MCP server executes counts; setup never falls back to PATH.
    missing = tmp_path / "nowhere" / "arduino-cli"

    problems = _doctor(_isolated_env(tmp_path, OMARCHY_HARDWARE_ARDUINO_CLI=str(missing)))

    assert "arduino-cli" in problems


def test_doctor_treats_relative_arduino_cli_override_as_missing(tmp_path):
    _fake_executable(tmp_path, "arduino-cli")
    env = _isolated_env(tmp_path, OMARCHY_HARDWARE_ARDUINO_CLI="bin/arduino-cli")
    merged = os.environ.copy()
    merged.update(env)
    result = subprocess.run(  # noqa: S603
        ["bash", str(DOCTOR)],  # noqa: S607  in-tree doctor.sh, not user input
        capture_output=True,
        text=True,
        env=merged,
        cwd=tmp_path,
        check=False,
    )

    assert '"id":"arduino-cli"' in result.stdout


def test_dry_run_rejects_relative_tool_overrides(tmp_path):
    for variable in ("OMARCHY_HARDWARE_ARDUINO_CLI", "OMARCHY_HARDWARE_SSH"):
        result = _run("--dry-run", env=_isolated_env(tmp_path, **{variable: "relative/tool"}))

        assert result.returncode != 0
        assert f"{variable} must be an absolute path" in result.stderr


def test_dry_run_reports_configured_tool_paths(tmp_path):
    cli = _fake_executable(tmp_path, "arduino-cli")
    ssh = _fake_executable(tmp_path, "ssh")

    result = _run(
        "--dry-run",
        env=_isolated_env(tmp_path, OMARCHY_HARDWARE_ARDUINO_CLI=str(cli), OMARCHY_HARDWARE_SSH=str(ssh)),
    )

    assert result.returncode == 0, result.stderr
    assert f"ssh: {ssh}" in result.stdout
    assert f"arduino-cli is installed at {cli}" in result.stdout
    assert "--no-build-isolation" in result.stdout
    assert "mise" not in result.stdout


def _fake_usb(tmp_path, vid, pid):
    device = tmp_path / "usb" / "1-4"
    device.mkdir(parents=True)
    for attr, value in (("idVendor", vid), ("idProduct", pid), ("busnum", "250"), ("devnum", "250")):
        (device / attr).write_text(value + "\n", encoding="utf-8")
    return tmp_path / "usb"


def test_doctor_ignores_stm32_without_stm32_device(tmp_path):
    usb = _fake_usb(tmp_path, "2341", "0043")

    problems = _doctor(_isolated_env(tmp_path, OMARCHY_HARDWARE_USB_SYSFS=str(usb)))

    assert not {"stm32-core", "stm32-access"} & problems


def test_doctor_reports_stm32_core_and_probe_access(tmp_path):
    usb = _fake_usb(tmp_path, "0483", "3748")

    problems = _doctor(_isolated_env(tmp_path, OMARCHY_HARDWARE_USB_SYSFS=str(usb)))

    assert {"stm32-core", "stm32-access"} <= problems


def test_doctor_accepts_installed_stm32_core(tmp_path):
    usb = _fake_usb(tmp_path, "0483", "374b")
    (tmp_path / ".arduino15" / "packages" / "STMicroelectronics" / "hardware" / "stm32").mkdir(parents=True)

    problems = _doctor(_isolated_env(tmp_path, OMARCHY_HARDWARE_USB_SYSFS=str(usb)))

    assert "stm32-core" not in problems
    assert "stm32-access" not in problems


def _config_template() -> str:
    """The heredoc setup.sh writes as the default config."""
    text = SETUP.read_text(encoding="utf-8")
    body = text.split("<<'TOML'\n", 1)[1]
    return body.split("\nTOML\n", 1)[0]


def test_default_config_template_is_loadable(monkeypatch, tmp_path):
    """The shipped template must parse with the parser that will read it."""
    import tomllib

    from omarchy_hardware import config

    tomllib.loads(_config_template())

    path = tmp_path / "config.toml"
    path.write_text(_config_template(), encoding="utf-8")
    path.chmod(0o600)
    monkeypatch.setattr(config, "CONFIG_PATH", path)

    loaded = config.load()
    assert loaded.actuation_budget_per_min == 120
    assert loaded.weintek_allow is False


def test_commented_weintek_example_still_parses_when_uncommented(monkeypatch, tmp_path):
    """A user who uncomments the example must get a working, secure config.

    The example is the only guidance most people will read, so it has to survive
    the validation it is demonstrating rather than drift away from it.
    """
    import re
    import tomllib

    from omarchy_hardware import config

    # Uncomment only the lines that are TOML: a table header, or an identifier
    # immediately followed by " = ". Prose that happens to contain an equals
    # sign ("needs allow_insecure = true ...") is left behind.
    toml_line = re.compile(r"^(\[.*\]|[A-Za-z_][A-Za-z0-9_]* = .*)$")
    block = _config_template().split("# [weintek]", 1)
    assert len(block) == 2, "the template no longer carries a Weintek example"

    lines = ["[weintek]"]
    for line in block[1].split("# [ming]", 1)[0].splitlines():
        stripped = line[2:] if line.startswith("# ") else line.removeprefix("#")
        if toml_line.match(stripped.strip()):
            lines.append(stripped.strip())
    raw = tomllib.loads("\n".join(lines))
    assert "weintek" in raw, "the template no longer carries a Weintek example"

    raw["weintek"]["allow"] = True
    allow, opcua, mqtt = config._parse_weintek(raw)

    assert allow is True
    assert opcua[0].security.mode == "SignAndEncrypt"
    assert opcua[0].security.certificate
    assert mqtt[0].security.tls is True
    assert mqtt[0].port == config.DEFAULT_MQTT_TLS_PORT


def test_commented_ming_example_still_parses_when_uncommented():
    """Same guarantee for the MING block: uncommented, it is a valid local stack."""
    import re
    import tomllib

    from omarchy_hardware import config

    toml_line = re.compile(r"^(\[.*\]|[A-Za-z_][A-Za-z0-9_]* = .*)$")
    block = _config_template().split("# [ming]", 1)
    assert len(block) == 2, "the template no longer carries a MING example"

    lines = ["[ming]"]
    for line in block[1].splitlines():
        stripped = line[2:] if line.startswith("# ") else line.removeprefix("#")
        if toml_line.match(stripped.strip()):
            lines.append(stripped.strip())
    raw = tomllib.loads("\n".join(lines))
    raw["ming"]["allow"] = True
    parsed = config._parse_ming(raw)

    assert parsed.allow is True
    assert [broker.name for broker in parsed.mqtt] == ["local"]
    assert parsed.mqtt[0].security.tls is False  # loopback: no waiver needed
    assert parsed.influxdb[0].write_buckets == ("claude",)
    assert parsed.nodered[0].inject_nodes == ()
    assert parsed.grafana[0].annotate is False


def test_doctor_asks_for_the_rp2040_core_only_with_a_pico_attached(tmp_path):
    usb = _fake_usb(tmp_path, "2e8a", "000a")
    problems = _doctor(_isolated_env(tmp_path, OMARCHY_HARDWARE_USB_SYSFS=str(usb)))
    assert "rp2040-core" in problems

    (tmp_path / ".arduino15" / "packages" / "rp2040" / "hardware" / "rp2040").mkdir(parents=True)
    problems = _doctor(_isolated_env(tmp_path, OMARCHY_HARDWARE_USB_SYSFS=str(usb)))
    assert "rp2040-core" not in problems


def test_doctor_reports_missing_dependencies_without_importing_them(tmp_path):
    python = tmp_path / "data" / "omarchy-hardware" / "venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    # Record the arguments: the check must use find_spec, never `import asyncua`.
    python.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > {tmp_path}/args\nexit 1\n', encoding="utf-8")
    python.chmod(0o700)

    assert "deps" in _doctor(_isolated_env(tmp_path))
    args = (tmp_path / "args").read_text(encoding="utf-8")
    assert "find_spec" in args and "import mcp" not in args


def test_doctor_still_prints_json_without_user(tmp_path):
    import json

    env = {key: value for key, value in os.environ.items() if key != "USER"}
    env.update(_isolated_env(tmp_path))
    result = subprocess.run(  # noqa: S603
        ["bash", str(DOCTOR)],  # noqa: S607  in-tree doctor.sh, not user input
        capture_output=True, text=True, env=env, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "problems" in json.loads(result.stdout)


def test_panel_scripts_keep_stderr_out_of_their_json(tmp_path):
    import json

    # PYTHONVERBOSE makes a successful run print import traces on stderr.
    env = {**os.environ, "PYTHONVERBOSE": "1", **_isolated_env(tmp_path)}
    for script in ("scan-boards.sh", "panel-status.sh"):
        result = subprocess.run(  # noqa: S603
            ["bash", str(ROOT / "bin" / script)],  # noqa: S607  in-tree script, not user input
            capture_output=True, text=True, env=env, check=False, timeout=60,
        )
        assert json.loads(result.stdout)["ok"] in (True, False), script


def test_panel_scripts_report_a_failed_mktemp_as_json(tmp_path):
    import json

    # mktemp honours TMPDIR; a directory that does not exist makes it fail.
    env = {**os.environ, **_isolated_env(tmp_path), "TMPDIR": str(tmp_path / "missing")}
    for script in ("scan-boards.sh", "panel-status.sh"):
        result = subprocess.run(  # noqa: S603
            ["bash", str(ROOT / "bin" / script)],  # noqa: S607  in-tree script, not user input
            capture_output=True, text=True, env=env, check=False, timeout=60,
        )
        report = json.loads(result.stdout)
        assert report["ok"] is False, script
        assert report["error"] == "cannot create a temporary file", script


def test_doctor_notices_a_lock_the_venv_was_not_installed_from(tmp_path):
    import hashlib

    python = tmp_path / "data" / "omarchy-hardware" / "venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    python.chmod(0o700)
    stamp = python.parent.parent / ".omarchy-hardware-lock.sha256"

    assert "deps-update" in _doctor(_isolated_env(tmp_path)), "no stamp: installed before the lock was recorded"
    stamp.write_text("0" * 64 + "\n", encoding="utf-8")
    assert "deps-update" in _doctor(_isolated_env(tmp_path)), "a bumped lock"
    lock = ROOT / "mcp" / "requirements.lock"
    stamp.write_text(hashlib.sha256(lock.read_bytes()).hexdigest() + "\n", encoding="utf-8")
    assert "deps-update" not in _doctor(_isolated_env(tmp_path))


def test_doctor_asks_for_esp32_core_only_with_espressif_attached(tmp_path):
    usb = _fake_usb(tmp_path, "303a", "1001")
    problems = _doctor(_isolated_env(tmp_path, OMARCHY_HARDWARE_USB_SYSFS=str(usb)))
    assert "esp32-core" in problems
    (tmp_path / ".arduino15/packages/esp32/hardware/esp32").mkdir(parents=True)
    problems = _doctor(_isolated_env(tmp_path, OMARCHY_HARDWARE_USB_SYSFS=str(usb)))
    assert "esp32-core" not in problems


def test_doctor_does_not_ask_for_esp32_without_device(tmp_path):
    usb = _fake_usb(tmp_path, "2341", "0043")
    problems = _doctor(_isolated_env(tmp_path, OMARCHY_HARDWARE_USB_SYSFS=str(usb)))
    assert "esp32-core" not in problems


def test_optional_tools_are_advice_and_do_not_block_ready(tmp_path):
    # Serial, GPIO and board listing work without arduino-cli or a board core,
    # and setup.sh cannot install them, so they must not mark setup incomplete.
    usb = tmp_path / "usb"
    for name, vendor in (("1-1", "0483"), ("1-2", "2e8a"), ("1-3", "303a")):
        device = usb / name
        device.mkdir(parents=True)
        (device / "idVendor").write_text(vendor + "\n")
        (device / "idProduct").write_text("374b\n")
    report = _doctor_report(_isolated_env(tmp_path, OMARCHY_HARDWARE_USB_SYSFS=str(usb),
                                          OMARCHY_HARDWARE_ARDUINO_CLI=str(tmp_path / "nowhere" / "arduino-cli")))
    advice = {item["id"] for item in report["advice"]}
    problems = {item["id"] for item in report["problems"]}
    assert {"arduino-cli", "stm32-core", "rp2040-core", "esp32-core"} <= advice
    assert not advice & problems


def test_setup_and_doctor_find_archs_packaged_arduino_cli():
    # Without an override, /usr/bin/arduino-cli (pacman) is used when /usr/local/bin has none.
    for script in ("setup.sh", "doctor.sh"):
        text = (ROOT / "bin" / script).read_text()
        assert "/usr/local/bin/arduino-cli" in text and "/usr/bin/arduino-cli" in text, script


def test_setup_dry_run_prints_the_mcp_registration_command(tmp_path):
    result = _run("--dry-run", env=_isolated_env(tmp_path, USER=os.environ.get("USER") or "nobody"))
    assert result.returncode == 0, result.stderr
    assert f"claude mcp add --scope user omarchy-hardware -- {ROOT}/bin/hardware-mcp" in result.stdout


def test_setup_runs_without_user_set(tmp_path):
    env = {k: v for k, v in os.environ.items() if k not in ("USER", "LOGNAME")}
    env.update(_isolated_env(tmp_path))
    result = subprocess.run(["bash", str(SETUP), "--dry-run"], capture_output=True, text=True,  # noqa: S603, S607
                            env=env, check=False)
    assert result.returncode == 0, result.stderr


def test_setup_and_doctor_notice_a_venv_from_another_python(tmp_path):
    venv = tmp_path / "data" / "omarchy-hardware" / "venv"
    (venv / "bin").mkdir(parents=True)
    python = venv / "bin" / "python"
    python.write_text("#!/bin/sh\nexit 0\n")
    python.chmod(0o700)
    (venv / "pyvenv.cfg").write_text("home = /usr/bin\nversion = 2.7.18\n")
    assert "venv-python" in _doctor(_isolated_env(tmp_path))
    result = _run("--dry-run", env=_isolated_env(tmp_path))
    assert result.returncode == 0, result.stderr
    assert "built for Python 2.7" in result.stdout and "venv --clear" in result.stdout


def test_panel_launchers_ignore_python_files_in_the_working_directory(tmp_path):
    # The bar runs these from $HOME and the MCP server from a project folder;
    # a json.py there must not replace the standard module (python -P).
    marker = tmp_path / "shadowed"
    (tmp_path / "json.py").write_text(f"open({str(marker)!r}, 'w').close()\nraise SystemExit(3)\n")
    for script in ("scan-boards.sh", "panel-status.sh"):
        result = subprocess.run(["bash", str(ROOT / "bin" / script)], capture_output=True, text=True,  # noqa: S603, S607
                                cwd=tmp_path, env=_isolated_env(tmp_path, PATH=os.environ["PATH"]), check=False)
        assert not marker.exists(), script
        assert result.stdout.strip().startswith("{"), (script, result.stdout, result.stderr)
    for script in ("hardware-mcp", "slack-bridge.sh", "board-arrived.sh", "start-project.sh", "hardware"):
        assert " -P " in (ROOT / "bin" / script).read_text(), script
