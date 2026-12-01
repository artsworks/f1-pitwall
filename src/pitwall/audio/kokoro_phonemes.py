"""Kokoro-specific phoneme and prosody wrapper on top of kokoro-onnx's espeak-ng tokenizer.

Supports:
- Inline Misaki-style overrides: `[word](/IPA/)` and `[word](+2|+1|-1|-2)`
- Custom F1 & driver IPA lexicon validated against the tokenizer vocab
- Numeric stress boost on race-critical numbers, positions (P1-P22), and units
- Priority-based (P1/P2/P3) primary/secondary stress shaping and pause timing
"""

from __future__ import annotations

import re
from collections import OrderedDict
from collections.abc import Mapping
from typing import Protocol

PHONEMES_VERSION = 1

PRIMARY_STRESS = "ˈ"
SECONDARY_STRESS = "ˌ"
VOWELS = frozenset("AIOQWYaeiouɑɐɒæɔəɚɛɜɨɪɯøœʊʌᵻ")

_POINT_PHONEME = "pɔɪnt"
_WORD_CACHE_MAX = 2048

# Verified against kokoro_onnx.config.DEFAULT_VOCAB (note: IPA 'ɡ' U+0261, never ASCII 'g').
_LEXICON: dict[str, dict[str, str]] = {
    "verstappen": {"en-us": "vɚstˈæpən", "en-gb": "vəstˈapən"},
    "sainz": {"*": "sˈaɪnts"},
    "leclerc": {"en-us": "ləklˈɛɹ", "en-gb": "ləklˈeə"},
    "piastri": {"en-us": "piˈæstɹi", "en-gb": "piˈastɹi"},
    "bortoleto": {"en-us": "bˌɔːɹtəlˈɛtoʊ", "en-gb": "bˌɔːtəlˈɛtəʊ"},
    "ocon": {"en-us": "ˈoʊkɒn", "en-gb": "ˈəʊkɒn"},
    "hadjar": {"en-us": "hædʒˈɑːɹ", "en-gb": "hadʒˈɑː"},
    "perez": {"*": "pˈɛɹɛz"},
    "pérez": {"*": "pˈɛɹɛz"},
    "inters": {"en-us": "ˈɪntɚz", "en-gb": "ˈɪntəz"},
    "inter": {"en-us": "ˈɪntɚ", "en-gb": "ˈɪntə"},
    "undercut": {"en-us": "ˈʌndɚkˌʌt", "en-gb": "ˈʌndəkˌʌt"},
    "overcut": {"en-us": "ˈoʊvɚkˌʌt", "en-gb": "ˈəʊvəkˌʌt"},
}

_UNIT_WORDS = frozenset(
    {
        "second",
        "seconds",
        "lap",
        "laps",
        "percent",
        "degree",
        "degrees",
        "kilo",
        "kilos",
        "megajoule",
        "megajoules",
        "minute",
        "minutes",
        "meter",
        "meters",
        "metre",
        "metres",
    }
)

_P1_PROMOTE = frozenset(
    {
        "box",
        "now",
        "this",
        "stay",
        "out",
        "in",
        "off",
        "go",
        "push",
        "hold",
        "stop",
        "steady",
        "no",
        "clear",
        "safety",
        "car",
        "blue",
        "flag",
        "puncture",
        "wet",
        "wets",
        "inters",
        "slicks",
        "delta",
        "positive",
        "above",
        "pit",
        "confirm",
        "abort",
        "back",
        "last",
        "final",
        "everything",
        "short",
        "save",
        "nurse",
        "fault",
    }
)

_P1_DEMOTE = frozenset(
    {
        "the",
        "a",
        "an",
        "to",
        "for",
        "of",
        "on",
        "at",
        "is",
        "are",
        "it",
        "him",
        "you",
        "we",
        "your",
        "there",
        "that",
        "from",
        "with",
        "and",
        "as",
        "be",
    }
)

_P2_PROMOTE = frozenset(
    {
        "box",
        "now",
        "push",
        "hold",
        "stay",
        "out",
        "clear",
        "go",
        "plan",
        "attack",
        "defend",
        "hammer",
        "save",
        "manage",
        "ease",
        "bias",
        "forward",
        "back",
    }
)

_P2_DEMOTE = frozenset(
    {
        "the",
        "a",
        "an",
        "to",
        "for",
        "of",
        "is",
        "are",
        "it",
        "that",
        "with",
        "and",
    }
)

_P3_FOCUS = frozenset(
    {
        "earlier",
        "later",
        "forward",
        "back",
        "bias",
        "diff",
        "wing",
        "tyres",
        "fuel",
        "battery",
        "clear",
        "safe",
        "good",
        "strong",
        "manage",
        "save",
        "deploy",
    }
)

_DRIVER_NAMES = frozenset(
    {
        "verstappen",
        "sainz",
        "gasly",
        "albon",
        "bottas",
        "hamilton",
        "leclerc",
        "stroll",
        "lindblad",
        "piastri",
        "bortoleto",
        "norris",
        "bearman",
        "perez",
        "pérez",
        "ocon",
        "hulkenberg",
        "hadjar",
        "lawson",
        "colapinto",
        "alonso",
        "antonelli",
        "russell",
    }
)

_MARKUP_RE = re.compile(r"\[([^\]]+)\]\((/[^/]+/|[+-]\d+)\)")
_TOKEN_RE = re.compile(
    r"([+-]?\d+(?:\.\d+)?)"
    r"|(\bP\d+\b)"
    r"|([A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’-][A-Za-zÀ-ÖØ-öø-ÿ]+)*)"
    r"|([,.;:!?—…])"
    r"|(\s+)"
)
_NUMBER_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
_POSITION_RE = re.compile(r"^P(\d+)$")
_PUNCT_CHARS = frozenset(",.;:!?—…")


class Phonemizer(Protocol):
    def phonemize(self, text: str, lang: str = "en-us", norm: bool = True) -> str: ...


def kokoro_pauses(priority: int) -> tuple[float, float]:
    """Return (sentence_pause, clause_pause) seconds for a call priority."""
    if priority == 1:
        return 0.16, 0.06
    if priority == 3:
        return 0.30, 0.12
    return 0.25, 0.10


def apply_stress(phonemes: str, stress: int) -> str:
    """Adjust IPA primary (ˈ) and secondary (ˌ) stress markers on a phoneme word."""
    if not phonemes or stress == 0:
        return phonemes
    if " " in phonemes:
        return " ".join(apply_stress(part, stress) for part in phonemes.split())
    if stress <= -2:
        return phonemes.replace(PRIMARY_STRESS, "").replace(SECONDARY_STRESS, "")
    if stress == -1:
        return phonemes.replace(SECONDARY_STRESS, "").replace(PRIMARY_STRESS, SECONDARY_STRESS)
    if PRIMARY_STRESS in phonemes:
        return phonemes
    if SECONDARY_STRESS in phonemes:
        return phonemes.replace(SECONDARY_STRESS, PRIMARY_STRESS)
    marker = PRIMARY_STRESS if stress >= 2 else SECONDARY_STRESS
    for idx, ch in enumerate(phonemes):
        if ch in VOWELS:
            return f"{phonemes[:idx]}{marker}{phonemes[idx:]}"
    return phonemes


def _filter_vocab(phonemes: str, vocab: Mapping[str, int] | None) -> str:
    if vocab is None:
        return phonemes
    return "".join(ch for ch in phonemes if ch in vocab)


def _lookup_lexicon(word: str, lang: str, vocab: Mapping[str, int] | None) -> str | None:
    entry = _LEXICON.get(word.lower())
    if entry is None:
        return None
    ipa = entry.get(lang.lower()) or entry.get("*") or next(iter(entry.values()))
    return _filter_vocab(ipa, vocab)


def _phonemize_cached(
    token: str,
    tokenizer: Phonemizer,
    lang: str,
    cache: OrderedDict[tuple[str, str], str] | None,
) -> str:
    if cache is None:
        return tokenizer.phonemize(token, lang)
    key = (lang, token)
    hit = cache.get(key)
    if hit is not None:
        cache.move_to_end(key)
        return hit
    result = tokenizer.phonemize(token, lang)
    cache[key] = result
    if len(cache) > _WORD_CACHE_MAX:
        cache.popitem(last=False)
    return result


def _phonemize_word(
    word: str,
    tokenizer: Phonemizer,
    lang: str,
    vocab: Mapping[str, int] | None,
    cache: OrderedDict[tuple[str, str], str] | None,
) -> str:
    override = _lookup_lexicon(word, lang, vocab)
    if override is not None:
        return override
    return _phonemize_cached(word, tokenizer, lang, cache)


def _phonemize_number(
    number_str: str,
    tokenizer: Phonemizer,
    lang: str,
    cache: OrderedDict[tuple[str, str], str] | None,
) -> str:
    raw = _phonemize_cached(number_str, tokenizer, lang, cache)
    if not raw:
        return raw
    parts: list[str] = []
    for part in raw.split():
        plain = part.replace(PRIMARY_STRESS, "").replace(SECONDARY_STRESS, "")
        if plain == _POINT_PHONEME:
            parts.append(apply_stress(part, -2))
        else:
            parts.append(apply_stress(part, 2))
    return " ".join(parts)


def _stress_delta_for_word(word_lower: str, priority: int, *, after_number: bool) -> int:
    if after_number and word_lower in _UNIT_WORDS:
        return -2 if priority == 3 else -1
    if priority == 1:
        if word_lower in _P1_PROMOTE:
            return 2
        if word_lower in _P1_DEMOTE:
            return -2
        return 0
    if priority == 3:
        if word_lower in _P1_DEMOTE or word_lower in _P2_DEMOTE:
            return -2
        if word_lower in _P3_FOCUS or word_lower in _DRIVER_NAMES:
            return 0
        return -1
    if word_lower in _P2_PROMOTE:
        return 2
    if word_lower in _P2_DEMOTE:
        return -1
    return 0


def _shape_plain_segment(
    segment: str,
    tokenizer: Phonemizer,
    *,
    lang: str,
    priority: int,
    vocab: Mapping[str, int] | None,
    cache: OrderedDict[tuple[str, str], str] | None,
) -> str:
    out: list[str] = []
    after_number = False
    pos = 0
    for match in _TOKEN_RE.finditer(segment):
        if match.start() > pos:
            gap = segment[pos : match.start()]
            if gap.strip():
                out.append(_phonemize_cached(gap, tokenizer, lang, cache))
                after_number = False
        pos = match.end()

        num_tok, pos_tok, word_tok, punct_tok, space_tok = match.groups()
        if space_tok is not None:
            out.append(" ")
            continue
        if punct_tok is not None:
            out.append(punct_tok)
            after_number = False
            continue
        if num_tok is not None:
            out.append(_phonemize_number(num_tok, tokenizer, lang, cache))
            after_number = True
            continue
        if pos_tok is not None:
            digits = pos_tok[1:]
            p_ps = apply_stress(_phonemize_cached("P", tokenizer, lang, cache), 2)
            d_ps = _phonemize_number(digits, tokenizer, lang, cache)
            out.append(f"{p_ps} {d_ps}".strip())
            after_number = True
            continue
        if word_tok is not None:
            ps = _phonemize_word(word_tok, tokenizer, lang, vocab, cache)
            delta = _stress_delta_for_word(word_tok.lower(), priority, after_number=after_number)
            out.append(apply_stress(ps, delta))
            after_number = False

    if pos < len(segment):
        tail = segment[pos:]
        if tail.strip():
            out.append(_phonemize_cached(tail, tokenizer, lang, cache))
    return "".join(out)


def _normalize_spacing(phonemes: str) -> str:
    cleaned = re.sub(r"\s+", " ", phonemes).strip()
    return re.sub(r"\s+([,.;:!?—…])", r"\1", cleaned)


def shape_kokoro_phonemes(
    text: str,
    tokenizer: Phonemizer,
    *,
    lang: str = "en-us",
    priority: int = 2,
    cache: OrderedDict[tuple[str, str], str] | None = None,
) -> str:
    """Convert text (with optional `[word](+2)` or `[word](/IPA/)` markup) into
    Kokoro IPA phonemes shaped for F1 pronunciation, numbers, and priority."""
    vocab_attr = getattr(tokenizer, "vocab", None)
    vocab: Mapping[str, int] | None = vocab_attr if isinstance(vocab_attr, Mapping) else None

    parts: list[str] = []
    pos = 0
    for match in _MARKUP_RE.finditer(text):
        if match.start() > pos:
            parts.append(
                _shape_plain_segment(
                    text[pos : match.start()],
                    tokenizer,
                    lang=lang,
                    priority=priority,
                    vocab=vocab,
                    cache=cache,
                )
            )
        word, target = match.group(1), match.group(2)
        if target.startswith("/") and target.endswith("/"):
            parts.append(_filter_vocab(target[1:-1], vocab))
        else:
            delta = int(target)
            if _NUMBER_RE.match(word):
                ps = _phonemize_number(word, tokenizer, lang, cache)
            elif _POSITION_RE.match(word):
                digits = word[1:]
                ps = (
                    f"{apply_stress(_phonemize_cached('P', tokenizer, lang, cache), 2)} "
                    f"{_phonemize_number(digits, tokenizer, lang, cache)}"
                ).strip()
            else:
                ps = _phonemize_word(word, tokenizer, lang, vocab, cache)
            parts.append(apply_stress(ps, delta))
        pos = match.end()

    if pos < len(text):
        parts.append(
            _shape_plain_segment(
                text[pos:],
                tokenizer,
                lang=lang,
                priority=priority,
                vocab=vocab,
                cache=cache,
            )
        )

    shaped = _normalize_spacing("".join(parts))
    if not shaped or all(ch in _PUNCT_CHARS or ch.isspace() for ch in shaped):
        return ""
    return shaped
