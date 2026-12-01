"""Compact spoken pace deltas: "3 tenths", "8 hundredths", "a second and a half"."""

from __future__ import annotations

import math

_ONES = ("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")


def amount_words(delta_s: float) -> str:
    """Magnitude of a per-lap delta in the unit a race engineer would use."""
    d = abs(delta_s)
    if not math.isfinite(d):
        return ""
    if d < 0.095:
        n = max(1, round(d * 100))
        return "a hundredth" if n == 1 else f"{n} hundredths"
    if d < 0.95:
        n = round(d * 10)
        if n == 5:
            return "half a second"
        return "a tenth" if n == 1 else f"{_ONES[n]} tenths"
    if d < 1.05:
        return "a second"
    # Finite tail: half-second steps to 10 s, whole seconds to a minute, so
    # the spoken vocabulary stays enumerable (pitwall voice warm).
    if d < 10.0:
        half = round(d * 2) / 2
        if half <= 1.0:
            return "a second"
        text = f"{half:.1f}"
        text = text[:-2] if text.endswith(".0") else text
        return f"{text} seconds"
    if d < 60.5:
        return f"{round(d)} seconds"
    return "over a minute"


def pace_words(delta_s: float, same_band_s: float = 0.03) -> str:
    """`delta_s` + = he is faster than us per lap. '' when unknown."""
    if not math.isfinite(delta_s):
        return ""
    if abs(delta_s) < same_band_s:
        return "on the same pace"
    return f"{amount_words(delta_s)} {'faster' if delta_s > 0 else 'slower'}"


def pace_words_self(delta_s: float) -> str:
    """Spoken size of our own delta vs expected pace: "three tenths". '' when unknown (0)."""
    if not math.isfinite(delta_s) or delta_s == 0:
        return ""
    return amount_words(delta_s)


def spoken_lap_time(ms: float) -> str:
    """Whole-second lap time for speech: "79 seconds", "1 minute 19 seconds".
    Whole seconds keep the spoken vocabulary enumerable (pitwall voice warm);
    the same coarsened string shows anywhere lap times are read out."""
    if ms <= 0 or not math.isfinite(ms):
        return "?"
    minutes, seconds = divmod(round(ms / 1000), 60)
    if minutes == 0:
        return f"{seconds} seconds"
    unit = "minute" if minutes == 1 else "minutes"
    return f"{minutes} {unit} {seconds} seconds"
