# Release notes

## Unreleased

- Add an opt-in [shared-puck light allowlist](SHARED-VOICE.md) for dedicated pairings using per-conversation history. No device permissions are granted by a voice match.

## 0.0.7 — DonnieFi source baseline

- Keep private history and pairing decisions when an unrelated conversation opens after idle expiry. Reject unavailable explicit history modes before dispatch.
- Propagate chat ownership on newer Home Assistant builds and reject inconsistent request headers, replay and status results. Wake waiting speech producers if playback fails.
- Remove JSON placeholders from pairing instructions. Run package checks and Hassfest on private branches, with HACS publication checks on public repositories.

## 0.0.6 — DonnieFi private source

- Update the README, install guide and attribution so the private DonnieFi pair is distinct from public upstream releases.
- Route HA manifest documentation and issue links to the DonnieFi fork. Retain Seth Ratner’s upstream MIT notice and history.
- Bump the HA manifest and Python project version together. Protocol 1.2, pairing and entity IDs stay the same. Negotiate caller metadata and the permitted session mode before dispatch. Require usable trust bundles before CA repair and verify the resulting trust stores.

## 0.0.5 — previous DonnieFi source

Added keepalive and same-job recovery changes, optional caller and speaker identity, and private CA tooling. The [0.0.5 readiness report](v0.0.5-readiness.html) is a historical staging snapshot.
