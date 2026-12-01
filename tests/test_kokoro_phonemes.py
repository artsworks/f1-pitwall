from __future__ import annotations

import pytest

from pitwall.audio.kokoro_phonemes import (
    _LEXICON,
    PRIMARY_STRESS,
    SECONDARY_STRESS,
    apply_stress,
    kokoro_pauses,
    shape_kokoro_phonemes,
)


class _StubTokenizer:
    vocab = None

    _MAP = {
        "Box": "bˈɑːks",
        "box": "bˈɑːks",
        "now": "nˈaʊ",
        "this": "ðɪs",
        "lap": "lˈæp",
        "laps": "lˈæps",
        "the": "ðə",
        "for": "fɔːɹ",
        "P": "pˈiː",
        "1": "wˈʌn",
        "0.5": "zˈɪɹoʊ pɔɪnt fˈaɪv",
        "2.5": "tˈuː pɔɪnt fˈaɪv",
        "95": "nˈaɪnti fˈaɪv",
        "seconds": "sˈɛkəndz",
        "degrees": "dɪɡɹˈiːz",
        "behind": "bɪhˈaɪnd",
        "Bias": "bˈaɪəs",
        "is": "ˈɪz",
        "on": "ˈɑːn",
        "56": "fˈɪfti sˈɪks",
        "Try": "tɹˈaɪ",
        "55": "fˈɪfti fˈaɪv",
        "rears": "ɹˈɪɹz",
        "locking": "lˈɑːkɪŋ",
        "entry": "ˈɛntɹi",
        "Plan": "plˈæn",
        "A": "ˈeɪ",
        "Safety": "sˈeɪfti",
        "car": "kˈɑːɹ",
        "Delta": "dˈɛltə",
        "positive": "pˈɑːzᵻtˌɪv",
        "stay": "stˈeɪ",
        "above": "əbˈʌv",
        "it": "ɪt",
        "Rain": "ɹˈeɪn",
        "in": "ɪn",
        "2": "tˈuː",
        "minutes": "mˈɪnɪts",
    }

    def phonemize(self, text: str, lang: str = "en-us", norm: bool = True) -> str:
        return self._MAP.get(text, f"ˈ{text.lower()}")


def test_apply_stress_transitions() -> None:
    # Unstressed word promoted
    assert apply_stress("ðɪs", 2) == "ðˈɪs"
    assert apply_stress("ðɪs", 1) == "ðˌɪs"
    # Secondary stress promoted to primary
    assert apply_stress("kˌʌt", 1) == "kˈʌt"
    assert apply_stress("kˌʌt", 2) == "kˈʌt"
    # Already primary-stressed stays unchanged on +1 / +2
    assert apply_stress("bˈɑːks", 2) == "bˈɑːks"
    assert apply_stress("bˈɑːks", 1) == "bˈɑːks"
    # Demotion: -1 -> secondary, -2 -> unstressed
    assert apply_stress("pˈɑːzᵻtˌɪv", -1) == "pˌɑːzᵻtɪv"
    assert apply_stress("pˈɑːzᵻtˌɪv", -2) == "pɑːzᵻtɪv"
    # Vowelless token is a no-op
    assert apply_stress("sts", 2) == "sts"
    # Multi-word phoneme string applies per word
    assert apply_stress("nˈaɪnti fˈaɪv", -2) == "naɪnti faɪv"


def test_inline_markup_overrides() -> None:
    tok = _StubTokenizer()
    assert shape_kokoro_phonemes("Box [this](+2) lap", tok, priority=2) == "bˈɑːks ðˈɪs lˈæp"
    assert shape_kokoro_phonemes("[Box](-2) now", tok, priority=2) == "bɑːks nˈaʊ"
    assert shape_kokoro_phonemes("[Box](-1) now", tok, priority=2) == "bˌɑːks nˈaʊ"
    assert shape_kokoro_phonemes("Box [pit](/pˈɪt/)", tok, priority=2) == "bˈɑːks pˈɪt"


@pytest.mark.parametrize("lang", ["en-us", "en-gb"])
def test_custom_f1_and_driver_lexicon(lang: str) -> None:
    tok = _StubTokenizer()
    for word in (
        "VERSTAPPEN",
        "SAINZ",
        "LECLERC",
        "PIASTRI",
        "BORTOLETO",
        "OCON",
        "inters",
        "undercut",
        "overcut",
    ):
        ps = shape_kokoro_phonemes(word, tok, lang=lang, priority=2)
        assert PRIMARY_STRESS in ps
        assert word.lower() not in ps


def test_lexicon_uses_only_kokoro_vocab() -> None:
    kokoro_config = pytest.importorskip("kokoro_onnx.config")
    vocab = kokoro_config.DEFAULT_VOCAB
    for word, variants in _LEXICON.items():
        for lang, ipa in variants.items():
            bad = [ch for ch in ipa if ch not in vocab]
            assert not bad, f"{word} ({lang}) has non-vocab chars: {bad}"


def test_numeric_stress_boost_and_unit_demotion() -> None:
    tok = _StubTokenizer()
    out = shape_kokoro_phonemes("0.5 seconds", tok, priority=2)
    # 'point' unstressed, digits primary-stressed, 'seconds' demoted to secondary
    assert "zˈɪɹoʊ pɔɪnt fˈaɪv sˌɛkəndz" == out

    pos = shape_kokoro_phonemes("P1", tok, priority=2)
    assert pos == "pˈiː wˈʌn"

    laps = shape_kokoro_phonemes("2.5 laps", tok, priority=3)
    assert laps == "tˈuː pɔɪnt fˈaɪv læps"

    temp = shape_kokoro_phonemes("95 degrees", tok, priority=2)
    assert temp == "nˈaɪnti fˈaɪv dɪɡɹˌiːz"


def test_priority_stress_contrast_and_pauses() -> None:
    tok = _StubTokenizer()
    p1 = shape_kokoro_phonemes("Box this lap for the undercut.", tok, priority=1)
    p3 = shape_kokoro_phonemes("Box this lap for the undercut.", tok, priority=3)
    # P1 promotes 'this' to ˈ and strips stress from 'for'/'the'
    assert "ðˈɪs" in p1
    assert "fɔːɹ ðə" in p1
    # P3 softens non-focus words to secondary stress
    assert SECONDARY_STRESS in p3

    assert kokoro_pauses(1) == (0.16, 0.06)
    assert kokoro_pauses(2) == (0.25, 0.10)
    assert kokoro_pauses(3) == (0.30, 0.12)


@pytest.mark.parametrize(
    ("priority", "line"),
    [
        (1, "Box, box. Plan A."),
        (1, "Safety car, safety car. Delta positive, stay above it."),
        (2, "VERSTAPPEN 0.5 behind."),
        (1, "Box this lap for inters. Rain in 2 minutes."),
        (3, "Bias is on 56. Try 55, rears locking on entry."),
    ],
)
def test_real_kokoro_tokenizer_five_domains(priority: int, line: str) -> None:
    tokenizer_mod = pytest.importorskip("kokoro_onnx.tokenizer")
    tok = tokenizer_mod.Tokenizer()
    phonemes = shape_kokoro_phonemes(line, tok, lang="en-us", priority=priority)
    assert phonemes
    token_ids = tok.tokenize(phonemes)
    assert token_ids
    assert all(ch in tok.vocab for ch in phonemes)
