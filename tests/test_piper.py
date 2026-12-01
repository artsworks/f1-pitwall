from __future__ import annotations

import io
import os
import wave
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
import yaml

import pitwall
from pitwall.audio.piper_tts import (
    PiperRenderer,
    common_phrases,
    make_piper_synth,
    radio_blip,
    to_wav,
)
from pitwall.audio.speaker import (
    REJOIN_OPENER,
    STARTUP_LINES,
    STARTUP_PRIORITY,
    NullSpeaker,
    make_speaker,
)
from pitwall.audio.wav_speaker import WarmProcess, WavSpeaker, default_warm_workers
from pitwall.config.models import SpeechSettings
from tests.audio_contract import FakePlayer


def test_prerendered_phrases_survive_restart_and_keep_tone_separate(
    tmp_path: Path,
) -> None:
    rendered: list[str] = []
    wav = to_wav(np.zeros(160), 16_000)

    def synth(text: str) -> tuple[bytes, float]:
        rendered.append(text)
        return wav, 0.01

    renderer = PiperRenderer(
        {1: synth, 2: synth},
        synth,
        "piper-test",
        "configured-voice-tone",
    )
    first = WavSpeaker(renderer, FakePlayer(), cache_dir=tmp_path)
    assert first.warm([("Box this lap", 1), ("Box this lap", 2)]) == 2
    assert rendered == ["Box this lap", "Box this lap"]
    first.close()

    restarted = WavSpeaker(renderer, FakePlayer(), cache_dir=tmp_path)
    assert restarted.render("Box this lap", 1) == (wav, 0.01)
    assert restarted.render("Box this lap", 2) == (wav, 0.01)
    assert len(rendered) == 2
    restarted.close()
    assert all("{" not in text for text, _ in common_phrases())


def test_common_phrases_limit() -> None:
    every = common_phrases(100_000)
    assert common_phrases(2) == [(text, STARTUP_PRIORITY) for _, text in STARTUP_LINES]
    assert (REJOIN_OPENER, STARTUP_PRIORITY) in every
    assert ("About a lap left in the tyres", 3) in every
    assert ("Another hit. Checking the car again", 1) in every
    assert ("Copy. Go get it", 1) in every
    assert ("extra phrase", 1) in common_phrases(100_000, [("extra phrase", 1)])
    assert all("{" not in text for text, _ in every)
    assert len(every) > 150
    assert common_phrases() == every[:150]
    assert len(common_phrases(10)) == 10


def test_common_phrases_keeps_fixed_lines_before_expanded_under_limit() -> None:
    from pitwall.config.loader import ConfigStore
    from pitwall.rules.spoken import make_vocab

    settings = ConfigStore(isolated=True).current()
    vocab = make_vocab(drivers=settings.speech.warm_drivers, thresholds=settings.thresholds)
    warmed = {text for text, _ in common_phrases(4000, vocab=vocab)}
    for phrase in (
        REJOIN_OPENER,
        "Invalid lap. Cool down, recharge, and try again",
        "Leader approaching. Blue flag, let him through",
        "About a lap left in the tyres",
    ):
        assert phrase in warmed


def test_common_phrases_expand_slots_over_domains() -> None:
    from pitwall.rules.spoken import make_vocab

    empty = {text for text, _ in common_phrases(100_000)}
    assert all("{" not in text for text in empty)
    # Name slots have no domain without drivers; with them the enumerable
    # templates expand into per-driver phrases.
    driven = {
        text for text, _ in common_phrases(100_000, vocab=make_vocab(drivers=("VERSTAPPEN",)))
    }
    assert any("VERSTAPPEN" in text for text in driven)


def test_common_phrases_stats_reports_coverage() -> None:
    stats: dict[str, object] = {}
    phrases = common_phrases(1_000, stats=stats)
    assert stats["templates"] == stats["expanded"] + stats["skipped"]
    assert stats["skipped"] == stats["missing_domain"] + stats["over_cap"]
    assert stats["phrases"] > len(phrases)
    assert stats["phrases"] - stats["truncated"] == len(phrases)
    rules = stats["rules"]
    assert rules["plan_sc_box"]["expanded"] >= 1
    slots = stats["slots"]
    assert slots["plan_next_compound"]["allowed"] == slots["plan_next_compound"]["templates"]
    assert slots["finish_details"]["blocked"] == slots["finish_details"]["templates"]


def test_expand_cross_product_and_volatile_slots() -> None:
    from pitwall.rules.spoken import expand, make_vocab

    vocab = make_vocab()
    phrases = expand("{puncture_corner} {lockup_wheel}", 2, vocab)
    assert len(phrases) == 4 * 4
    assert all("{" not in text for text, _ in phrases)
    # Slots without a domain expand to nothing.
    assert expand("{finish_details}", 1, vocab) == []
    assert expand("{pressure_advice_text}", 1, vocab) == []


def test_common_phrases_warm_the_sc_call_lines_for_each_compound() -> None:
    rules = Path(pitwall.__file__).parent / "config" / "defaults" / "rules" / "race_strategy.yaml"
    say = {
        rule["id"]: rule["say"]
        for rule in yaml.safe_load(rules.read_text(encoding="utf-8"))["rules"]
    }
    warmed = {text for text, _ in common_phrases(100_000)}

    for text in say["sc_stay_out"]:
        assert text in warmed
    for word in ("soft", "medium", "hard", "inter", "wet"):
        assert say["plan_sc_box"][0].replace("{plan_next_compound}", word) in warmed
    for extra_variant in say["plan_sc_box"][1:]:
        assert extra_variant.replace("{plan_next_compound}", "medium") not in warmed


def test_common_phrases_prioritizes_rule_counts_and_stays_under_budget() -> None:
    from pitwall.config.loader import ConfigStore
    from pitwall.rules.spoken import make_vocab

    settings = ConfigStore(isolated=True).current()
    vocab = make_vocab(drivers=settings.speech.warm_drivers, thresholds=settings.thresholds)
    default_phrases = common_phrases(settings.speech.warm_phrases, vocab=vocab)
    assert len(default_phrases) <= 1_450
    assert len(default_phrases) < 1_500

    all_phrases = common_phrases(100_000, vocab=vocab)
    assert len(all_phrases) < 3_500
    assert not any(" 0.0 " in f" {text} " or text.startswith("0.0 ") for text, _ in all_phrases)

    # Previously over_cap race-critical templates are now unlocked and expanded.
    all_texts = {text for text, _ in all_phrases}
    assert any(text.startswith("Last lap. VERSTAPPEN, 0.5.") for text in all_texts)
    assert any(text.startswith("Final lap, VERSTAPPEN 0.5 back.") for text in all_texts)
    assert any("on older tyres. He'll fade" in text for text in all_texts)
    assert any(text.startswith("Tyres are in, 80 and 80.") for text in all_texts)

    unranked_idx = next(i for i, (text, _) in enumerate(all_phrases) if "expected pace" in text)
    tight_limit = max(1, unranked_idx - 50)
    assert not any("expected pace" in text for text, _ in common_phrases(tight_limit, vocab=vocab))
    # Give a rare P3 rule a high historical count so it moves ahead of unranked expanded lines.
    ranked = common_phrases(
        tight_limit,
        vocab=vocab,
        rule_counts={"pace_check": 500},
    )
    ranked_texts = {text for text, _ in ranked}
    assert any("expected pace" in text for text in ranked_texts)


def test_to_wav_roundtrip() -> None:
    data = to_wav(np.zeros(2205), 22050)
    with wave.open(io.BytesIO(data)) as reader:
        assert (
            reader.getframerate(),
            reader.getnchannels(),
            reader.getsampwidth(),
            reader.getnframes(),
        ) == (22050, 1, 2, 2205)


def test_radio_blip_shape() -> None:
    sample_rate = 22050
    pip1_samples = int(sample_rate * 0.06)
    pip_gap_samples = int(sample_rate * 0.03)
    pip2_samples = int(sample_rate * 0.07)
    trailing_gap_samples = int(sample_rate * 0.06)
    pip2_start = pip1_samples + pip_gap_samples
    trailing_gap_start = pip2_start + pip2_samples
    blip = radio_blip(sample_rate)

    assert len(blip) == pip1_samples + pip_gap_samples + pip2_samples + trailing_gap_samples
    assert 0.1 < np.abs(blip).max() < 0.2
    assert abs(blip[0]) < 1e-3
    assert abs(blip[pip1_samples - 1]) < 1e-3
    assert abs(blip[pip2_start]) < 1e-3
    assert abs(blip[trailing_gap_start - 1]) < 1e-3
    assert np.all(blip[pip1_samples:pip2_start] == 0)
    assert np.all(blip[trailing_gap_start:] == 0)

    magnitude = np.abs(np.fft.rfft(blip))
    frequencies = np.fft.rfftfreq(len(blip), 1 / sample_rate)
    assert np.sum(magnitude * frequencies) / np.sum(magnitude) < 1000


def test_missing_voice_falls_back(tmp_path: Path) -> None:
    settings = SpeechSettings(engine="piper", voices_dir=str(tmp_path))
    with pytest.raises(FileNotFoundError, match="pitwall voice get"):
        make_piper_synth(settings)
    assert isinstance(make_speaker(settings), NullSpeaker)


def test_speech_disabled_makes_null_speaker() -> None:
    assert isinstance(make_speaker(SpeechSettings(enabled=False, engine="piper")), NullSpeaker)


VOICES = Path.home() / "voices"


@pytest.mark.skipif(not (VOICES / "en_GB-alan-medium.onnx").exists(), reason="no voice")
def test_real_piper_synth_renders_speech() -> None:
    synth = make_piper_synth(SpeechSettings(voices_dir=str(VOICES)))
    wav, seconds = synth("Box this lap.")
    assert 0.5 < seconds < 5.0
    with wave.open(io.BytesIO(wav)) as reader:
        assert reader.getnframes() / reader.getframerate() == pytest.approx(seconds)


def test_piper_renderer_uses_priority_specific_tones() -> None:
    used: list[str] = []

    def tone(name: str) -> Callable[[str], tuple[bytes, float]]:
        def synth(text: str) -> tuple[bytes, float]:
            used.append(name)
            return f"{name}:{text}".encode(), 0.0

        return synth

    tones = {1: tone("urgent"), 2: tone("normal"), 3: tone("calm")}
    renderer = PiperRenderer(tones, tones[2], "piper-test", "test-key")
    assert renderer.render("x", 3)[0] == b"calm:x"
    assert renderer.render("x", 1)[0] == b"urgent:x"
    assert used == ["calm", "urgent"]


def test_piper_renderer_warm_process_attributes() -> None:
    def synth(text: str) -> tuple[bytes, float]:
        return b"wav", 0.0

    renderer = PiperRenderer({2: synth}, synth, "piper-test", "key")
    assert renderer.warm_parallelism is None
    assert renderer.warm_workers == default_warm_workers()
    assert renderer.warm_process is None

    spec = WarmProcess(lambda _settings: None, (), lambda _task: (b"wav", 0.0))
    configured = PiperRenderer(
        {2: synth},
        synth,
        "piper-test",
        "key",
        warm_workers=4,
        warm_process=spec,
    )
    assert configured.warm_parallelism == "process"
    assert configured.warm_workers == 4
    assert configured.warm_process is spec


def test_piper_warm_render_uses_loaded_tones(monkeypatch: pytest.MonkeyPatch) -> None:
    import pitwall.audio.piper_tts as piper_module

    wav = to_wav(np.zeros(160), 16_000)
    tones = {
        1: lambda _text: (wav, 0.01),
        2: lambda _text: (wav, 0.02),
        3: lambda _text: (wav, 0.03),
    }
    monkeypatch.setattr(piper_module, "_WARM_TONES", tones)

    assert piper_module._warm_render(("line", 1)) == (wav, 0.01)
    assert piper_module._warm_render(("line", 3)) == (wav, 0.03)
    assert piper_module._warm_render(("line", 9)) == (wav, 0.02)


def test_default_warm_workers_halves_cores(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(os, "cpu_count", lambda: 16)
    assert default_warm_workers() == 8
    assert default_warm_workers(cap=4) == 4
    monkeypatch.setattr(os, "cpu_count", lambda: 1)
    assert default_warm_workers() == 1
    assert default_warm_workers(cap=4) == 1


def test_piper_warm_init_loads_single_threaded_tones(monkeypatch: pytest.MonkeyPatch) -> None:
    import pitwall.audio.piper_tts as piper_module

    monkeypatch.setattr(piper_module, "_WARM_TONES", None)
    recorded: dict[str, int | None] = {}

    def fake_make(
        settings: SpeechSettings, *, ort_threads: int | None = None
    ) -> dict[int, Callable[[str], tuple[bytes, float]]]:
        recorded["ort_threads"] = ort_threads
        return {2: lambda _text: (b"wav", 0.0)}

    monkeypatch.setattr(piper_module, "make_piper_tone_synths", fake_make)
    piper_module._warm_init(SpeechSettings())
    assert recorded["ort_threads"] == 1
    assert piper_module._WARM_TONES == {2: piper_module._WARM_TONES[2]}


def test_fired_rule_counts_reads_only_fired_and_handles_missing_or_corrupt(tmp_path: Path) -> None:
    import sqlite3

    from pitwall.cli.voice import _fired_rule_counts

    assert _fired_rule_counts(tmp_path / "missing.sqlite") == {}

    db_path = tmp_path / "calls.sqlite"
    with sqlite3.connect(db_path) as con:
        con.execute("CREATE TABLE calls (rule_id TEXT, outcome TEXT)")
        con.executemany(
            "INSERT INTO calls (rule_id, outcome) VALUES (?, ?)",
            [
                ("pace_check", "fired"),
                ("pace_check", "fired"),
                ("pace_check", "suppressed"),
                ("box_now", "fired"),
                ("", "fired"),
            ],
        )
    assert _fired_rule_counts(db_path) == {"pace_check": 2, "box_now": 1}

    bad_db = tmp_path / "bad.sqlite"
    bad_db.write_text("not a sqlite database", encoding="utf-8")
    assert _fired_rule_counts(bad_db) == {}
