# Install the DonnieFi Home Assistant bridge

Use this **DonnieFi v0.0.7** integration alongside the [DonnieFi Gateway plugin v0.0.7](https://github.com/DonnieFi/openclaw-home-assistant/blob/main/docs/INSTALL.md). Both use protocol **1.2**. The HA label is **OpenClaw Home Assistant** and the domain remains `openclaw_voice`.

## Install from source

1. Prepare the Gateway and choose an OpenClaw agent using the [companion guide](https://github.com/DonnieFi/openclaw-home-assistant/blob/main/docs/INSTALL.md). For HTTPS on a private CA, see [CA trust](CA-TRUST.md).
2. Use a clean checkout of this repository at the reviewed revision. Confirm that `custom_components/openclaw_voice/manifest.json` reports `0.0.7`, and record the revision. On a build host, run the package validator.

   ```sh
   python scripts/validate_package.py
   ```

3. Make a protected backup of the existing integration files and HA configuration before an upgrade. Using your normal HA file-deployment method, place the reviewed `custom_components/openclaw_voice/` directory under the HA configuration directory. Copy the whole component, not just its manifest. Keep unrelated components and HA internal storage untouched.
4. Restart Home Assistant Core to load the Python code. Confirm the loaded version and that any existing connection and entity IDs are unchanged.

Do not install the public upstream HACS repo to get DonnieFi v0.0.7. A HACS install only manages the HA component, not the Gateway plugin. If you already use HACS, document which source owns the directory before switching to manual deployment so an upstream update does not overwrite the DonnieFi copy.

## Pair and choose a pipeline

1. On the Gateway, issue a short-lived one-use code for a new connection.

   ```sh
   openclaw gateway call openclaw_home_assistant.pairing.issue --params '{"label":"Home Assistant"}' --json
   ```

2. In Home Assistant, open **Settings → Devices & services → Add integration → OpenClaw Home Assistant**. Enter the Gateway base URL and code. Do not enter the Gateway admin credential. Existing paired installs need not re-pair for this version bump.
3. Under **Settings → Voice assistants**, select **OpenClaw Conversation** and your intended STT/TTS entities in a test pipeline. Verify a text query, then speech and satellite follow-up if you use them. Confirm actual playback before moving other devices.
4. Only the optional speaker sensor is off by default. Signed-in HA accounts can use isolated `per_conversation` history when the paired Gateway supports it. A recognized speaker is a presentation hint, not permission to see private calendars or administer the Gateway. Use [native Assist authorization](NATIVE-ASSIST.md) for device-control configuration.

## Upgrade and rollback

Keep the existing HA config entry, entity IDs and pairing. A Python config-entry reload is not a substitute for a Core restart after files change. If you roll back, restore the prior component files, restart Core, and check the existing connection and pipeline. Keep private household voice reads off when rolling back to a pair without caller-bound history. Do not remove and re-add it merely to change the installation method. See [compatibility](COMPATIBILITY.md) and [logging](LOGGING.md) when investigating a failure.

## Public upstream and credits

[Seth Ratner’s upstream HA integration](https://github.com/lordratner/openclaw-assist-bridge) has separate release archives and HACS instructions. Those installs do not include DonnieFi’s changes. [Provenance and acknowledgments](../THIRD_PARTY_NOTICES.md)

### Upgrading speaker hints

The optional sensor now requires a trusted producer that attaches the exact HA request context ID as `ha_context_id` and the originating HA `device_id`, along with a valid speaker state, numeric source timestamp `ts` and boolean `enforced: true`. Missing, future, expired or mismatched results fall back to guest. New entries default to five seconds. Existing explicit age limits remain in effect. A conversation ID can span turns and cannot substitute for a request context. The diagnostic Wyoming tee cannot supply this correlation. Leave the sensor unset for that installation.

The options selector follows the connected Gateway’s advertised history modes. With household run policy only `per_conversation` is available. Existing conversations retain their original history rules.
