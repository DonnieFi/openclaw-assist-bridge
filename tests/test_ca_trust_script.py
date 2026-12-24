"""Exercise planning and application against disposable CA bundles."""
import os
import subprocess
from pathlib import Path
from shlex import quote

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/reapply-ha-caddy-trust.sh"


@pytest.fixture
def bundles(tmp_path):
    source, public, certifi, os_bundle, destination, backup, update = (
        tmp_path / name for name in ("root.pem", "public.pem", "certifi.pem", "os.pem", "trust/root.crt", "backup", "refresh")
    )
    for cert in (source, public):
        subprocess.run(
            ["openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes",
             "-subj", f"/CN={cert.stem} test only", "-days", "1", "-out", cert,
             "-keyout", cert.with_suffix(".key")],
            check=True, capture_output=True,
        )
    fingerprint = subprocess.check_output(["openssl", "x509", "-in", source, "-noout", "-sha256", "-fingerprint"], text=True)
    for bundle in (os_bundle, certifi):
        bundle.write_bytes(public.read_bytes())
    update.write_text(f"#!/bin/sh\ncat {quote(str(public))} {quote(str(destination))} > {quote(str(os_bundle))}\n")
    update.chmod(0o700)

    def run(*flags):
        return subprocess.run(
            ["bash", SCRIPT, "--cert", source, "--fingerprint", fingerprint.split("=", 1)[1].strip(),
             "--os-dest", destination, "--os-bundle", os_bundle, "--certifi-bundle", certifi,
             "--backup-root", backup, "--update-ca-cmd", update, *flags],
            capture_output=True, text=True,
        )

    return run, source, public, os_bundle, certifi, destination, backup, update


def test_dry_run_and_idempotent_apply_preserve_public_roots(bundles):
    run, root, public, os_bundle, certifi, dest, backup, _ = bundles
    dry = run()
    assert dry.returncode == 0 and not dest.exists() and not backup.exists()
    done = run("--apply")
    assert done.returncode == 0, done.stderr
    for bundle in (os_bundle, certifi):
        assert public.read_bytes() in bundle.read_bytes()
        assert root.read_bytes().strip() in bundle.read_bytes()
    snapshots = list(backup.iterdir())
    assert sorted(item.name for item in snapshots[0].iterdir()) == ["certifi-cacert.pem", "os-ca-certificates.crt"]
    again = run("--apply")
    assert again.returncode == 0 and list(backup.iterdir()) == snapshots


@pytest.mark.parametrize("failure", ["invalid_certifi", "missing_os_before", "missing_os_after"])
def test_missing_or_invalid_trust_store_never_reports_success(bundles, failure):
    run, _, _, os_bundle, certifi, dest, backup, update = bundles
    if failure == "invalid_certifi":
        certifi.write_text("not a CA bundle")
    elif failure == "missing_os_before":
        os_bundle.unlink()
    else:
        update.write_text(f"#!/bin/sh\nrm -f {quote(str(os_bundle))}\n")
    result = run("--apply")
    assert result.returncode != 0
    assert "[APPLIED]" not in result.stdout
    if failure == "missing_os_after":
        assert "partially updated" in result.stderr
    else:
        assert not dest.exists() and not backup.exists()


def test_requires_a_public_root_and_an_operator_supplied_pin(bundles):
    _, source, *_ = bundles
    env = {key: value for key, value in os.environ.items()
           if key not in {"CADDY_ROOT_CERT", "EXPECTED_SHA256"}}
    for args, expected in (([], "supply the public root CA"), (["--cert", source], "64 hex characters")):
        result = subprocess.run(["bash", SCRIPT, *args], env=env, capture_output=True, text=True)
        assert result.returncode == 2 and expected in result.stderr
