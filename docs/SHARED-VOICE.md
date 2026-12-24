# Shared-puck lighting pilot

This opt-in policy adds a small shared-puck control surface to the Home Assistant companion. It is not a biometric login, a replacement for Home Assistant Assist permissions, or a multiplayer role integration. No lights are configured by default; existing pairings are unchanged unless the option is set.

## Repositories and ownership

| Layer | Responsibility | This change |
| --- | --- | --- |
| [OpenClaw Assist Bridge](https://github.com/DonnieFi/openclaw-assist-bridge) | Home Assistant conversation entry and tool execution | Adds the per-puck lighting policy and guards execution in HA. |
| [Sovereign Voice](https://github.com/DonnieFi/sovereign-voice) | ESPHome audio, Wyoming tee, speaker matching | Unchanged. A future shared-voice role needs a trusted correlation ID carried through the same turn, not the last MQTT speaker label. |
| [OpenClaw Home Assistant](https://github.com/DonnieFi/openclaw-home-assistant) | Paired Gateway hosting the voice agent | No code changes. A separate restricted agent and fresh conversational history are prerequisites. |
| [Family Pack](https://github.com/DonnieFi/oc-family-pack) and Multiplayer | Household roster/private reads, and Gateway project roles | Unchanged. Private reads and access to projects remain tied to the respective signed-in accounts. |

## One-puck acceptance

1. Use a test pairing to a **dedicated shared-voice agent**. Do not reuse an agent holding personal conversation history, private memory, files, or credentials. No shell, browser, MCP, generic Home Assistant API, calendar, or other side-door tools on the agent. Keep the agent's Home Assistant relay capability only as needed by this feature.
2. Use a fresh test Assist pipeline routed to this integration, with **Prefer handling commands locally** off; otherwise Home Assistant can handle a command before calling this companion. Assign only the test puck. Use **per-conversation** and enable **Device control** on the pairing to use the restricted relay.
3. In the integration's options set **Shared voice light allowlist (JSON)** to a JSON object keyed by Home Assistant device registry ID for the *originating puck*. The values are the exact exposed individual lights the puck is allowed to control, for example:

   ```json
   {"0123456789abcdef0123456789abcdef":["light.example_bench"]}
   ```

   Use dummy test entities first. Do not include whole-room groups, plugs masquerading as lights, or any entity whose effect you don't want accessible to anyone near the puck. Keep unrelated entities unexposed to this test. Never paste tokens, voice recordings, or real household IDs into the PR.
4. Verify one exposed allowed light turns on and off exactly once. Verify each of the following produces no HA effect: a different light, an area, a group, more than one target, a lock, an unknown puck, and a target removed from Assist exposure. Verify the Gateway receives no personal history or generic HA state/tool bundle from the new profile.
5. Verify Home Assistant's preferred-local path and any alternate Gateway tools cannot bypass these constraints in this configuration. Do not put the test profile on a shared physical device until both negative controls pass. Roll back by unassigning the test pipeline **before** switching any settings back. Clearing the option restores the pairing's normal Assist behavior, not an equivalent restrictive mode.

## Named household roles: intentionally not activated here

The existing tee-local UUID and last-speaker sensor do not establish which Assist request produced a speaker match. The stock Wyoming STT path returns transcript text, not an attested speaker result linked to the same conversation turn. This pilot therefore keeps everyone using the shared puck within the same explicitly configured low-risk surface.

To add distinct parent and kid **household control profiles**, the audio and HA layers must first demonstrate one trusted turn identifier and originating device across capture, classifier, conversation, and execution. Reject absent, late, superseded, or uncertain results and fall back to the guest profile. Test a second speaker immediately following the first, cancellation, retry, replay, and a different puck. Even with that proof, use the speaker result only for low-risk scopes and personalization; it must not become private calendar access, administrative authority, or a signed-in Multiplayer role.
