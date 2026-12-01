import math

import pytest

from pitwall.strategy.pace import pace_words, pace_words_self


@pytest.mark.parametrize(
    ("d", "words"),
    [
        (0.01, "on the same pace"),
        (0.04, "4 hundredths faster"),
        (0.12, "a tenth faster"),
        (-0.31, "three tenths slower"),
        (0.5, "half a second faster"),
        (1.0, "a second faster"),
        (-1.42, "1.5 seconds slower"),
        (2.26, "2.5 seconds faster"),
        (2.0, "2 seconds faster"),
        (9.9, "10 seconds faster"),
        (10.4, "10 seconds faster"),
        (44.4, "44 seconds faster"),
        (61.0, "over a minute faster"),
        (math.inf, ""),
    ],
)
def test_pace_words(d: float, words: str) -> None:
    assert pace_words(d) == words


@pytest.mark.parametrize(
    ("delta_s", "words"),
    [
        (0.0, ""),
        (math.nan, ""),
        (-0.3, "three tenths"),
        (0.2, "two tenths"),
    ],
)
def test_pace_words_self(delta_s: float, words: str) -> None:
    assert pace_words_self(delta_s) == words
