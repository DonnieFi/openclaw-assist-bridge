![OpenClaw Assist Bridge, Home Assistant Assist to OpenClaw Gateway](docs/assets/openclaw-assist-bridge-banner.jpg)

# OpenClaw Assist Bridge

**Home Assistant integration · DonnieFi v0.0.7 source baseline** · [Install](docs/INSTALL.md) · [Changes](docs/RELEASE-NOTES.md) · [Acknowledgments](THIRD_PARTY_NOTICES.md)

Connect Home Assistant Assist to an existing OpenClaw agent. This is the **Home Assistant-side** integration, shown as **OpenClaw Home Assistant** in HA. Its stable domain is `openclaw_voice`. Install the matching [DonnieFi Gateway plugin](https://github.com/DonnieFi/openclaw-home-assistant) on the OpenClaw host.

## What it adds

- **OpenClaw Conversation**, **OpenClaw STT**, and **OpenClaw TTS** entities. Use all three or keep your existing HA speech engines and use only the conversation entity.
- Scoped pairing, keepalive and same-job recovery for longer turns. Signed-in HA accounts are forwarded when the Gateway supports caller binding. Ambient speaker lookup is off by default, and speaker hints do not authorize private calendar access.
- `openclaw_voice.query` for text or spoken responses and `openclaw_voice.start_conversation` for compatible Assist satellites. [Example automations and setup](docs/PRODUCT.md) · [Native Assist tools](docs/NATIVE-ASSIST.md).
- Optional [Family Pack](https://github.com/DonnieFi/oc-family-pack) integration for household routing. Neither Family Pack nor Sovereign Voice is required. Family Pack’s declared OpenClaw host range does not overlap this pair’s declared Gateway peers. Co-installation is not a qualified release configuration.

## Optional shared-puck lighting (unreleased)

The [one-puck pilot](docs/SHARED-VOICE.md) restricts the Home Assistant tools offered by a dedicated pairing to explicitly listed lights. It is off by default. Use a separate, restricted agent and follow the acceptance checks before enabling it. This option does not restrict unrelated Gateway tools.

## Optional speaker greetings

For a Sovereign Voice puck, keep **OpenClaw Conversation** and select the
Wyoming STT tee in the puck’s Assist pipeline. Install the separate
[Sovereign Voice reply adapter](https://github.com/DonnieFi/sovereign-voice/blob/main/docs/speaker-replies.md)
in Home Assistant for name-first speech and ring colours. It uses a match
from that question, not the bridge’s ambient speaker sensor. Leave that
sensor unset for this setup.

## Install the DonnieFi pair

1. Prepare the [DonnieFi Gateway plugin v0.0.7](https://github.com/DonnieFi/openclaw-home-assistant/blob/main/docs/INSTALL.md) and select an existing agent there.
2. From a clean checkout of this repo, install the matching v0.0.7 component using the [source install guide](docs/INSTALL.md). The upstream HACS repo does **not** install this fork.
3. Issue a one-use code on the Gateway and add **OpenClaw Home Assistant** in HA under **Settings → Devices & services**. Enter the Gateway URL and the code, not a Gateway owner token.
4. Select the OpenClaw conversation entity and your preferred speech engines in one test Assist pipeline, then assign it to the intended device. Leave other pipelines alone.

Use Home Assistant 2026.10.4 or later with its supported Python runtime. See [compatibility](docs/COMPATIBILITY.md) for the tested historical host combinations and [CA trust](docs/CA-TRUST.md) if using a private HTTPS CA. For existing connections, use the [upgrade guide](docs/INSTALL.md#upgrade-and-rollback) and retain the config entry, entity IDs and pairing. Version 0.0.7 protects private follow-ups across idle recovery and validates replay ownership. It retains protocol 1.2 and the existing pairing.

## Try a text query

```yaml
action: openclaw_voice.query
data:
  config_entry_id: YOUR_ENTRY_ID
  prompt: "Give me a short update."
  session_mode: per_conversation
response_variable: answer
```

Add a supported `speaker` target for playback, or use `openclaw_voice.start_conversation` with a satellite that supports native interactive conversation. An accepted speech request is not proof that audio played. [Actions and examples](docs/PRODUCT.md) · [Logging and diagnostics](docs/LOGGING.md).

## Acknowledgments

This fork retains the upstream code and MIT notice of **Seth Ratner’s [openclaw-assist-bridge](https://github.com/lordratner/openclaw-assist-bridge)**. Thanks also to **Vito / VACInc**, **Marvin**, and **Michał Zaniewicz** for their work on the wider Sovereign Voice stack and to the community projects reviewed during the original bridge design. [Full acknowledgments and disposition](THIRD_PARTY_NOTICES.md) · [MIT license](LICENSE)
