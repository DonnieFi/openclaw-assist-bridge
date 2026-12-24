import asyncio
import json

import pytest

from custom_components.openclaw_voice.shared_lights import TOOL, SharedLights, parse_light_policy

DEVICE = "a" * 32


def test_literal_policy_only_and_duplicate_keys():
    assert parse_light_policy("") is None
    assert parse_light_policy("{}") == {}
    assert parse_light_policy(json.dumps({DEVICE: ["light.desk"]})) == {DEVICE: ["light.desk"]}
    for invalid in [
        " ", "null", "[]", '{"room":["light.desk"]}',
        json.dumps({DEVICE: ["light.*"]}), json.dumps({DEVICE: ["lock.front"]}),
        json.dumps({DEVICE: ["light.desk", "light.desk"]}), f'{{"{DEVICE}":[],"{DEVICE}":[]}}',
    ]:
        with pytest.raises(ValueError):
            parse_light_policy(invalid)


def test_scoped_bundle_and_execute_time_exposure():
    calls = []
    exposed = {"light.desk", "light.other_room"}

    async def execute(entity, action):
        calls.append((entity, action))
        return True

    async def scenario():
        gate = SharedLights(["light.desk", "light.hidden"], exposed.__contains__, execute)
        bundle = gate.bundle()
        assert len(bundle["tools"]) == 1
        assert bundle["tools"][0]["parameters"]["properties"]["entity_id"]["enum"] == ["light.desk"]
        assert "light.other_room" not in json.dumps(bundle)
        for bad in [
            ("HassTurnOn", {"entity_id": "light.desk", "action": "on"}),
            (TOOL, {"entity_id": "light.other_room", "action": "on"}),
            (TOOL, {"entity_id": "light.hidden", "action": "off"}),
            (TOOL, {"entity_id": "light.desk", "action": "toggle"}),
            (TOOL, {"entity_id": "light.desk", "action": "on", "area": "whole house"}),
            (TOOL, {"entity_id": ["light.desk"], "action": "on"}),
        ]:
            assert (await gate.call(*bad))[1]
        assert not calls
        assert await gate.call(TOOL, {"entity_id": "light.desk", "action": "off"}) == ({"accepted": True}, False)
        exposed.remove("light.desk")
        assert (await gate.call(TOOL, {"entity_id": "light.desk", "action": "on"}))[1]
        assert calls == [("light.desk", "off")]
        assert gate.bundle()["tools"] == []

    asyncio.run(scenario())


@pytest.mark.asyncio
async def test_exchange_denial_does_not_execute_and_replay_is_once():
    from unittest.mock import AsyncMock
    from types import SimpleNamespace
    from custom_components.openclaw_voice.assist import AssistExchange
    from custom_components.openclaw_voice.client import VoiceTransportError

    execute = AsyncMock(return_value=True)
    client = SimpleNamespace(tool_claim=AsyncMock(), tool_result=AsyncMock())
    scope = SharedLights(["light.desk"], lambda _: True, execute)
    exchange = AssistExchange(scope.bundle(), client, scope)
    event = {"job_id": "job", "call_id": "denied", "tool_name": TOOL,
             "tool_args": {"entity_id": "light.other_room", "action": "on"}}
    assert [v async for v in exchange.deltas(event)] == []
    execute.assert_not_awaited()
    assert client.tool_result.await_args.args[1]["error"] is True

    broad = {**event, "call_id": "broad", "tool_name": "intent__HassTurnOn"}
    with pytest.raises(VoiceTransportError):
        _ = [v async for v in exchange.deltas(broad)]
    execute.assert_not_awaited()
    assert client.tool_claim.await_count == 1

    valid = {**event, "call_id": "once", "tool_args": {"entity_id": "light.desk", "action": "off"}}
    assert [v async for v in exchange.deltas(valid)] == []
    assert [v async for v in exchange.deltas(valid)] == []
    execute.assert_awaited_once_with("light.desk", "off")
    assert client.tool_claim.await_count == 2
    assert client.tool_result.await_count == 3
    assert client.tool_result.await_args.args[1]["data"] == {"accepted": True}


@pytest.mark.asyncio
async def test_real_conversation_entry_rejects_guard_if_device_control_disabled():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock, Mock, patch
    from custom_components.openclaw_voice.conversation import OpenClawConversation
    from custom_components.openclaw_voice.shared_lights import OPTION

    timing = Mock()
    entry = SimpleNamespace(options={OPTION: json.dumps({DEVICE: ["light.desk"]})}, data={})
    runtime = SimpleNamespace(entry=entry, timings=SimpleNamespace(start=lambda _: timing),
                              diagnostics=MagicMock())
    entity = SimpleNamespace(runtime=runtime, hass=object())
    request = SimpleNamespace(device_id=DEVICE, context=SimpleNamespace(user_id=None), language="en")
    log = SimpleNamespace(conversation_id="existing")
    with patch("custom_components.openclaw_voice.conversation.async_get_translations", AsyncMock(return_value={})), \
         patch("custom_components.openclaw_voice.conversation.ConversationRequest") as dispatch:
        result = await OpenClawConversation._handle(entity, request, log)
    dispatch.assert_not_called()
    assert result.response.response_type.value == "error"
