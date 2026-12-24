#!/usr/bin/env bash
# Idempotently verify and reapply a fingerprint-pinned LAN Caddy root CA to
# Home Assistant Core's OS trust store and certifi bundle after HA Core updates.
#
# Safety defaults:
# - Dry-run by default; pass --apply to make any modifications.
# - Fails closed on missing cert, private key material, corrupted bundles, or fingerprint mismatch.
# - Never overwrites a conflicting or symlinked destination certificate.
# - Preserves all existing public roots and creates unique timestamped backups before mutation.
# - Never disables TLS verification and never restarts Home Assistant automatically.

set -euo pipefail

APPLY=0
SOURCE_CERT="${CADDY_ROOT_CERT:-}"
EXPECTED_FP="${EXPECTED_SHA256:-}"
OS_CA_DEST="${OS_CA_DEST:-/usr/local/share/ca-certificates/openclaw-gateway-root.crt}"
OS_BUNDLE="${OS_CA_BUNDLE:-/etc/ssl/certs/ca-certificates.crt}"
UPDATE_CA_CMD="${UPDATE_CA_CMD:-update-ca-certificates}"
BACKUP_ROOT="${BACKUP_ROOT:-/config/.cert-trust-backups}"
PYTHON_BIN="${PYTHON_BIN:-python3}"
CERTIFI_BUNDLE="${CERTIFI_BUNDLE:-}"
VERIFY_URL="${VERIFY_URL:-}"
SKIP_OS=0
SKIP_CERTIFI=0

usage() {
  cat <<'EOF'
Usage: reapply-ha-caddy-trust.sh [options]

Dry-run by default. Pass --apply to install the verified root CA into the OS
trust store and Home Assistant Core's certifi bundle.

Options:
  --apply                   Apply changes (default: dry-run only)
  --cert PATH               Public root CA PEM (required unless CADDY_ROOT_CERT is set)
  --fingerprint SHA256      Pinned SHA-256 (required unless EXPECTED_SHA256 is set)
  --os-dest PATH            Override the installed public root CA path
  --os-bundle PATH          OS CA bundle to verify and back up (default: /etc/ssl/certs/ca-certificates.crt)
  --certifi-bundle PATH     Override certifi cacert.pem path (default: auto-detect via python)
  --backup-root DIR         Backup directory root (default: /config/.cert-trust-backups)
  --python BIN              Python interpreter in HA Core (default: python3)
  --update-ca-cmd CMD       Command to refresh OS trust store (default: update-ca-certificates)
  --verify-url URL          Optional https:// URL to verify TLS handshake (CERT_REQUIRED, no creds)
  --skip-os                 Skip OS trust store check/update
  --skip-certifi            Skip certifi bundle check/update
  -h, --help                Show this help
EOF
}

require_arg() {
  local flag="$1"
  local remaining="$2"
  if [[ "$remaining" -lt 2 || -z "${3-}" ]]; then
    echo "ERROR: option $flag requires a non-empty value." >&2
    usage >&2
    exit 2
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --apply) APPLY=1; shift ;;
    --cert) require_arg "$1" "$#" "${2-}"; SOURCE_CERT="$2"; shift 2 ;;
    --fingerprint) require_arg "$1" "$#" "${2-}"; EXPECTED_FP="$2"; shift 2 ;;
    --os-dest) require_arg "$1" "$#" "${2-}"; OS_CA_DEST="$2"; shift 2 ;;
    --os-bundle) require_arg "$1" "$#" "${2-}"; OS_BUNDLE="$2"; shift 2 ;;
    --certifi-bundle) require_arg "$1" "$#" "${2-}"; CERTIFI_BUNDLE="$2"; shift 2 ;;
    --backup-root) require_arg "$1" "$#" "${2-}"; BACKUP_ROOT="$2"; shift 2 ;;
    --python) require_arg "$1" "$#" "${2-}"; PYTHON_BIN="$2"; shift 2 ;;
    --update-ca-cmd) require_arg "$1" "$#" "${2-}"; UPDATE_CA_CMD="$2"; shift 2 ;;
    --verify-url) require_arg "$1" "$#" "${2-}"; VERIFY_URL="$2"; shift 2 ;;
    --skip-os) SKIP_OS=1; shift ;;
    --skip-certifi) SKIP_CERTIFI=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "ERROR: unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

normalize_fp() {
  printf '%s' "$1" | tr '[:upper:]' '[:lower:]' | tr -d ':\n\r '
}

if [[ -z "$SOURCE_CERT" ]]; then
  echo "ERROR: supply the public root CA with --cert or CADDY_ROOT_CERT." >&2
  exit 2
fi
EXPECTED_FP="$(normalize_fp "$EXPECTED_FP")"
if [[ ! "$EXPECTED_FP" =~ ^[0-9a-f]{64}$ ]]; then
  echo "ERROR: expected SHA-256 fingerprint must be 64 hex characters." >&2
  exit 2
fi

if [[ -n "$VERIFY_URL" && ! "$VERIFY_URL" =~ ^https:// ]]; then
  echo "ERROR: --verify-url must use https:// (got: $VERIFY_URL)." >&2
  exit 2
fi

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "ERROR: python interpreter not found: $PYTHON_BIN" >&2
  exit 1
fi

if [[ "$SKIP_CERTIFI" -eq 0 && -z "$CERTIFI_BUNDLE" ]]; then
  CERTIFI_BUNDLE="$("$PYTHON_BIN" -c 'import certifi; print(certifi.where())')"
fi

"$PYTHON_BIN" - "$APPLY" "$SOURCE_CERT" "$EXPECTED_FP" "$SKIP_OS" "$OS_CA_DEST" \
  "$OS_BUNDLE" "$UPDATE_CA_CMD" "$SKIP_CERTIFI" "$CERTIFI_BUNDLE" "$BACKUP_ROOT" <<'PYTHON'
import hashlib
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

apply, source, expected, skip_os, dest, os_bundle, update, skip_certifi, certifi, backup_root = sys.argv[1:]
source, dest, os_bundle, certifi = map(Path, (source, dest, os_bundle, certifi))
mode = "APPLY" if apply == "1" else "DRY-RUN"
begin, end = "-----BEGIN CERTIFICATE-----", "-----END CERTIFICATE-----"


def read_pem(path):
    text = path.read_text(encoding="utf-8")
    blocks = re.findall(begin + r"\s+.*?" + end, text, re.DOTALL)
    if "PRIVATE KEY" in text or not blocks or len(blocks) != text.count(begin) or len(blocks) != text.count(end):
        raise ValueError(f"invalid certificate file: {path}")
    ssl.create_default_context(cafile=str(path))
    return text, [hashlib.sha256(ssl.PEM_cert_to_DER_cert(block)).hexdigest() for block in blocks]


def replace_pem(path, text, perms):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(text)
            stream.flush()
            temp.chmod(perms)
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


backup = None
try:
    root, fingerprints = read_pem(source)
    if fingerprints != [expected]:
        raise ValueError("source must contain exactly one certificate with the pinned SHA-256")
    print(f"[{mode}] Verified source certificate: {source}")
    install_os = change_os = change_certifi = False
    if skip_os == "0":
        if dest.is_symlink() or (dest.exists() and read_pem(dest)[1] != [expected]):
            raise ValueError(f"refusing to replace a symlink or conflicting CA: {dest}")
        install_os = not dest.exists()
        change_os = expected not in read_pem(os_bundle)[1] or install_os
        if change_os and not shutil.which(update):
            raise ValueError(f"OS CA refresh command not found: {update}")
    if skip_certifi == "0":
        certifi = certifi.resolve(strict=True)
        original, fingerprints = read_pem(certifi)
        change_certifi = expected not in fingerprints
        if change_certifi:
            combined = original.rstrip() + f"\n\n# LAN Caddy Root CA (verified SHA-256: {expected})\n" + root.strip() + "\n"

    if not (change_os or change_certifi):
        print("[DONE] Trust stores already up to date; no changes required.")
    else:
        if change_os:
            print(f"[{mode}] Refresh OS CA bundle: {os_bundle}")
        if change_certifi:
            print(f"[{mode}] Append verified root to: {certifi}")
        if apply == "0":
            print("[DRY-RUN] Re-run with --apply to update trust stores.")
        else:
            Path(backup_root).mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            backup = Path(tempfile.mkdtemp(prefix=stamp + ".", dir=backup_root))
            for changed, path, name in ((change_os, os_bundle, "os-ca-certificates.crt"),
                                        (change_certifi, certifi, "certifi-cacert.pem")):
                if changed:
                    shutil.copy2(path, backup / name)
            if change_os:
                if install_os:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    replace_pem(dest, root, 0o644)
                subprocess.run([update], check=True)
                if expected not in read_pem(os_bundle)[1]:
                    raise ValueError(f"OS CA refresh did not install the pinned root: {os_bundle}")
            if change_certifi:
                replace_pem(certifi, combined, certifi.stat().st_mode & 0o777)
                if expected not in read_pem(certifi)[1]:
                    raise ValueError(f"certifi bundle does not contain the pinned root: {certifi}")
            print(f"[APPLIED] Backups: {backup}. Restart Home Assistant Core before testing integrations.")
except (OSError, ValueError, subprocess.CalledProcessError) as error:
    print(f"ERROR: {error}", file=sys.stderr)
    if backup is not None:
        print(f"Trust may be partially updated. Backups: {backup}", file=sys.stderr)
    sys.exit(1)
PYTHON

# 3. Optional TLS handshake verification (no credentials submitted, CERT_REQUIRED)
if [[ -n "$VERIFY_URL" ]]; then
  echo "[VERIFY] Testing TLS handshake (CERT_REQUIRED) to: $VERIFY_URL"
  "$PYTHON_BIN" - "$VERIFY_URL" "$CERTIFI_BUNDLE" <<'PY'
import ssl, sys, urllib.error, urllib.request

url = sys.argv[1]
cafile = sys.argv[2] or None

if not url.startswith("https://"):
    sys.stderr.write("ERROR: verify URL must use https://\n")
    sys.exit(2)

try:
    from homeassistant.util.ssl import get_default_context
    ctx = get_default_context()
    source = "homeassistant.util.ssl.get_default_context()"
except Exception:
    ctx = ssl.create_default_context(cafile=cafile)
    source = f"ssl.create_default_context(cafile={cafile!r})"

assert ctx.verify_mode == ssl.CERT_REQUIRED, "TLS verification must remain CERT_REQUIRED"
assert ctx.check_hostname is True, "TLS hostname checking must remain enabled"

req = urllib.request.Request(url, method="GET")
try:
    with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
        print(f"[VERIFY OK] TLS succeeded via {source} (HTTP {resp.status}).")
except urllib.error.HTTPError as err:
    # HTTP 401/403/404 still proves TLS certificate chain + hostname verification passed.
    print(f"[VERIFY OK] TLS succeeded via {source} (HTTP {err.code}).")
PY
fi
