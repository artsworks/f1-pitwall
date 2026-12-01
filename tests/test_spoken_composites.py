"""Composite `say` slots: producer bucketing plus the generated domains.

Each covered slot's domain is built by calling the real producer over an
input grid, so the sweeps below verify exactness: every in-bounds producer
output must land in domain(), and nothing unreachable should appear.
"""

from __future__ import annotations

import math
import random

import pytest

from pitwall.config.loader import ConfigStore
from pitwall.config.models import SpeechSettings
from pitwall.config.thresholds import pressure_window
from pitwall.protocol.layouts import Corners
from pitwall.rules.spoken import domain, expand, make_vocab
from pitwall.state.pressure import PressureCall, pressure_advice, pressure_text
from pitwall.state.runplan import (
    HotLap,
    cool_tyre_hint_text,
    mistakes_text,
    run_plan_why,
)
from pitwall.strategy.pace import spoken_lap_time

SETTINGS = ConfigStore(isolated=True).current()
VOCAB = make_vocab(
    drivers=tuple(SpeechSettings().warm_drivers),
    thresholds=SETTINGS.thresholds,
)
WHEELS = ("rear left", "rear right", "front left", "front right")

COVERED = (
    "fastest_lap_spoken",
    "run_plan_why",
    "cool_tyre_hint",
    "last_hot_mistakes",
    "pressure_advice_text",
)


def _pressure_pairs() -> list[tuple[float, float]]:
    cold_map = SETTINGS.thresholds.get("tyre_inner_cold_by_compound_c", {})
    return sorted({pressure_window(SETTINGS.thresholds, c) for c in (*cold_map, -1)})


@pytest.mark.parametrize("slot", COVERED)
def test_domain_nonempty(slot: str) -> None:
    values = domain(slot, "", VOCAB)
    assert values
    assert all(isinstance(text, str) for text in values)


@pytest.mark.parametrize("slot", ("finish_details", "final_details", "pit_plan_reason"))
def test_domain_stays_volatile(slot: str) -> None:
    assert domain(slot, "", VOCAB) is None


def test_spoken_lap_time_whole_seconds() -> None:
    assert spoken_lap_time(79_195) == "1 minute 19 seconds"
    assert spoken_lap_time(59_600) == "1 minute 0 seconds"
    assert spoken_lap_time(45_000) == "45 seconds"
    assert spoken_lap_time(0) == "?"
    assert spoken_lap_time(-1) == "?"
    assert spoken_lap_time(math.inf) == "?"
    assert spoken_lap_time(math.nan) == "?"


def test_lap_time_domain_matches_producer() -> None:
    values = domain("fastest_lap_spoken", "", VOCAB)
    assert "1 minute 19 seconds" in values and "?" in values
    rng = random.Random(1)
    for _ in range(2000):
        assert spoken_lap_time(rng.uniform(65_000, 125_000)) in values
    # Outside the 65-125 s grid the string still renders but stays volatile.
    assert spoken_lap_time(45_000) not in values
    assert spoken_lap_time(400_000) not in values


def test_run_plan_why_bucketing() -> None:
    kw = {"ers_pct": 0.0, "hot_wheel": "", "hot_temp_c": 0.0, "minutes_left": 0.0}
    assert run_plan_why("battery", **{**kw, "ers_pct": 47.0}) == "Battery's 45"
    assert run_plan_why("tyres", **{**kw, "hot_wheel": "front left", "hot_temp_c": 103.0}) == (
        "front left's at 105"
    )
    assert run_plan_why("time", **{**kw, "minutes_left": 12.0}) == "10 minutes left"
    assert run_plan_why("time", **{**kw, "minutes_left": 2.0}) == "2 minutes left"
    assert run_plan_why("fuel", **kw) == "No fuel for another lap"
    assert run_plan_why("safe", **kw) == "You're safe"
    for reason in ("", "ready", "driver"):
        assert run_plan_why(reason, **kw) == ""


def test_run_plan_why_domain_covers_producer() -> None:
    values = domain("run_plan_why", "", VOCAB)
    assert "'s at 0" not in values
    assert "Battery's 45" in values and "No fuel for another lap" in values
    reasons = ("", "ready", "battery", "tyres", "safe", "time", "fuel", "flag", "invalid", "driver")
    rng = random.Random(2)
    for _ in range(3000):
        text = run_plan_why(
            rng.choice(reasons),
            ers_pct=rng.uniform(0, 80),
            hot_wheel=rng.choice(WHEELS),
            hot_temp_c=rng.uniform(90, 140),
            minutes_left=rng.uniform(0, 60),
        )
        assert text in values


def test_cool_tyre_hint_bucketing() -> None:
    low, high = 85.0, 105.0
    assert cool_tyre_hint_text((110.0, 90.0, 90.0, 90.0), low, high, WHEELS) == (
        "rear left 110, off the kerbs"
    )
    assert cool_tyre_hint_text((95.0, 95.0, 95.0, 71.0), low, high, WHEELS) == (
        "front right 70, keep heat in it"
    )
    assert cool_tyre_hint_text((90.0, 95.0, 95.0, 100.0), low, high, WHEELS) == (
        "tyres in the window, fronts 100, rears 90"
    )


def test_cool_tyre_hint_domain_covers_producer() -> None:
    values = domain("cool_tyre_hint", "", VOCAB)
    assert values is not None
    assert not any(" 35," in item or " 165," in item for item in values)
    assert "tyres in the window, fronts 100, rears 100" in values
    assert "rear left 999, off the kerbs" not in values
    rng = random.Random(3)
    for low, high in _pressure_pairs():
        for _ in range(2000):
            temps = tuple(rng.uniform(40, 160) for _ in range(4))
            assert cool_tyre_hint_text(temps, low, high, WHEELS) in values


def test_mistakes_text_bucketing() -> None:
    lap = HotLap(76_200, 20_700, 39_800, 15_700, 64.0, 6.0, 2, 1, True)
    assert mistakes_text(lap, (19_200, 39_700, 15_600)) == (
        "2 lock-ups, a spin, lap invalid, 1.5 lost in sector 1 to your best"
    )
    # Sub-half-second losses share one phrase; "under a tenth" is gone.
    clean = HotLap(75_400, 19_200, 39_700, 15_650, 50.0, 2.0, 0, 0, False)
    assert mistakes_text(clean, (19_200, 39_700, 15_600), sector_loss_call_ms=50.0) == (
        "under half a second lost in sector 3 to your best"
    )


def test_mistakes_domain_covers_producer() -> None:
    values = domain("last_hot_mistakes", "", VOCAB)
    assert "" in values
    assert "a lock-up, 1.5 lost in sector 1 to your best" in values
    ref = (20_000, 30_000, 25_000)
    rng = random.Random(4)
    for _ in range(3000):
        mine = [ref[i] + rng.randint(0, 9000) if rng.random() < 0.7 else ref[i] for i in range(3)]
        lap = HotLap(
            sum(mine),
            mine[0],
            mine[1],
            mine[2],
            rng.uniform(0, 100),
            rng.uniform(0, 100),
            rng.randint(0, 4),
            rng.randint(0, 2),
            rng.random() < 0.3,
        )
        text = mistakes_text(
            lap,
            ref,
            sector_loss_call_ms=rng.choice((50.0, 100.0)),
            theoretical_best_s=ref,
        )
        assert text in values


def test_pressure_text_bucketing() -> None:
    temps = Corners(rl=104.0, rr=104.0, fl=110.0, fr=110.0)
    psi = Corners(rl=21.5, rr=21.5, fl=22.0, fr=22.0)
    calls = pressure_advice(
        temps, psi, 88.0, 102.0, front_range=(20.0, 24.0), rear_range=(20.0, 24.0)
    )
    assert pressure_text(calls) == "fronts down 0.4, rears down 0.2"


def test_pressure_domain_covers_producer() -> None:
    values = domain("pressure_advice_text", "", VOCAB)
    assert "fronts down 0.4, rears down 0.2" in values
    assert "front left up 1.0. Front right is already at the maximum" in values
    names = {"fl": "front left", "fr": "front right", "rl": "rear left", "rr": "rear right"}
    rng = random.Random(5)
    for _ in range(3000):
        calls = []
        for corner, name in names.items():
            r = rng.random()
            if r < 0.2:
                continue
            if r < 0.3:
                calls.append(
                    PressureCall(
                        corner=corner,
                        name=name,
                        avg_c=0.0,
                        size="small",
                        delta_psi=0.0,
                        target_psi=0.0,
                        limited=True,
                        wanted_psi=rng.choice((-1.0, 1.0)),
                    )
                )
            else:
                calls.append(
                    PressureCall(
                        corner=corner,
                        name=name,
                        avg_c=0.0,
                        size="small",
                        delta_psi=rng.uniform(0.1, 1.0) * rng.choice((-1, 1)),
                        target_psi=0.0,
                    )
                )
        assert pressure_text(tuple(calls)) in values


def test_expand_uses_new_domains() -> None:
    assert len(expand("{run_plan_why}", 1, VOCAB)) == 83
    assert len(domain("cool_tyre_hint", "", VOCAB) or ()) == 204
    assert expand("{run_plan_why}. Cool lap", 1, VOCAB) != []
    assert expand("{fastest_lap_spoken}", 1, VOCAB) != []
    # finish_details stays volatile, so the template still cannot expand.
    assert expand("Flag. {finish_details}", 1, VOCAB) == []
