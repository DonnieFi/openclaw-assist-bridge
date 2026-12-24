"""Optional caller-identity resolution and transport sanitization."""
from __future__ import annotations

import math
import re
import time

DEFAULT_SPEAKER_SENSOR = ""
DEFAULT_SPEAKER_MAX_AGE = 5.0
MIN_SPEAKER_MAX_AGE = 1.0
MAX_SPEAKER_MAX_AGE = 120.0
FUTURE_SKEW_SECONDS = 0.0

ALLOWED_CALLER_KINDS = frozenset({"ha_user", "speaker"})
_RESERVED_CALLER_IDS = frozenset({"unknown", "unavailable", "none"})
_CALLER_ID_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
_SPEAKER_ENTITY_RE = re.compile(r"\Asensor\.[a-z0-9_]+\Z")


def _valid_caller_id(value) -> bool:
    return (
        isinstance(value, str)
        and bool(_CALLER_ID_RE.fullmatch(value))
        and value.lower() not in _RESERVED_CALLER_IDS
    )


def sanitize_caller(caller) -> dict:
    """Validate and copy a caller identity payload before transport serialization."""
    if not isinstance(caller, dict) or set(caller) != {"kind", "id"}:
        raise ValueError("invalid caller")
    kind = caller.get("kind")
    caller_id = caller.get("id")
    if not isinstance(kind, str) or kind not in ALLOWED_CALLER_KINDS or not _valid_caller_id(caller_id):
        raise ValueError("invalid caller")
    return {"kind": kind, "id": caller_id}


def normalize_speaker_sensor(value) -> str:
    """Validate optional speaker-ID sensor entity ID; empty/None disables lookup."""
    if value is None:
        return DEFAULT_SPEAKER_SENSOR
    if not isinstance(value, str):
        raise ValueError("invalid speaker sensor")
    cleaned = value.strip()
    if not cleaned:
        return DEFAULT_SPEAKER_SENSOR
    if not _SPEAKER_ENTITY_RE.fullmatch(cleaned):
        raise ValueError("invalid speaker sensor")
    return cleaned


def normalize_speaker_max_age(value) -> float:
    """Validate speaker-ID freshness window in seconds."""
    if value is None:
        return DEFAULT_SPEAKER_MAX_AGE
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("invalid speaker max age")
    seconds = float(value)
    if not math.isfinite(seconds) or not (MIN_SPEAKER_MAX_AGE <= seconds <= MAX_SPEAKER_MAX_AGE):
        raise ValueError("invalid speaker max age")
    return seconds


def resolve_caller(
    hass,
    user_input,
    *,
    speaker_sensor: str | None = DEFAULT_SPEAKER_SENSOR,
    max_age_seconds: float = DEFAULT_SPEAKER_MAX_AGE,
    now: float | None = None,
) -> dict | None:
    """Resolve authenticated HA user or fresh enforced speaker-ID; else None (guest)."""
    ctx = getattr(user_input, "context", None)
    ha_user_id = getattr(ctx, "user_id", None)
    if ha_user_id is not None and ha_user_id != "":
        # Authenticated HA context: never fall through to ambient room speaker-ID.
        if _valid_caller_id(ha_user_id):
            return {"kind": "ha_user", "id": ha_user_id}
        return None

    try:
        sensor_entity = normalize_speaker_sensor(speaker_sensor)
        max_age = normalize_speaker_max_age(max_age_seconds)
    except ValueError:
        return None
    states = getattr(hass, "states", None)
    state = states.get(sensor_entity) if states is not None and sensor_entity else None
    speaker_id = getattr(state, "state", None)
    if not _valid_caller_id(speaker_id):
        return None

    attrs = getattr(state, "attributes", None) or {}
    if not isinstance(attrs, dict) or attrs.get("enforced") is not True:
        return None

    # Conversation IDs can span multiple turns. Require the HA request context
    # and originating device, never a tee-local ID or ambient last-speaker value.
    for key, expected in (("ha_context_id", getattr(ctx, "id", None)),
                          ("device_id", getattr(user_input, "device_id", None))):
        if not isinstance(expected, str) or not expected.strip() or attrs.get(key) != expected:
            return None

    ts = attrs.get("ts")
    if isinstance(ts, bool) or not isinstance(ts, (int, float)):
        return None
    ts_val = float(ts)
    if not math.isfinite(ts_val):
        return None

    current = time.time() if now is None else float(now)
    age = current - ts_val
    if not (-FUTURE_SKEW_SECONDS <= age <= max_age):
        return None
    return {"kind": "speaker", "id": speaker_id}
