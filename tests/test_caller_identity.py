"""Offline deterministic unit tests for caller identity resolution and turn serialization."""
import json
import math
from types import SimpleNamespace

import pytest

from custom_components.openclaw_voice.caller import (
    DEFAULT_SPEAKER_MAX_AGE,
    DEFAULT_SPEAKER_SENSOR,
    normalize_speaker_max_age,
    normalize_speaker_sensor,
    resolve_caller as _resolve_caller,
    sanitize_caller,
)
from custom_components.openclaw_voice.client import VoiceClient, VoiceTransportError

JOB = "00000000-0000-4000-8000-000000000001"
HANDLE = "00000000-0000-4000-8000-000000000002"
SENSOR = "sensor.sovereign_voice_audio_last_speaker"
NOW = 1_770_000_000.0


class FakeStates:
    def __init__(self, mapping=None):
        self._mapping = dict(mapping or {})
        self.queries = []

    def get(self, entity_id):
        self.queries.append(entity_id)
        return self._mapping.get(entity_id)


def make_hass(state=None, entity_id=SENSOR):
    mapping = {entity_id: state} if state is not None else {}
    return SimpleNamespace(states=FakeStates(mapping))


def make_input(user_id=None):
    ctx = SimpleNamespace(user_id=user_id) if user_id is not None else SimpleNamespace(user_id=None)
    ctx.id = "turn-a"
    return SimpleNamespace(context=ctx, device_id="kitchen")


def make_state(value, **attrs):
    return SimpleNamespace(state=value, attributes={"device_id": "kitchen", "ha_context_id": "turn-a", **attrs})


class RecordingClient(VoiceClient):
    def __init__(self):
        super().__init__(SimpleNamespace(closed=False), "http://fixture.invalid", "x" * 32, "r1")
        self.calls = []

    async def wire_events(self, path, request_id, **kwargs):
        self.calls.append((path, request_id, kwargs))
        yield {"job_id": JOB, "sequence": 1, "type": "phase", "phase": "running"}
        yield {"job_id": JOB, "sequence": 2, "type": "text_delta", "message_id": 0, "text": "ok"}
        yield {"job_id": JOB, "sequence": 3, "type": "done", "continue_conversation": False}


def test_resolve_caller_ha_user_takes_precedence_and_skips_sensor():
    hass = make_hass(make_state("alice", enforced=True, ts=NOW))
    result = _resolve_caller(hass, make_input("ha_user_01"), speaker_sensor=SENSOR, now=NOW)
    assert result == {"kind": "ha_user", "id": "ha_user_01"}
    assert hass.states.queries == []


def test_resolve_caller_ha_user_works_with_default_disabled_sensor():
    hass = make_hass()
    result = _resolve_caller(hass, make_input("sample-1"), now=NOW)
    assert result == {"kind": "ha_user", "id": "sample-1"}
    assert hass.states.queries == []


def test_resolve_caller_default_disabled_sensor_returns_none_without_querying_states():
    hass = make_hass(make_state("alice", enforced=True, ts=NOW))
    assert DEFAULT_SPEAKER_SENSOR == ""
    assert _resolve_caller(hass, make_input(None), now=NOW) is None
    assert hass.states.queries == []


@pytest.mark.parametrize("age", [0.0, 1.0, DEFAULT_SPEAKER_MAX_AGE])
def test_resolve_caller_accepts_fresh_enforced_speaker(age):
    hass = make_hass(make_state("alice.voice_1", enforced=True, ts=NOW - age))
    result = _resolve_caller(hass, make_input(None), speaker_sensor=SENSOR, now=NOW)
    assert result == {"kind": "speaker", "id": "alice.voice_1"}
    assert hass.states.queries == [SENSOR]


def test_resolve_caller_honors_custom_sensor_and_freshness_window():
    custom_sensor = "sensor.kitchen_last_speaker"
    hass = make_hass(make_state("bob", enforced=True, ts=NOW - 25.0), entity_id=custom_sensor)
    assert _resolve_caller(hass, make_input(None), speaker_sensor=custom_sensor, max_age_seconds=15.0, now=NOW) is None
    assert _resolve_caller(hass, make_input(None), speaker_sensor=custom_sensor, max_age_seconds=30.0, now=NOW) == {
        "kind": "speaker",
        "id": "bob",
    }


@pytest.mark.parametrize("attrs", [
    {"enforced": False, "ts": NOW},
    {"ts": NOW},
    {"enforced": "true", "ts": NOW},
    {"enforced": 1, "ts": NOW},
    {"enforced": None, "ts": NOW},
])
def test_resolve_caller_rejects_shadow_or_unenforced_speaker(attrs):
    hass = make_hass(make_state("alice", **attrs))
    assert _resolve_caller(hass, make_input(None), speaker_sensor=SENSOR, now=NOW) is None


@pytest.mark.parametrize("age", [15.01, 60.0, -0.01, -2.01, -10.0])
def test_resolve_caller_rejects_stale_or_future_skewed_speaker(age):
    hass = make_hass(make_state("alice", enforced=True, ts=NOW - age))
    assert _resolve_caller(hass, make_input(None), speaker_sensor=SENSOR, max_age_seconds=15.0, now=NOW) is None


@pytest.mark.parametrize("bad_ts", [None, "1770000000", True, False, math.nan, math.inf, -math.inf])
def test_resolve_caller_rejects_invalid_timestamps(bad_ts):
    attrs = {"enforced": True} if bad_ts is None else {"enforced": True, "ts": bad_ts}
    hass = make_hass(make_state("alice", **attrs))
    assert _resolve_caller(hass, make_input(None), speaker_sensor=SENSOR, now=NOW) is None


@pytest.mark.parametrize("bad_state", [
    "", "unknown", "Unknown", "UNKNOWN", "unavailable", "Unavailable", "None",
    " bad", "-bad", "a/b", "alice\n", "x" * 65, None,
])
def test_resolve_caller_rejects_unknown_or_invalid_speaker_state(bad_state):
    hass = make_hass(make_state(bad_state, enforced=True, ts=NOW))
    assert _resolve_caller(hass, make_input(None), speaker_sensor=SENSOR, now=NOW) is None


@pytest.mark.parametrize("bad_max_age", [0, -1, 120.01, 999999, True, False, math.nan, math.inf, "15"])
def test_resolve_caller_rejects_out_of_bounds_or_corrupt_max_age(bad_max_age):
    hass = make_hass(make_state("alice", enforced=True, ts=NOW))
    assert _resolve_caller(hass, make_input(None), speaker_sensor=SENSOR, max_age_seconds=bad_max_age, now=NOW) is None


def test_resolve_caller_missing_sensor_and_missing_context_safe_fallback():
    hass = make_hass(None)
    assert _resolve_caller(hass, make_input(None), speaker_sensor=SENSOR, now=NOW) is None
    assert _resolve_caller(hass, SimpleNamespace(), speaker_sensor=SENSOR, now=NOW) is None
    assert _resolve_caller(SimpleNamespace(), make_input(None), speaker_sensor=SENSOR, now=NOW) is None


@pytest.mark.parametrize("bad_user_id", ["bad user/id", "alice\n", "unknown", "Unavailable", 12345])
def test_resolve_caller_invalid_ha_user_id_fails_closed_without_speaker_fallback(bad_user_id):
    hass = make_hass(make_state("alice", enforced=True, ts=NOW))
    assert _resolve_caller(hass, make_input(bad_user_id), speaker_sensor=SENSOR, now=NOW) is None
    assert hass.states.queries == []


def test_resolve_caller_empty_string_ha_user_id_allows_speaker_lookup():
    hass = make_hass(make_state("alice", enforced=True, ts=NOW))
    assert _resolve_caller(hass, make_input(""), speaker_sensor=SENSOR, now=NOW) == {
        "kind": "speaker",
        "id": "alice",
    }


def test_speaker_option_normalizers():
    assert normalize_speaker_sensor(None) == ""
    assert normalize_speaker_sensor("") == ""
    assert normalize_speaker_sensor("  ") == ""
    assert normalize_speaker_sensor(f" {SENSOR} ") == SENSOR
    for bad in ["light.kitchen", "sensor.Bad-Name", "sensor.", 123]:
        with pytest.raises(ValueError):
            normalize_speaker_sensor(bad)

    assert normalize_speaker_max_age(None) == DEFAULT_SPEAKER_MAX_AGE
    assert normalize_speaker_max_age(1) == 1.0
    assert normalize_speaker_max_age(120) == 120.0
    for bad in [0, -5, 121, True, False, "15", math.nan, math.inf]:
        with pytest.raises(ValueError):
            normalize_speaker_max_age(bad)


@pytest.mark.asyncio
async def test_voice_client_turn_omits_caller_when_none():
    client = RecordingClient()
    events = [event async for event in client.turn(HANDLE, "hello")]
    assert [e["type"] for e in events] == ["text_delta", "done"]
    assert len(client.calls) == 1
    path, request_id, kwargs = client.calls[0]
    assert path == "/turns"
    raw = kwargs["data"]
    assert raw.endswith(b"\n")
    payload = json.loads(raw.decode())
    assert payload == {
        "protocol_major": 1,
        "profile_revision": "r1",
        "request_id": request_id,
        "conversation_handle": HANDLE,
        "text": "hello",
    }
    assert "caller" not in payload


@pytest.mark.asyncio
@pytest.mark.parametrize("caller", [
    {"kind": "ha_user", "id": "user-123"},
    {"kind": "speaker", "id": "alice"},
])
async def test_voice_client_turn_serializes_caller_with_optional_context_and_assist(caller):
    client = RecordingClient()
    assist = {"tools": []}
    events = [
        event async for event in client.turn(
            HANDLE,
            "turn on the lamp",
            context="room=office",
            assist=assist,
            caller=caller,
        )
    ]
    assert [e["type"] for e in events] == ["text_delta", "done"]
    assert len(client.calls) == 1
    path, request_id, kwargs = client.calls[0]
    assert path == "/turns"
    payload = json.loads(kwargs["data"].decode())
    assert payload == {
        "protocol_major": 1,
        "profile_revision": "r1",
        "request_id": request_id,
        "conversation_handle": HANDLE,
        "text": "turn on the lamp",
        "context": "room=office",
        "assist": assist,
        "caller": caller,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_caller", [
    {},
    {"kind": "owner", "id": "alice"},
    {"kind": "speaker", "id": "alice", "role": "admin"},
    {"kind": "speaker", "id": "unknown"},
    {"kind": "speaker", "id": "alice\n"},
    {"kind": "ha_user", "id": "bad/user"},
    "alice",
])
async def test_voice_client_turn_rejects_invalid_caller_before_transport(bad_caller):
    client = RecordingClient()
    with pytest.raises(VoiceTransportError) as err:
        _ = [event async for event in client.turn(HANDLE, "hello", caller=bad_caller)]
    assert err.value.code == "invalid_turn"
    assert client.calls == []


def test_sanitize_caller_returns_defensive_copy():
    original = {"kind": "speaker", "id": "alice"}
    cleaned = sanitize_caller(original)
    assert cleaned == original
    assert cleaned is not original

@pytest.mark.parametrize("mismatch", [
    {"ha_context_id": None}, {"ha_context_id": "turn-b"},
    {"device_id": None}, {"device_id": "bedroom"},
])
def test_fresh_speaker_must_match_this_device_and_turn(mismatch):
    hass = make_hass(make_state("alex", enforced=True, ts=NOW, **mismatch))
    assert _resolve_caller(hass, make_input(), speaker_sensor=SENSOR, now=NOW) is None


def test_no_ambient_speaker_reuse_on_followup():
    hass = make_hass(make_state("alex", enforced=True, ts=NOW))
    request = make_input()
    assert _resolve_caller(hass, request, speaker_sensor=SENSOR, now=NOW)
    request.context.id = "turn-b"
    assert _resolve_caller(hass, request, speaker_sensor=SENSOR, now=NOW) is None
