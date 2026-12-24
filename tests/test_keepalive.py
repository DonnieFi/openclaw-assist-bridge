"""Offline contract regressions: phase heartbeats are not output or completion."""
import base64
from types import SimpleNamespace
import pytest
from custom_components.openclaw_voice.client import VoiceClient, VoiceTransportError

JOB = '00000000-0000-4000-8000-000000000001'
HANDLE = '00000000-0000-4000-8000-000000000002'

async def empty():
    if False:
        yield

class Client(VoiceClient):
    def __init__(self, streams, *, status=None):
        super().__init__(SimpleNamespace(closed=False), 'http://fixture.invalid', 'x' * 32, 'r1')
        self.streams = iter(streams)
        self.status_reply = status
        self.calls, self.cancelled, self.status_calls = [], [], []
    async def wire_events(self, path, request_id, **kwargs):
        if self.status_reply is not None:
            self.status_reply.setdefault('request_id', request_id)
        self.calls.append((path, kwargs))
        for event in next(self.streams):
            if isinstance(event, Exception):
                raise event
            yield event
    async def job_status(self, job):
        self.status_calls.append(job)
        return self.status_reply
    async def cancel_job(self, job):
        self.cancelled.append(job)

def frames(*events, start=1):
    return [dict(job_id=JOB, sequence=i, **event) for i, event in enumerate(events, start)]

def phase(value):
    return {'type': 'phase', 'phase': value}

async def consume(client, route):
    if route == 'transcribe':
        return await client.transcribe(empty(), 'en')
    if route == 'speech':
        return [e async for e in client.speech(empty(), 'en')]
    return [e async for e in client.turn(HANDLE, 'fixture')]

def completion(route):
    if route == 'transcribe':
        return [{'type': 'transcript', 'text': 'hello', 'final': True}, {'type': 'done'}]
    if route == 'speech':
        return [{'type': 'done', 'segments': 0, 'audio_bytes': 0}]
    return [{'type': 'text_delta', 'message_id': 0, 'text': 'hello'}, {'type': 'done'}]

@pytest.mark.asyncio
@pytest.mark.parametrize('route', ['turn', 'transcribe', 'speech'])
async def test_heartbeats_are_nonterminal_and_not_output(route):
    events = completion(route)
    client = Client([frames(phase('running'), phase('keepalive'), events[0], phase('keepalive'), *events[1:])])
    result = await consume(client, route)
    if route == 'transcribe':
        assert result == {'text': 'hello', 'no_speech': False}
    else:
        assert [e['type'] for e in result] == [e['type'] for e in events]
        assert result[0]['sequence'] == 3
        if len(result) > 1:
            assert result[1]['sequence'] == 5
    assert not client.cancelled

@pytest.mark.asyncio
@pytest.mark.parametrize('route', ['turn', 'transcribe', 'speech'])
async def test_unknown_phase_still_rejects(route):
    client = Client([frames(phase('future_unknown'), *completion(route))])
    with pytest.raises(VoiceTransportError):
        await consume(client, route)

@pytest.mark.asyncio
@pytest.mark.parametrize("initial_phases", [[phase("running")], [phase("running"), phase("keepalive")], [phase("keepalive")]])
async def test_replay_heartbeat_preserves_cursor_and_never_redispatches(initial_phases):
    client = Client([frames(*initial_phases) + [VoiceTransportError('stream_interrupted', JOB)], frames(phase('keepalive'), *completion('turn'), start=len(initial_phases) + 1)])
    result = await consume(client, 'turn')
    assert [e['type'] for e in result] == ['text_delta', 'done']
    assert [p for p, _ in client.calls] == ['/turns', f'/jobs/{JOB}/events?after={len(initial_phases)}']
    assert client.calls[1][1]['after'] == len(initial_phases)
    assert not client.cancelled


@pytest.mark.asyncio
async def test_keepalive_only_eof_fails_with_job_id_and_cancels():
    client = Client([frames(phase('keepalive'))])
    with pytest.raises(VoiceTransportError) as err:
        await consume(client, 'turn')
    assert err.value.code == 'stream_interrupted'
    assert err.value.job_id == JOB
    assert client.cancelled == [JOB]


@pytest.mark.asyncio
async def test_replay_drop_after_keepalive_uses_bounded_status_recovery_without_redispatch():
    client = Client(
        [
            frames(phase('running'), phase('keepalive')) + [VoiceTransportError('stream_interrupted', JOB)],
            frames(phase('keepalive'), start=3) + [VoiceTransportError('stream_interrupted', JOB)],
        ],
        status={'job_id': JOB, 'profile_revision': 'r1', 'kind': 'turn', 'status': 'running'},
    )
    with pytest.raises(VoiceTransportError) as err:
        await consume(client, 'turn')
    assert err.value.code == 'backend_job_pending'
    assert err.value.job_id == JOB
    assert [p for p, _ in client.calls] == ['/turns', f'/jobs/{JOB}/events?after=2']
    assert client.status_calls == [JOB]
    assert client.cancelled == [JOB]


@pytest.mark.asyncio
async def test_speech_keepalive_mid_segment_preserves_audio_framing():
    chunk = base64.b64encode(b'audio').decode()
    client = Client([
        frames(
            phase('running'),
            {'type': 'audio_start', 'segment': 0, 'mode': 'buffered', 'extension': 'wav'},
            phase('keepalive'),
            {'type': 'audio_chunk', 'segment': 0, 'audio': chunk},
            phase('keepalive'),
            {'type': 'audio_end', 'segment': 0},
            {'type': 'done', 'segments': 1, 'audio_bytes': 5},
        )
    ])
    result = await consume(client, 'speech')
    assert [e['type'] for e in result] == ['audio_start', 'audio_chunk', 'audio_end', 'done']
    assert result[1]['audio'] == b'audio'
    assert not client.cancelled
