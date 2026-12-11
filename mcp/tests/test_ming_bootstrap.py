"""Run bootstrap preflight in a throwaway stack; never run Docker or generate secrets."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("unsafe", ["loose", "symlink", "fifo"])
def test_bootstrap_secures_existing_paths_before_generation(tmp_path, unsafe):
    script = tmp_path / "bootstrap.sh"
    shutil.copyfile(ROOT / "examples/ming-stack/bootstrap.sh", script)
    bins = tmp_path / "bin"
    bins.mkdir()
    # Stop at the first certificate-generation call, after the real preflight.
    for name, body in (("docker", "exit 0"), ("setfacl", 'printf "%s\\n" "$*" >> "$ACL_LOG"'),
                       ("openssl", "exit 42")):
        path = bins / name
        path.write_text("#!/bin/sh\n" + body + "\n")
        path.chmod(0o700)
    directory = tmp_path / "secrets"
    directory.mkdir(mode=0o755)
    outside = tmp_path / "outside"
    outside.write_text("public fixture")
    outside.chmod(0o644)
    credential = directory / "influxdb-admin-token"
    if unsafe == "symlink":
        credential.symlink_to(outside)
    elif unsafe == "fifo":
        os.mkfifo(credential, 0o600)
    else:
        credential.write_text("public fixture")
        credential.chmod(0o644)
    log = tmp_path / "acl.log"
    result = subprocess.run(["/bin/bash", str(script)], capture_output=True, text=True, timeout=5,  # noqa: S603
                            env=dict(os.environ, PATH=f"{bins}:{os.environ['PATH']}", ACL_LOG=str(log)))
    assert outside.read_text() == "public fixture"
    assert outside.stat().st_mode & 0o777 == 0o644
    if unsafe == "loose":
        assert result.returncode == 42, result.stderr
        assert directory.stat().st_mode & 0o777 == 0o700
        assert credential.stat().st_mode & 0o777 == 0o600
        assert "-b -k secrets" in log.read_text()
        assert "-b secrets/influxdb-admin-token" in log.read_text()
    else:
        assert result.returncode == 1
        assert "unsafe private file" in result.stderr


# --------------------------------------------------------------------------- certificates


def _cert_stack(tmp_path):
    """A copy of the stack whose docker stops the script at `compose up`, after certificates and secrets."""
    stack = tmp_path / "stack"
    stack.mkdir()
    shutil.copyfile(ROOT / "examples/ming-stack/bootstrap.sh", stack / "bootstrap.sh")
    bins = tmp_path / "bin"
    bins.mkdir()
    for name, body in (('docker', 'case "$*" in *"compose up"*) exit 42;; esac; exit 0'),
                       ("setfacl", "exit 0"), ("curl", "exit 0")):
        path = bins / name
        path.write_text("#!/bin/sh\n" + body + "\n")
        path.chmod(0o700)
    return stack, bins


def _bootstrap(stack, bins):
    return subprocess.run(["/bin/bash", str(stack / "bootstrap.sh")], capture_output=True, text=True,  # noqa: S603
                          timeout=60, env=dict(os.environ, PATH=f"{bins}:{os.environ['PATH']}"))


def _strict_handshake(stack):
    """Connect to a server using the stack's certificate, with Python's default (strict on 3.13+) checks."""
    import socket
    import ssl
    import threading

    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(stack / "certs/server.crt", stack / "certs/server.key")
    listener = socket.create_server(("127.0.0.1", 0))
    port = listener.getsockname()[1]

    def serve():
        conn, _ = listener.accept()
        try:
            server.wrap_socket(conn, server_side=True).close()
        except (OSError, ssl.SSLError):
            # The client's verdict is what the test checks; a refused handshake ends here.
            return

    thread = threading.Thread(target=serve)
    thread.start()
    client = ssl.create_default_context(cafile=str(stack / "certs/ca.crt"))
    client.minimum_version = ssl.TLSVersion.TLSv1_2
    client.verify_flags |= getattr(ssl, "VERIFY_X509_STRICT", 0)
    try:
        client.wrap_socket(socket.create_connection(("127.0.0.1", port)), server_hostname="localhost").close()
    finally:
        thread.join(5)
        listener.close()


@pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl issues the certificates")
def test_bootstrap_issues_certificates_python_accepts(tmp_path):
    stack, bins = _cert_stack(tmp_path)
    result = _bootstrap(stack, bins)
    assert result.returncode == 42, result.stderr
    text = subprocess.run(["openssl", "x509", "-in", stack / "certs/server.crt", "-noout", "-text"],  # noqa: S603, S607
                          capture_output=True, text=True, check=True).stdout
    assert "Authority Key Identifier" in text and "Subject Key Identifier" in text
    _strict_handshake(stack)


@pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl issues the certificates")
def test_bootstrap_reissues_a_server_certificate_without_key_identifiers(tmp_path):
    stack, bins = _cert_stack(tmp_path)
    for name in ("certs", "ca"):
        (stack / name).mkdir(mode=0o700)

    def openssl(*args):
        subprocess.run(["openssl", *args], cwd=stack, check=True, capture_output=True)  # noqa: S603, S607

    # What bootstrap.sh issued before this fix, on an OpenSSL that adds no key identifiers by itself.
    openssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes", "-days", "30",
            "-subj", "/CN=old CA", "-keyout", "ca/ca.key", "-out", "certs/ca.crt",
            "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign")
    openssl("req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes", "-subj", "/CN=old",
            "-keyout", "certs/server.key", "-out", "server.csr")
    (stack / "ext.cnf").write_text("subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n"
                                   "basicConstraints=critical,CA:FALSE\nauthorityKeyIdentifier=none\n"
                                   "subjectKeyIdentifier=none\n")
    openssl("x509", "-req", "-in", "server.csr", "-CA", "certs/ca.crt", "-CAkey", "ca/ca.key",
            "-CAcreateserial", "-days", "30", "-out", "certs/server.crt", "-extfile", "ext.cnf")
    for name in ("server.csr", "ext.cnf", "certs/ca.srl"):
        (stack / name).unlink(missing_ok=True)
    ca_before = (stack / "certs/ca.crt").read_bytes()
    key_before = (stack / "certs/server.key").read_bytes()

    result = _bootstrap(stack, bins)

    assert result.returncode == 42, result.stderr
    assert "re-issued certs/server.crt" in result.stdout
    assert "DNS:localhost,IP:127.0.0.1" in result.stdout
    assert (stack / "certs/ca.crt").read_bytes() == ca_before
    assert (stack / "certs/server.key").read_bytes() == key_before
    _strict_handshake(stack)
