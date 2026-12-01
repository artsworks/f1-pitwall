from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import threading
import time
import wave
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from pitwall.audio.dispatcher import Dispatcher
from pitwall.audio.omnivoice_tts import (
    OmniVoiceError,
    OmniVoiceRenderer,
    _record_render,
    fetch_model_id,
    make_omnivoice_speaker,
    make_omnivoice_synth,
    omnivoice_cache_key,
    render_stats_summary,
)
from pitwall.audio.piper_tts import to_wav
from pitwall.audio.speaker import STARTUP_LINES, STARTUP_PRIORITY, wire_speaker
from pitwall.audio.wav_speaker import (
    NullPlayer,
    WavSpeaker,
    default_player,
    pad_speech,
    prepare_speech_text,
)
from pitwall.clock import VirtualClock
from pitwall.config.models import PolicySettings, Settings, SpeechSettings
from pitwall.server.hub import Hub
from tests.audio_contract import FakePlayer, assert_pitwall_wav, make_call

SMALL_WAV = to_wav(np.zeros(240, dtype=np.float32), 24_000)
PADDED_SMALL_WAV = to_wav(pad_speech(np.zeros(240, dtype=np.float32), 24_000), 24_000)
PIPER_WAV = to_wav(np.zeros(480, dtype=np.float32), 24_000)


@pytest.fixture(autouse=True)
def clear_render_stats() -> None:
    import pitwall.audio.omnivoice_tts as omnivoice_module

    with omnivoice_module._stats_lock:
        omnivoice_module._render_times.clear()
        omnivoice_module._render_counts.clear()


@dataclass
class FakeServerState:
    requests: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    speech_status: int = 200
    speech_delay_s: float = 0.0
    lock: threading.Lock = field(default_factory=threading.Lock)
    in_flight: int = 0
    max_in_flight: int = 0


@pytest.fixture
def fake_server() -> tuple[str, FakeServerState]:
    state = FakeServerState()

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: bytes, content_type: str = "application/json") -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except BrokenPipeError:
                pass

        def do_GET(self) -> None:
            state.requests.append((self.path, {}))
            self._send(200, b'{"object":"list","data":[{"id":"voice-model.gguf"}]}')

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            payload = json.loads(body)
            state.requests.append((self.path, payload))
            if self.path == "/v1/audio/speech":
                with state.lock:
                    state.in_flight += 1
                    state.max_in_flight = max(state.max_in_flight, state.in_flight)
                try:
                    if state.speech_delay_s:
                        time.sleep(state.speech_delay_s)
                    if state.speech_status != 200:
                        self._send(state.speech_status, b'{"error":"synthesis failed"}')
                    else:
                        self._send(200, SMALL_WAV, "audio/wav")
                finally:
                    with state.lock:
                        state.in_flight -= 1
            else:
                self._send(404, b'{"error":"not found"}')

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        yield url, state
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


OLD_PROFILE_FIELDS: dict[str, object] = {
    "omnivoice_voice": "test-voice",
    "omnivoice_seed": 17,
    "omnivoice_language": "French",
    "omnivoice_voice_version": "9",
    "omnivoice_ref_wav": "missing.wav",
    "omnivoice_ref_text": "missing.txt",
}


def _settings(url: str, tmp_path: Path, **updates: object) -> SpeechSettings:
    values: dict[str, object] = {
        "engine": "omnivoice",
        "omnivoice_url": url,
        "omnivoice_timeout_s": 1.0,
        "voices_dir": str(tmp_path / "voices"),
        "radio_click": False,
    }
    values.update(updates)
    return SpeechSettings(**values)


def _wait_for(predicate, timeout_s: float = 2.0) -> None:  # type: ignore[no-untyped-def]
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("condition was not met")


@pytest.mark.parametrize("deprecated", [{}, OLD_PROFILE_FIELDS])
def test_synth_posts_text_only_and_returns_wav(
    fake_server, tmp_path: Path, deprecated: dict[str, object], caplog
) -> None:  # type: ignore[no-untyped-def]
    url, state = fake_server
    settings = _settings(url, tmp_path, **deprecated)
    caplog.set_level(logging.DEBUG, logger="pitwall.audio.omnivoice_tts")

    from pitwall.audio.wav_speaker import SPEECH_LEAD_PAD_S, SPEECH_TRAIL_PAD_S

    wav, seconds = make_omnivoice_synth(settings)("Box this lap.")

    assert seconds == pytest.approx(0.01 + SPEECH_LEAD_PAD_S + SPEECH_TRAIL_PAD_S)
    with wave.open(io.BytesIO(wav), "rb") as reader:
        assert reader.getnframes() / reader.getframerate() == pytest.approx(seconds)
    assert any(
        "omnivoice render" in record.getMessage()
        and "(sync," in record.getMessage()
        and "timeout=1.0s" in record.getMessage()
        for record in caplog.records
    )
    assert state.requests == [
        ("/v1/audio/speech", {"input": "Box this lap.", "response_format": "wav"})
    ]


def test_background_synth_logs_background_mode_and_timeout(
    fake_server, tmp_path: Path, caplog
) -> None:  # type: ignore[no-untyped-def]
    url, _ = fake_server
    settings = _settings(url, tmp_path)
    caplog.set_level(logging.DEBUG, logger="pitwall.audio.omnivoice_tts")

    OmniVoiceRenderer(settings, "voice-model.gguf", None).render(
        "Box this lap.", 2, background=True
    )

    assert any(
        "(background," in record.getMessage() and "timeout=120.0s" in record.getMessage()
        for record in caplog.records
    )


def test_synth_prepends_radio_click(fake_server, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    url, _ = fake_server
    wav, seconds = make_omnivoice_synth(_settings(url, tmp_path, radio_click=True))("Box this lap.")

    with wave.open(io.BytesIO(wav), "rb") as reader:
        assert reader.getframerate() == 24_000
        assert seconds == pytest.approx(reader.getnframes() / reader.getframerate())
        assert seconds > 0.01


@pytest.mark.parametrize("failure", ["status", "timeout"])
def test_synth_wraps_server_failure_and_timeout(
    fake_server, tmp_path: Path, failure: str, caplog
) -> None:  # type: ignore[no-untyped-def]
    url, state = fake_server
    timeout_s = 1.0
    if failure == "status":
        state.speech_status = 500
    else:
        state.speech_delay_s = 0.5
        timeout_s = 0.2

    caplog.set_level(logging.WARNING, logger="pitwall.audio.omnivoice_tts")
    with pytest.raises(OmniVoiceError) as error:
        make_omnivoice_synth(_settings(url, tmp_path), timeout_s=timeout_s)("test")
    assert any("omnivoice render failed after" in record.getMessage() for record in caplog.records)
    assert render_stats_summary("sync") is None
    if failure == "status":
        assert "synthesis failed" in str(error.value)


def test_render_stats_summary_logs_every_tenth_success(caplog) -> None:  # type: ignore[no-untyped-def]
    caplog.set_level(logging.INFO, logger="pitwall.audio.omnivoice_tts")

    for elapsed in range(1, 10):
        _record_render("sync", float(elapsed))
    assert not any(
        "omnivoice render stats (sync)" in record.getMessage() for record in caplog.records
    )

    _record_render("sync", 10.0)

    stats_lines = [
        record.getMessage()
        for record in caplog.records
        if "omnivoice render stats (sync)" in record.getMessage()
    ]
    assert len(stats_lines) == 1
    assert render_stats_summary("sync") == (
        "omnivoice render stats (sync) n=10 min=1.00s p50=5.50s p95=9.55s max=10.00s"
    )


def test_fetch_model_id_reads_first_model(fake_server, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    url, _ = fake_server
    assert fetch_model_id(_settings(url, tmp_path)) == "voice-model.gguf"


def test_make_omnivoice_speaker_has_no_fallback_without_piper(
    fake_server, tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.omnivoice_tts as omnivoice_module

    url, _ = fake_server
    monkeypatch.setattr(
        omnivoice_module,
        "make_piper_tone_synths",
        lambda settings: (_ for _ in ()).throw(FileNotFoundError("no Piper model")),
    )
    speaker = make_omnivoice_speaker(_settings(url, tmp_path), FakePlayer())
    try:
        assert isinstance(speaker, WavSpeaker)
        assert speaker._renderer.fallback_tones is None
        assert speaker._fallback is None
        if __import__("sys").platform != "win32":
            assert isinstance(default_player(), NullPlayer)
    finally:
        speaker.close()


def test_omnivoice_failure_without_piper_drops_through_hub(
    fake_server, tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.omnivoice_tts as omnivoice_module

    url, state = fake_server
    state.speech_status = 500
    monkeypatch.setattr(
        omnivoice_module,
        "make_piper_tone_synths",
        lambda settings: (_ for _ in ()).throw(FileNotFoundError("no Piper model")),
    )
    speaker = make_omnivoice_speaker(_settings(url, tmp_path, omnivoice_wait_s=0.1), FakePlayer())
    hub = Hub()
    hub.audio_clients.add(object())
    dispatcher = Dispatcher(PolicySettings(), VirtualClock(), sinks=[speaker])
    wire_speaker(speaker, hub, dispatcher)
    call = make_call("omnivoice-dropped", text="Box this lap.")
    try:
        hub.speak(call)
        speaker.speak(call)
        _wait_for(
            lambda: (
                call.id in dispatcher._dropped
                and any(
                    frame["type"] == "cancel" and frame["payload"]["id"] == call.id
                    for frame in hub.outbox
                )
            )
        )

        assert list(dispatcher._dropped) == [call.id]
        assert {row["id"]: row["audio"] for row in hub.recent_calls}[call.id] == "dropped"
        assert not any(
            frame["type"] in {"spoken", "audio"} and frame["payload"].get("id") == call.id
            for frame in hub.outbox
        )
    finally:
        speaker.close()


def test_make_omnivoice_speaker_uses_piper_provisional_audio(
    fake_server, tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.omnivoice_tts as omnivoice_module

    url, state = fake_server
    tones = {priority: lambda _text: (PIPER_WAV, 0.02) for priority in (1, 2, 3)}
    monkeypatch.setattr(omnivoice_module, "make_piper_tone_synths", lambda settings: tones)
    player = FakePlayer()
    speaker = make_omnivoice_speaker(_settings(url, tmp_path, **OLD_PROFILE_FIELDS), player)
    try:
        assert state.requests == [("/v1/models", {})]
        assert speaker._fallback is None
        assert speaker._renderer.provisional("test", 2) == (PIPER_WAV, 0.02)
        speaker.speak(make_call("cold", text="Box this lap."))
        _wait_for(lambda: bool(player.played))
        assert player.played == [PADDED_SMALL_WAV]
        assert [path for path, _ in state.requests] == ["/v1/models", "/v1/audio/speech"]
    finally:
        speaker.close()


@pytest.mark.parametrize(
    ("updates", "wait_s", "cached"),
    [
        ({"speech_delay_s": 0.5}, 0.2, True),
        ({"speech_status": 500}, 1.0, False),
        ({}, 0.0, True),
    ],
    ids=["slow", "error", "wait-disabled"],
)
def test_omnivoice_speaker_plays_piper_when_wait_fails(
    fake_server, tmp_path: Path, monkeypatch, updates: dict[str, Any], wait_s: float, cached: bool
) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.omnivoice_tts as omnivoice_module

    url, state = fake_server
    for name, value in updates.items():
        setattr(state, name, value)
    tones = {priority: lambda _text: (PIPER_WAV, 0.02) for priority in (1, 2, 3)}
    monkeypatch.setattr(omnivoice_module, "make_piper_tone_synths", lambda settings: tones)
    player = FakePlayer()
    speaker = make_omnivoice_speaker(_settings(url, tmp_path, omnivoice_wait_s=wait_s), player)
    phrases = tmp_path / "voices" / ".phrases"
    try:
        speaker.speak(make_call("cold", text="Box this lap."))
        _wait_for(lambda: bool(player.played))
        assert player.played == [PIPER_WAV]
        _wait_for(lambda: not speaker._pending)
        cache = list(phrases.glob("*.wav")) if phrases.is_dir() else []
        assert [path.read_bytes() for path in cache] == ([PADDED_SMALL_WAV] if cached else [])
        if wait_s == 0:
            speech = [path for path, _ in state.requests if path == "/v1/audio/speech"]
            assert speech == ["/v1/audio/speech"]
    finally:
        speaker.close()


def test_omnivoice_render_timeout_plays_piper_before_slow_server(
    fake_server, tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.omnivoice_tts as omnivoice_module

    url, state = fake_server
    state.speech_delay_s = 0.5
    tones = {priority: lambda _text: (PIPER_WAV, 0.02) for priority in (1, 2, 3)}
    monkeypatch.setattr(omnivoice_module, "make_piper_tone_synths", lambda settings: tones)
    player = FakePlayer()
    speaker = make_omnivoice_speaker(
        _settings(url, tmp_path, omnivoice_wait_s=5, render_timeout_s=0.1), player
    )
    try:
        started = time.monotonic()
        speaker.speak(make_call("cold", text="Box this lap."))
        _wait_for(lambda: bool(player.played))
        assert time.monotonic() - started < 0.4
        assert player.played == [PIPER_WAV]
        assert speaker.health()["render_timeouts"] == 1
    finally:
        speaker.close()


def test_omnivoice_zero_wait_is_a_skip_not_a_failure(
    fake_server, tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.omnivoice_tts as omnivoice_module

    url, state = fake_server
    tones = {priority: lambda _text: (PIPER_WAV, 0.02) for priority in (1, 2, 3)}
    monkeypatch.setattr(omnivoice_module, "make_piper_tone_synths", lambda settings: tones)
    player = FakePlayer()
    speaker = make_omnivoice_speaker(_settings(url, tmp_path, omnivoice_wait_s=0), player)
    try:
        for index in range(4):
            speaker.speak(make_call(f"cold-{index}", text=f"line {index}"))
        _wait_for(lambda: len(player.played) == 4)
        _wait_for(lambda: not speaker._pending)
        health = speaker.health()
        assert player.played == [PIPER_WAV] * 4
        assert health["provisional_plays"] == 4
        assert health["render_failures"] == 0
        assert health["last_error"] is None
        assert health["breaker_open"] is False
        speech = [
            payload["input"] for path, payload in state.requests if path == "/v1/audio/speech"
        ]
        assert sorted(speech) == sorted(f"line {index}." for index in range(4))
    finally:
        speaker.close()


def test_omnivoice_speaker_streams_contract_wav(fake_server, tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.omnivoice_tts as omnivoice_module

    url, _ = fake_server
    tones = {priority: lambda _text: (PIPER_WAV, 0.02) for priority in (1, 2, 3)}
    monkeypatch.setattr(omnivoice_module, "make_piper_tone_synths", lambda settings: tones)
    speaker = make_omnivoice_speaker(_settings(url, tmp_path), FakePlayer())
    events: list[str] = []
    streamed: list[bytes] = []
    speaker.on_audio = lambda _call_id, _priority, wav: (
        assert_pitwall_wav(wav),
        streamed.append(wav),
        events.append("audio"),
    )
    speaker.on_spoken = lambda _call_id, _time: events.append("spoken")
    try:
        speaker.speak(make_call("omnivoice-contract", text="Box this lap."))
        _wait_for(lambda: events.count("spoken") == 1)
        assert events == ["audio", "spoken"]
        assert streamed == [PADDED_SMALL_WAV]
    finally:
        speaker.close()


def test_omnivoice_warm_renders_phrases_in_parallel(fake_server, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    url, state = fake_server
    state.speech_delay_s = 0.2
    settings = _settings(url, tmp_path, warm_workers=4)
    speaker = make_omnivoice_speaker(settings, FakePlayer())
    try:
        phrases = [(f"line {i}", 2) for i in range(6)]
        assert speaker.warm(phrases) == 6
        assert state.max_in_flight >= 2
        speech = [path for path, _ in state.requests if path == "/v1/audio/speech"]
        assert len(speech) == 6
        cache = list((tmp_path / "voices" / ".phrases").glob("*.wav"))
        assert len(cache) == 6
        summary = render_stats_summary("background")
        assert summary is not None and "n=6" in summary
    finally:
        speaker.close()


def test_omnivoice_default_warm_workers_capped_at_four(
    fake_server, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url, _state = fake_server
    monkeypatch.setattr(os, "cpu_count", lambda: 16)
    settings = _settings(url, tmp_path)
    renderer = OmniVoiceRenderer(settings, "model.gguf", fallback_tones=None)
    assert renderer.warm_workers == 4


def test_voice_warm_prints_progress_to_stderr(
    fake_server, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:  # type: ignore[no-untyped-def]
    url, _state = fake_server
    profile = tmp_path / "profile.yaml"
    profile.write_text(
        json.dumps(
            {
                "persistence": {"enabled": False},
                "speech": {
                    "engine": "omnivoice",
                    "omnivoice_url": url,
                    "omnivoice_timeout_s": 1.0,
                    "voices_dir": str(tmp_path / "voices"),
                    "radio_click": False,
                    "warm_phrases": 6,
                    "warm_workers": 2,
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("PITWALL_PROFILE", str(profile))
    monkeypatch.chdir(tmp_path)

    import re

    from pitwall.cli import main

    assert main(["voice", "warm", "--engine", "omnivoice"]) == 0
    captured = capsys.readouterr()
    assert "voice warm: loading omnivoice" in captured.err
    assert "already cached, rendering" in captured.err
    assert re.search(r"voice warm: (\d+)/\1 rendered", captured.err)


def test_omnivoice_cache_key_tracks_client_inputs_only() -> None:
    settings = SpeechSettings(radio_click=True)
    baseline = omnivoice_cache_key(settings, "model.gguf")

    assert omnivoice_cache_key(settings, "model.gguf") == baseline
    assert omnivoice_cache_key(settings, "other-model.gguf") != baseline
    changed = settings.model_copy(update={"radio_click": False})
    assert omnivoice_cache_key(changed, "model.gguf") != baseline


def test_old_profile_omnivoice_fields_are_ignored(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from pitwall.config.loader import ConfigStore

    profile = tmp_path / "profile.yaml"
    profile.write_text(json.dumps({"speech": OLD_PROFILE_FIELDS}), encoding="utf-8")
    monkeypatch.setenv("PITWALL_PROFILE", str(profile))

    speech = ConfigStore().current().speech

    assert not any(hasattr(speech, name) for name in OLD_PROFILE_FIELDS)


def test_voice_warm_auto_uses_configured_engine_and_explicit_engine(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.speaker as speaker_module
    import pitwall.cli.voice as voice_module
    from pitwall.audio.speaker import EngineSpec
    from pitwall.cli import main

    class FakeSpeaker:
        name = "fake"

        def __init__(self) -> None:
            self.closed = False
            self.phrases: list[tuple[str, int]] = []

        def warm(self, phrases: list[tuple[str, int]], *, progress=None) -> int:
            self.phrases = phrases
            return len(phrases)

        def close(self) -> None:
            self.closed = True

    settings = SpeechSettings(engine="omnivoice")
    config = Settings(
        speech=settings,
        menu={"items": [{"id": "race-pace", "label": "Race pace"}]},
    )
    store = SimpleNamespace(current=lambda: config)
    monkeypatch.setattr(voice_module, "ConfigStore", lambda: store)
    seen: list[str] = []
    speakers: list[FakeSpeaker] = []

    def make_factory(engine: str):
        def factory(_speech: SpeechSettings) -> FakeSpeaker:
            seen.append(engine)
            speaker = FakeSpeaker()
            speakers.append(speaker)
            return speaker

        return factory

    monkeypatch.setattr(
        speaker_module,
        "ENGINES",
        {
            "omnivoice": EngineSpec("omnivoice", make_factory("omnivoice"), "piper"),
            "piper": EngineSpec("piper", make_factory("piper"), None),
        },
    )
    assert main(["voice", "warm"]) == 0
    assert main(["voice", "warm", "--engine", "piper"]) == 0
    assert seen == ["omnivoice", "piper"]
    assert all(speaker.closed for speaker in speakers)
    assert speakers[0].phrases[:2] == [(text, STARTUP_PRIORITY) for _, text in STARTUP_LINES]
    assert ("Copy.", 1) in speakers[0].phrases
    assert ("Race pace", 1) in speakers[0].phrases
    assert "cached " in capsys.readouterr().out


def test_voice_warm_rejects_non_warmable_engine(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    import pitwall.cli.voice as voice_module
    from pitwall.cli import main

    settings = SpeechSettings(engine="null")
    config = Settings(speech=settings)
    store = SimpleNamespace(current=lambda: config)
    monkeypatch.setattr(voice_module, "ConfigStore", lambda: store)

    assert main(["voice", "warm"]) == 1
    assert "does not support phrase warming" in capsys.readouterr().out


def test_voice_warm_reports_unknown_configured_engine(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    import pitwall.cli.voice as voice_module
    from pitwall.cli import main

    settings = SpeechSettings(engine="unknown")
    config = Settings(speech=settings)
    store = SimpleNamespace(current=lambda: config)
    monkeypatch.setattr(voice_module, "ConfigStore", lambda: store)

    assert main(["voice", "warm"]) == 1
    assert capsys.readouterr().out.strip() == "unknown speech engine: unknown"


def test_voice_warm_unreachable_omnivoice_does_not_warm_piper(
    monkeypatch, tmp_path: Path, capsys
) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.speaker as speaker_module
    import pitwall.cli.voice as voice_module
    from pitwall.audio.speaker import EngineSpec
    from pitwall.cli import main

    cache_dir = tmp_path / "voices" / ".phrases"
    piper_created: list[bool] = []

    class FakePiperSpeaker:
        name = "piper"

        def warm(self, phrases: list[tuple[str, int]], *, progress=None) -> int:
            cache_dir.mkdir(parents=True)
            (cache_dir / "cached.wav").write_bytes(b"wav")
            return len(phrases)

        def close(self) -> None:
            pass

    def make_piper(_speech: SpeechSettings) -> FakePiperSpeaker:
        piper_created.append(True)
        return FakePiperSpeaker()

    piper_spec = speaker_module.ENGINES["piper"]
    monkeypatch.setitem(
        speaker_module.ENGINES,
        "piper",
        EngineSpec("piper", make_piper, piper_spec.fallback),
    )
    settings = SpeechSettings(
        engine="auto",
        omnivoice_url="http://127.0.0.1:1",
        omnivoice_timeout_s=0.2,
        voices_dir=str(tmp_path / "voices"),
    )
    config = Settings(speech=settings)
    store = SimpleNamespace(current=lambda: config)
    monkeypatch.setattr(voice_module, "ConfigStore", lambda: store)

    assert main(["voice", "warm", "--engine", "omnivoice"]) == 1
    assert "omnivoice unavailable:" in capsys.readouterr().out
    assert piper_created == []
    assert not cache_dir.exists()


def test_voice_warm_auto_resolves_null_and_piper(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.speaker as speaker_module
    import pitwall.cli.voice as voice_module
    from pitwall.audio.speaker import EngineSpec
    from pitwall.cli import main

    settings = SpeechSettings(engine="auto")
    config = Settings(speech=settings)
    monkeypatch.setattr(
        voice_module, "ConfigStore", lambda: SimpleNamespace(current=lambda: config)
    )
    monkeypatch.setattr(speaker_module, "auto_engine", lambda _speech: "null")

    assert main(["voice", "warm"]) == 1
    assert "does not support phrase warming" in capsys.readouterr().out

    warmed: list[list[tuple[str, int]]] = []

    class FakeSpeaker:
        name = "piper"

        def warm(self, phrases: list[tuple[str, int]], *, progress=None) -> int:
            warmed.append(phrases)
            return len(phrases)

        def close(self) -> None:
            pass

    monkeypatch.setattr(speaker_module, "auto_engine", lambda _speech: "piper")
    monkeypatch.setitem(
        speaker_module.ENGINES,
        "piper",
        EngineSpec("piper", lambda _speech: FakeSpeaker(), None),
    )
    assert main(["voice", "warm"]) == 0
    assert len(warmed) == 1
    assert "cached " in capsys.readouterr().out


@pytest.mark.parametrize(
    ("text", "templates", "expected"),
    [
        ("P5. Good start", ["P{position}. Good start"], True),
        # Name slots stay volatile with the default driver-less vocab.
        (
            "Rival ahead, 1.2",
            ["{rival_ahead_name} ahead, {gap_ahead_s:.1f}"],
            False,
        ),
        ("Gap ahead 1.5", ["Gap ahead {gap_ahead_s:.1f}"], True),
        ("Gap ahead 2.3", ["Gap ahead {gap_ahead_s:.1f}"], False),
        (
            "Battery 40. Keep harvesting",
            ["Battery {ers_store_pct:.0f}. Keep harvesting"],
            True,
        ),
        (
            "Battery 47. Keep harvesting",
            ["Battery {ers_store_pct:.0f}. Keep harvesting"],
            False,
        ),
        ("Box, Battery's 47", ["Box, {run_plan_why}"], False),
        ("Box, No fuel for another lap", ["Box, {run_plan_why}"], True),
        ("He's three tenths faster", ["He's {battle_pace_behind}"], True),
        ("5 second penalty", ["{penalty_s} second penalty"], True),
        ("Radio check", ["Radio check"], True),
        ("Unknown line", ["Box {plan_spoken}"], True),
        (
            "Box Plan B",
            ["{rival_ahead_name} {gap_ahead_s:.1f}", "Box {plan_spoken}"],
            False,
        ),
        ("Line {x}", [], False),
    ],
)
def test_reusable_filters_volatile_slots(text: str, templates: list[str], expected: bool) -> None:
    from pitwall.cli.voice import _reusable

    assert _reusable(text, templates) is expected


def test_reusable_uses_vocab_domains() -> None:
    from pitwall.cli.voice import _reusable
    from pitwall.rules.spoken import make_vocab

    vocab = make_vocab(
        drivers=("VERSTAPPEN", "NORRIS"),
        thresholds={"track_limits_flag_warnings": 3},
    )
    gap = ["{rival_ahead_name} ahead, {gap_ahead_s:.1f}"]
    assert _reusable("VERSTAPPEN ahead, 1.2", gap, vocab)
    assert _reusable("VERSTAPPEN ahead, 1.5", gap, vocab)
    assert not _reusable("VERSTAPPEN ahead, 2.3", gap, vocab)
    assert not _reusable("CUSTOM ahead, 1.5", gap, vocab)
    assert not _reusable("VERSTAPPEN ahead, 1.5", gap)
    limits = [
        "{track_warning_count:.0f} for track limits. "
        "Black-and-white warning at {th.track_limits_flag_warnings:.0f}"
    ]
    assert _reusable("2 for track limits. Black-and-white warning at 3", limits, vocab)
    assert not _reusable("2 for track limits. Black-and-white warning at 4", limits, vocab)
    assert not _reusable("2 for track limits. Black-and-white warning at 3", limits)
    pace = ["You're {pace_delta} faster than them"]
    assert _reusable("You're three tenths faster than them", pace, vocab)
    assert not _reusable("You're way faster than them", pace, vocab)


def test_print_warm_stats_reports_skips(capsys: pytest.CaptureFixture[str]) -> None:
    from pitwall.audio.piper_tts import common_phrases
    from pitwall.cli.voice import _print_warm_stats

    stats: dict[str, object] = {}
    common_phrases(10, stats=stats)
    _print_warm_stats(stats)
    out = capsys.readouterr().out
    assert "templates expanded" in out
    assert "candidate phrases" in out
    assert "finish_details" in out


def test_voice_say_uses_configured_engine_and_accepts_omnivoice(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.speaker as speaker_module
    import pitwall.cli.voice as voice_module
    from pitwall.audio.speaker import NullSpeaker
    from pitwall.cli import main

    settings = SpeechSettings(engine="omnivoice")
    store = SimpleNamespace(current=lambda: SimpleNamespace(speech=settings))
    monkeypatch.setattr(voice_module, "ConfigStore", lambda: store)
    seen: list[SpeechSettings] = []

    def make_speaker(speech: SpeechSettings) -> NullSpeaker:
        seen.append(speech)
        return NullSpeaker()

    monkeypatch.setattr(speaker_module, "make_speaker", make_speaker)
    assert main(["voice", "say"]) == 0
    assert seen[-1].engine == "omnivoice"
    assert "engine=omnivoice" in capsys.readouterr().out
    assert main(["voice", "say", "--engine", "omnivoice", "test"]) == 0
    assert seen[-1].engine == "omnivoice"


@pytest.mark.replay
def test_voice_warm_replays_deduplicated_calls_against_omnivoice(
    fake_server, tmp_path: Path, monkeypatch, capsys
) -> None:  # type: ignore[no-untyped-def]
    from pitwall.clock import VirtualClock
    from pitwall.engine import build_engine, run_replay

    url, state = fake_server
    wav_path = tmp_path / "reference.wav"
    text_path = tmp_path / "reference.txt"
    wav_path.write_bytes(SMALL_WAV)
    text_path.write_text("reference words", encoding="utf-8")
    recording_dir = tmp_path / "recordings"
    recording_dir.mkdir()
    profile = tmp_path / "profile.yaml"
    profile.write_text(
        json.dumps(
            {
                "persistence": {"enabled": False},
                "recording": {"directory": str(recording_dir)},
                "speech": {
                    "engine": "omnivoice",
                    "omnivoice_url": url,
                    "omnivoice_voice": "test-voice",
                    "omnivoice_ref_wav": str(wav_path),
                    "omnivoice_ref_text": str(text_path),
                    "omnivoice_timeout_s": 1.0,
                    "voices_dir": str(tmp_path / "voices"),
                    "radio_click": False,
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("PITWALL_PROFILE", str(profile))
    monkeypatch.chdir(tmp_path)

    from .race_synth import RaceSpec, race_stream
    from .synth import write_packet_stream

    recording = write_packet_stream(recording_dir / "race.f1bin", race_stream(RaceSpec(laps=8)))
    expected_engine = build_engine(
        clock=VirtualClock(),
        sinks=[],
        decision_log_path=tmp_path / "expected.jsonl",
    )
    try:
        _, calls = asyncio.run(run_replay(recording, expected_engine, None))
    finally:
        expected_engine.dispatcher.log.close()
    from pitwall.cli.voice import _reusable
    from pitwall.config.loader import ConfigStore
    from pitwall.rules.spoken import make_vocab

    settings = ConfigStore().current()
    vocab = make_vocab(drivers=settings.speech.warm_drivers, thresholds=settings.thresholds)
    rule_engine = expected_engine.rule_engine
    templates: dict[str, list[str]] = {}
    if rule_engine is not None:
        for rule in rule_engine.rules:
            definition = rule.defn
            templates[definition.id] = [
                *definition.say_pool(),
                *(text for escalation in definition.escalate for text in escalation.say),
                *(text for severity in definition.severity for text in severity.say),
                *definition.say_many,
            ]
    reusable_calls = [
        call for call in calls if _reusable(call.text, templates.get(call.rule_id, ()), vocab)
    ]
    dropped_calls = {
        (call.rule_id, call.text)
        for call in calls
        if not _reusable(call.text, templates.get(call.rule_id, ()), vocab)
    }
    dropped_texts = {text for _, text in dropped_calls}
    startup = [(text, STARTUP_PRIORITY) for _, text in STARTUP_LINES]
    expected_phrases = list(
        dict.fromkeys(
            [
                *startup,
                *sorted(
                    {(call.text, call.priority) for call in reusable_calls},
                    key=lambda phrase: (phrase[1], phrase[0]),
                ),
            ]
        )
    )
    expected_texts = list(dict.fromkeys(text for text, _ in expected_phrases))
    assert expected_phrases

    import pitwall.audio.omnivoice_tts as omnivoice_module
    from pitwall.cli import main

    monkeypatch.setattr(
        omnivoice_module,
        "make_piper_tone_synths",
        lambda settings: (_ for _ in ()).throw(FileNotFoundError("no Piper model")),
    )
    assert main(["voice", "warm", "--engine", "omnivoice", "--replay", str(recording)]) == 0
    speech = [payload["input"] for path, payload in state.requests if path == "/v1/audio/speech"]

    assert sorted(speech) == sorted(prepare_speech_text(t) for t in expected_texts)
    assert not (recording_dir / "decisions.jsonl").exists()
    assert not (tmp_path / "pitwall.sqlite").exists()
    output = capsys.readouterr().out
    assert f"cached {len(expected_texts)} phrases" in output
    assert "omnivoice render stats (background) n=" in output
    if dropped_texts:
        assert (
            f"voice warm: skipped {len(dropped_texts)} lines with names or measured values"
            in output
        )
        assert dropped_texts.isdisjoint(speech)


def test_startup_prerender_uses_omnivoice_audio_without_piper(
    fake_server, tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    import pitwall.audio.omnivoice_tts as omnivoice_module
    from pitwall.cli.serve import _speak_startup

    url, state = fake_server
    piper_calls: list[str] = []

    def piper_tone(text: str) -> tuple[bytes, float]:
        piper_calls.append(text)
        return PIPER_WAV, 0.02

    monkeypatch.setattr(
        omnivoice_module,
        "make_piper_tone_synths",
        lambda _settings: {1: piper_tone, 2: piper_tone, 3: piper_tone},
    )
    player = FakePlayer()
    speaker = make_omnivoice_speaker(
        _settings(url, tmp_path, omnivoice_wait_s=0),
        player,
    )

    thread = _speak_startup(speaker, STARTUP_LINES, time.monotonic, prerender=True)
    assert thread is not None
    assert thread.name == "startup-voice"
    thread.join(timeout=2)
    assert not thread.is_alive()
    _wait_for(lambda: len(player.played) == len(STARTUP_LINES))
    speaker.close()

    speech = [payload["input"] for path, payload in state.requests if path == "/v1/audio/speech"]
    assert sorted(speech) == sorted(text for _, text in STARTUP_LINES)
    assert player.played == [PADDED_SMALL_WAV, PADDED_SMALL_WAV]
    assert all(wav != PIPER_WAV for wav in player.played)
    assert piper_calls == []
