# Keep Home Assistant trust aligned with a private Gateway CA

Home Assistant must trust the CA that signs your Gateway's HTTPS certificate.
A Core container replacement can reset its OS CA bundle and certifi bundle.
Use a public root CA PEM from a trusted administrator. Never give the script a
private key or trust an unverified certificate obtained from the connection.

Set `CADDY_ROOT_CERT` to the public PEM path and `EXPECTED_SHA256` to the
fingerprint obtained separately from the operator. They can also be supplied
as `--cert` and `--fingerprint`. No deployment certificate or fingerprint is
built in.

1. Run `bash scripts/reapply-ha-caddy-trust.sh` for a dry run. It checks each
   enabled trust destination and refuses conflicting certificates. If renewing
   an existing trust entry, use `--os-dest` to name that entry explicitly.
2. Run again with `--apply` only if changes are needed. The script backs up the
   bundles it will modify, retains their existing roots, and verifies the pin
   after writing. If a write fails partway through, it reports the backup location.
3. Optionally add `--verify-url` with your own Gateway HTTPS endpoint to check
   certificate and hostname verification without sending a credential.
4. After applying changes, restart Home Assistant Core through its normal lifecycle
   so the process can rebuild its cached TLS contexts.
