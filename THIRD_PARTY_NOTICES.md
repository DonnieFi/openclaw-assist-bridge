# Upstream provenance and acknowledgments

This DonnieFi fork is based on **Seth Ratner’s [`lordratner/openclaw-assist-bridge`](https://github.com/lordratner/openclaw-assist-bridge)** at [`87f0461`](https://github.com/lordratner/openclaw-assist-bridge/commit/87f0461f000d48ec35d7c5448670e3aa7f29cf10). See the pinned upstream commit for source history. The [original MIT copyright and license](LICENSE) are preserved. DonnieFi carries local keepalive, caller-routing, private CA, and documentation changes. The forks preserve the existing Gateway plugin ID and Home Assistant integration domain.

The implementation uses public [OpenClaw](https://github.com/openclaw/openclaw) and [Home Assistant](https://github.com/home-assistant/core) APIs. Framework source reviewed for the project is not bundled. Dependencies keep their own licenses.

**Source likeness.** At `13040618`, **2,232 of 2,411 (92.58%)** nonblank, non-comment lines in the DonnieFi Python component match the pinned parent in corresponding files, in order. This is a historical comparison of the cited revision, not a measurement of the 0.0.6 tree. This excludes docs, tests and metadata, and is not a measure of authorship.

## Acknowledgments for the wider stack

[Vito / VACInc](https://github.com/VACInc/clawvoice) contributed the vendored speaker-ID and Wyoming tee foundation to Sovereign Voice. [Marvin](https://github.com/Marvinthebored/voice-stack) provided a design reference for board audio and turn handling. [Michał Zaniewicz](https://github.com/MichalZaniewicz/esphome-waveshare-esp32-s3-audio-va) provided its firmware baseline. Those components are separate from this fork. [Sovereign Voice credits](https://github.com/DonnieFi/sovereign-voice/blob/main/CREDITS.md)

## Community projects reviewed during upstream design

The [original research review](planning/06-RESEARCH-REUSE-AND-LICENSE-REVIEW.md) records what the following projects helped evaluate. They are not source bases or bundled dependencies of this fork.

- [Tyler Warburton / sprite-core](https://github.com/tylerwarburton/sprite-core)
- [Levi Voelz / openclaw-plugin-voice-chat](https://github.com/levivoelz/openclaw-plugin-voice-chat)
- [JadCham / ha-openclaw-assistant](https://github.com/JadCham/ha-openclaw-assistant)
- [Tech Art Ltd / OpenClawHomeAssistantIntegration](https://github.com/techartdev/OpenClawHomeAssistantIntegration)
- [ddrayne / openclaw-homeassistant](https://github.com/ddrayne/openclaw-homeassistant)
- [Tristan Brotherton / voicepe-realtime](https://github.com/TristanBrotherton/voicepe-realtime)
- [inxaos-repo / openclaw-voice-satellite](https://github.com/inxaos-repo/openclaw-voice-satellite)
- [wortmanb / friday-voice](https://github.com/wortmanb/friday-voice)
- [PrayerfulDrop / HA-OpenClaw-Conversation-Agent-and-Bridge](https://github.com/PrayerfulDrop/HA-OpenClaw-Conversation-Agent-and-Bridge)
- [Epiphytic / openclaw-voice](https://github.com/Epiphytic/openclaw-voice)
- [croccio / openclaw-conversation](https://github.com/croccio/openclaw-conversation)
- [AurelioB / ha-codex-voice](https://github.com/AurelioB/ha-codex-voice)
