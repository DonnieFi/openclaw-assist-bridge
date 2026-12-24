"""Bound mode/epoch per HA conversation; options never retarget a follow-up."""
from dataclasses import dataclass
from hashlib import sha256
from time import monotonic

from .capabilities import SESSION_MODES
from .transport import VoiceTransportError


@dataclass
class ConversationState:
    mode: str
    epoch: str
    expires: float
    handle: str | None = None
    audience: str | None = None
    job_id: str | None = None
    request_id: str | None = None
    explicit: bool = False


class Conversations:
    def __init__(self, *, limit=1024, ttl=900, clock=monotonic):
        self._states: dict[str, ConversationState] = {}
        # Expiry ends a transport lease, not the caller's choice of history.
        # Retain only the routing decision, never a usable handle or payload.
        self._retired: dict[bytes, ConversationState] = {}
        self._limit, self._ttl, self._clock = limit, ttl, clock
        self._active: set[str] = set()

    def begin(self, conversation_id: str):
        if conversation_id in self._active:
            raise VoiceTransportError("conversation_busy")
        if len(self._active) >= self._limit:
            raise VoiceTransportError("conversation_capacity")
        self._active.add(conversation_id)

    def end(self, conversation_id: str):
        self._active.discard(conversation_id)

    def _reserve(self, now: float):
        if len(self._states) < self._limit:
            return
        for identity, state in tuple(self._states.items()):
            if state.expires <= now and identity not in self._active:
                self._states.pop(identity)
                key = sha256(identity.encode()).digest()
                self._retired[key] = ConversationState(state.mode, state.epoch, 0, explicit=state.explicit)
                if len(self._retired) > self._limit:
                    self._retired.pop(next(iter(self._retired)))
                return
        raise VoiceTransportError("conversation_capacity")

    def select(self, conversation_id: str, default: str, epoch: str, override: str | None = None):
        now = self._clock()
        state = self._states.get(conversation_id)
        if state:
            if state.expires <= now:
                raise VoiceTransportError("conversation_expired")
            if state.epoch != epoch:
                raise VoiceTransportError("profile_changed")
            if override is not None and override != state.mode:
                raise VoiceTransportError("conversation_mode_conflict")
            state.expires = now + self._ttl
            state.explicit |= override is not None
            return state
        if sha256(conversation_id.encode()).digest() in self._retired:
            raise VoiceTransportError("conversation_expired")
        mode = override or default
        if mode not in SESSION_MODES:
            raise VoiceTransportError("invalid_session_mode")
        self._reserve(now)
        state = ConversationState(mode, epoch, now + self._ttl, explicit=override is not None)
        self._states[conversation_id] = state
        return state

    def recover(self, conversation_id: str, default: str, epoch: str, override: str | None = None, *, supported=None):
        """Rotate pre-admission transport state; never adopt another paired caller."""
        key = sha256(conversation_id.encode()).digest()
        prior = self._states.get(conversation_id) or self._retired.get(key)
        explicit = override is not None or bool(prior and prior.explicit)
        if prior:
            if prior.epoch.split(":", 1)[0] != epoch.split(":", 1)[0]:
                raise VoiceTransportError("profile_changed")
            if override is not None and override != prior.mode:
                raise VoiceTransportError("conversation_mode_conflict")
            mode = prior.mode
            if supported is not None and mode not in supported:
                # An implicit shared default may narrow to private. A private
                # thread must never widen to shared history on refresh.
                if explicit or mode != "persistent":
                    raise VoiceTransportError("invalid_session_mode")
                mode = default
        else:
            mode = override or default
        if mode not in SESSION_MODES or (supported is not None and mode not in supported):
            raise VoiceTransportError("invalid_session_mode")
        now = self._clock()
        if conversation_id not in self._states:
            self._reserve(now)
        self._retired.pop(key, None)
        state = ConversationState(mode, epoch, now + self._ttl, explicit=explicit)
        self._states[conversation_id] = state
        return state

    def close(self, conversation_id: str):
        self._states.pop(conversation_id, None)
        self._retired.pop(sha256(conversation_id.encode()).digest(), None)

    def receipt(self, conversation_id: str):
        """Read the current transport attempt, not a pre-recovery state object."""
        state = self._states.get(conversation_id)
        return {"request_id": state.request_id, "job_id": state.job_id, "mode": state.mode} if state else None

    def seed(self, conversation_id: str, mode: str, epoch: str):
        """Remember an action's epoch before the native device starts listening."""
        if conversation_id not in self._states:
            self.select(conversation_id, mode, epoch, mode)
