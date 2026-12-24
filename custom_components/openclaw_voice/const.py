"""Configuration ownership and integration constants."""
from homeassistant.const import Platform

from .caller import (
    DEFAULT_SPEAKER_MAX_AGE,
    DEFAULT_SPEAKER_SENSOR,
    MAX_SPEAKER_MAX_AGE,
    MIN_SPEAKER_MAX_AGE,
)

DOMAIN = "openclaw_voice"
PLATFORMS = [Platform.STT, Platform.CONVERSATION, Platform.TTS]
API_PATH = "/plugins/openclaw-home-assistant/v1"
CONF_URL = "url"
CONF_CLIENT_TOKEN = "client_token"
CONF_CLIENT_ID = "client_id"
CONF_SESSION_MODE = "session_mode"
CONF_SPEAKER_SENSOR = "speaker_sensor"
CONF_SPEAKER_MAX_AGE = "speaker_max_age"
DEFAULT_SESSION_MODE = "persistent"
