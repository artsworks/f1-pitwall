"""Finite vocabularies for `say` template slots (pitwall voice warm).

WavSpeaker caches rendered speech by text, so a slot warms well only when its
rendered values come from a finite set. This module is the single source of
truth for that set:

- `quantize` rounds a numeric slot onto its bucket grid at render time.
  Values outside the domain pass through unchanged (truthful, a cache miss).
- `domain` enumerates the strings a slot can render to under a format spec.
- `expand` cross-products domains over a whole template.

Importable from rules, audio and cli: it depends on strategy and leaf
state/config helpers only, never on state.session or engine code.
"""

from __future__ import annotations

import itertools
import math
import string
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import cache
from typing import Any

from pitwall.config.thresholds import pressure_window
from pitwall.state.pressure import _ORDER as _PRESSURE_ORDER
from pitwall.state.pressure import PressureCall, pressure_text
from pitwall.state.runplan import (
    HotLap,
    cool_tyre_hint_text,
    mistakes_text,
    run_plan_why,
)
from pitwall.strategy.pace import amount_words, pace_words, pace_words_self, spoken_lap_time
from pitwall.strategy.plans import WORDS, StrategyPlan
from pitwall.strategy.plans import spoken as _plan_spoken


@dataclass(frozen=True)
class Vocab:
    """Static vocabulary for slot domains: driver names plus the thresholds
    mapping that `th.*` constant slots resolve against."""

    drivers: tuple[str, ...] = ()
    thresholds: Mapping[str, Any] = field(default_factory=dict)


def make_vocab(
    *, drivers: Iterable[str] = (), thresholds: Mapping[str, Any] | None = None
) -> Vocab:
    return Vocab(drivers=tuple(drivers), thresholds=dict(thresholds or {}))


# Numeric slots: (lo, hi, step). The rendered value snaps to the nearest
# `step`-sized multiple inside [lo, hi]; anything outside passes through
# unquantized and does not appear in domain().
_BUCKETS: dict[str, tuple[float, float, float]] = {
    # Seconds, unsigned (gaps, margins, waits): 0.5 s steps.
    "gap_ahead_s": (0.0, 15.0, 0.5),
    "gap_behind_s": (0.0, 15.0, 0.5),
    "teammate_gap_s": (0.0, 5.0, 0.5),
    "teammate_stack_gap_s": (0.0, 15.0, 0.5),
    "traffic_ahead_s": (0.0, 5.0, 0.5),
    "traffic_behind_s": (0.5, 10.0, 0.5),
    "hot_car_behind_s": (0.5, 5.0, 0.5),
    "fastest_lap_gap_s": (0.0, 2.0, 0.5),
    "penalty_need_s": (0.5, 20.0, 0.5),
    "penalty_stop_time_s": (5.0, 30.0, 0.5),
    "pole_gap_s": (0.5, 10.0, 0.5),
    "pole_worst_sector_s": (0.5, 10.0, 0.5),
    "abort_deficit_s": (0.5, 10.0, 0.5),
    "release_wait_s": (3.0, 45.0, 1.0),
    "plan_off_s": (3.0, 20.0, 1.0),
    "pit_plan_gain_s": (0.0, 20.0, 0.5),
    # Seconds, signed.
    "safety_car_delta_s": (-15.0, -0.5, 0.5),
    "penalty_margin_s": (-15.0, 15.0, 0.5),
    "quali_margin_s": (0.5, 10.0, 0.5),
    # Laps.
    "fuel_margin_r": (-1.5, 0.5, 0.5),
    "fuel_margin_laps": (1.0, 10.0, 0.5),
    "fuel_short_laps": (0.5, 4.0, 0.5),
    "crossover_laps": (0.5, 5.0, 0.5),
    "battle_catch_laps": (0.5, 20.0, 0.5),
    "battle_threat_laps": (0.5, 20.0, 0.5),
    "laps_of_pace": (1.0, 12.0, 1.0),
    # ERS energy per lap (MJ, signed deltas).
    "energy_lap_delta_mj": (-4.0, 4.0, 0.5),
    "energy_prev_lap_delta_mj": (-4.0, 4.0, 0.5),
    "energy_prev_under_mj": (0.5, 4.0, 0.5),
    # Fuel saving rate.
    "fuel_save_kg_per_lap": (0.1, 0.8, 0.1),
    # Percents.
    "ers_store_pct": (0, 100, 10),
    "ers_need_pct": (0, 100, 10),
    "pu_wear_pct": (55, 100, 5),
    "blister_max_pct": (20, 100, 5),
    "contact_damage_pct": (10, 100, 10),
    "weather_crossover_pct": (20, 100, 10),
    "rain_soon_pct": (20, 100, 10),
    # Temperatures.
    "tyre_inner_front_c": (40, 160, 5),
    "tyre_inner_rear_c": (40, 160, 5),
    "engine_temp_c": (120, 160, 5),
    "coldest_tyre_c": (30, 90, 5),
    "brake_min_c": (50, 300, 25),
    "brake_max_c": (200, 1200, 25),
    "brake_temp_max_c": (900, 1300, 25),
    # Meters (yellow_ahead_m is already rounded to 50 m upstream).
    "traffic_ahead_m": (50, 800, 50),
    "yellow_ahead_m": (50, 800, 50),
    # Misc ratios and setup values.
    "wear_hot_ratio": (1.5, 5.0, 0.5),
    "setup_call_from": (0.0, 100.0, 1.0),
    "setup_call_to": (0.0, 100.0, 1.0),
    "setup_stop_wing_from": (0.0, 50.0, 1.0),
    "setup_stop_wing_to": (0.0, 50.0, 1.0),
}

# Integer slots need no quantize; the range is the plausible domain for
# expansion (values outside stay renderable but volatile).
_INTS: dict[str, tuple[int, int]] = {
    "position": (1, 22),
    "grid_position": (1, 22),
    "final_position": (1, 22),
    "penalty_position": (1, 22),
    "positions_gained": (1, 5),
    "positions_lost": (1, 5),
    "grid_penalty_places": (1, 22),
    "penalty_places": (1, 22),
    "off_track_lost": (1, 5),
    "laps_remaining": (1, 45),
    "plan_target_lap": (3, 45),
    "plan_window_start": (3, 45),
    "plan_window_end": (3, 45),
    "pit_plan_lap": (3, 45),
    "pit_window_start": (3, 45),
    "pit_window_end": (3, 45),
    "tyre_age_laps": (5, 40),
    "teammate_tyre_age": (1, 35),
    "lockup_spot_laps": (2, 6),
    "track_warning_count": (1, 5),
    "saves": (1, 10),
    "plan_switch_count": (0, 9),
    "field_wet_switches": (2, 20),
    "count": (2, 20),
    "repeat": (1, 9),
    "pole_worst_sector": (1, 3),
    "yellow_ahead_sector": (1, 3),
    "yellow_behind_sector": (1, 3),
    "front_brake_bias": (52, 64),
}

# Discrete integer sets (e.g. F1 UDP weather forecast offsets, fixed penalty times).
_INT_SETS: dict[str, tuple[int, ...]] = {
    "rain_onset_min": (1, 2, 3, 4, 5, 10, 15),
    "rain_soon_min": (5, 10, 15, 20, 30, 45, 60),
    "weather_crossover_min": (5, 10, 15, 20, 30, 45, 60),
    "penalty_s": (5, 10, 15, 20, 25, 30),
    "penalty_time_s": (5, 10, 15, 20, 25, 30),
}

_WHEELS = ("rear left", "rear right", "front left", "front right")
_PLAN_IDS = ("A", "B", "C", "D", "E")

# Producer-verified string vocabularies.
_ENUMS: dict[str, tuple[str, ...]] = {
    "coldest_tyre": _WHEELS,  # state/driving.py WHEEL_NAMES
    "lockup_wheel": _WHEELS,  # LockupDetector.recent
    "puncture_corner": _WHEELS,  # session.py _CORNER_WORDS
    "brake_temp_corner": tuple(word.capitalize() for word in _WHEELS),
    "pu_wear_component": ("ICE", "MGU-K", "ES", "CE", "TC"),
    "penalty_kind_text": ("time", "drive-through", "stop-go"),
    "penalty_unserved_text": ("drive-through", "stop-go"),
    "contact_damage": (
        "front left wing",
        "front right wing",
        "rear wing",
        "floor",
        "diffuser",
        "sidepod",
        "gearbox",
        "engine",
    ),
    "tyre_switch_to": ("slicks", "inters", "wets"),
    "crossover_to": ("slicks", "inters", "wets"),
    "rain_box_tyre": ("inters", "wets"),
    "field_wet_tyre": ("inters", "wets"),
    "plan_next_compound": tuple(WORDS.values()),
    "teammate_compound_name": tuple(WORDS.values()),
    "active_plan": _PLAN_IDS,
    "plan_switched_from": _PLAN_IDS,
    "pit_cancel": ("Hold for rain", "Stay out", *(f"target lap {lap}" for lap in range(3, 46))),
    "setup_call_reason": (
        "rears locking on entry",
        "wheelspin on exits",
        "rear tyre wear",
        "understeer",
        "oversteer",
    ),
    # dispatcher._COUNT_WORDS plus str(n) for larger counts.
    "count_word": (
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
        *(str(n) for n in range(11, 21)),
    ),
}

# Damage percent attributes rendered via {damage.<attr>} (10% grid keeps the
# two-attribute templates under the expansion cap).
_DAMAGE_ATTRS = frozenset(
    {
        "front_left_wing",
        "front_right_wing",
        "rear_wing",
        "floor",
        "diffuser",
        "sidepod",
        "gearbox",
        "engine",
    }
)
_DAMAGE_BOUNDS = (0, 100, 10)

_PLAN_SLOTS = {"plan_spoken", "plan_b_spoken", "plan_c_spoken"}
_PACE_SLOTS = {"battle_pace_ahead", "battle_pace_behind"}
_PACE_SELF_SLOTS = {"pace_delta"}
_AMOUNT_SLOTS = {"crossover_gap", "crossover_rate", "field_lap_trend"}
_LAP_TIME_SLOTS = {"fastest_lap_spoken"}
_RUN_WHY_SLOTS = {"run_plan_why"}
_COOL_HINT_SLOTS = {"cool_tyre_hint"}
_MISTAKES_SLOTS = {"last_hot_mistakes"}
_PRESSURE_SLOTS = {"pressure_advice_text"}
# Intentionally uncovered composites (domain stays None):
# - finish_details / final_details join optional sentences over unbounded
#   road gaps and positions (numbers are bucketed to 0.5 s at the producer,
#   but the sentence-product space is not worth enumerating).
# - pit_plan_reason embeds rejoin positions, driver names and compound names
#   (~100k-product space).

_FORMATTER = string.Formatter()
_MISSING = object()


def _grid(lo: float, hi: float, step: float) -> range | list[float]:
    """The multiples of `step` inside [lo, hi]."""
    if isinstance(step, int):
        return range(int(lo), int(hi) + 1, step)
    return [i * step for i in range(round(lo / step), round(hi / step) + 1)]


def _bucket(value: Any, lo: float, hi: float, step: float) -> Any:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return value
    if isinstance(value, float) and not math.isfinite(value):
        return value
    if not lo <= value <= hi:
        return value
    return round(value / step) * step


class _DamageView:
    """Attribute view over the Damage record: whitelisted percent fields snap
    to the 10% grid, everything else passes through."""

    __slots__ = ("_obj",)

    def __init__(self, obj: Any) -> None:
        self._obj = obj

    def __getattr__(self, name: str) -> Any:
        value = getattr(self._obj, name)
        if name in _DAMAGE_ATTRS:
            return _bucket(value, *_DAMAGE_BOUNDS)
        return value


def quantize(slot: str, value: Any) -> Any:
    """Render-time bucket rounding for numeric `say` slots.

    Non-numeric, inf, nan and out-of-domain values pass through unchanged.
    -0.0 normalizes to 0.0. `damage` returns an attribute view so
    {damage.<part>} reads quantized percents."""
    if slot == "damage":
        return _DamageView(value)
    if isinstance(value, float) and value == 0.0:
        value = 0.0  # -0.0 -> 0.0
    bounds = _BUCKETS.get(slot)
    if bounds is None:
        return value
    return _bucket(value, *bounds)


def _render(value: Any, spec: str) -> str:
    """format_map-compatible rendering: bare float specs get _OneDecimal's
    one-decimal-with-trimmed-zero style (2.0 -> '2', 1.5 -> '1.5')."""
    if spec:
        return format(value, spec)
    if isinstance(value, float):
        text = f"{value:.1f}"
        return text[:-2] if text.endswith(".0") else text
    return str(value)


def _rendered(values: Iterable[Any], spec: str) -> tuple[str, ...] | None:
    try:
        return tuple(dict.fromkeys(_render(value, spec) for value in values))
    except (TypeError, ValueError):
        return None


def _resolve_threshold(thresholds: Mapping[str, Any], path: str) -> Any:
    node: Any = thresholds
    for part in path.split("."):
        if isinstance(node, Mapping) and part in node:
            node = node[part]
        else:
            return _MISSING
    return node


@cache
def _plan_domain() -> tuple[str, ...]:
    """plans.spoken() over every compound sequence of length 1-3."""
    return ("",) + tuple(
        sorted(
            _plan_spoken(
                StrategyPlan(
                    id="A",
                    kind="primary",
                    compounds=combo,
                    stop_laps=(),
                    window=(0, 0),
                    race_time_s=0.0,
                    delta_s=0.0,
                )
            )
            for length in (1, 2, 3)
            for combo in itertools.product(WORDS, repeat=length)
        )
    )


@cache
def _pace_domain() -> tuple[str, ...]:
    """pace_words() over the reachable delta range: engine/battle.py drops
    deltas beyond 1.5 s as non-pace."""
    grid = (-1.5 + i * 0.005 for i in range(601))
    return ("",) + tuple(sorted({pace_words(d) for d in grid} - {""}))


@cache
def _pace_self_domain() -> tuple[str, ...]:
    grid = (i * 0.01 for i in range(-6050, 6051))
    return tuple(sorted({pace_words_self(d) for d in grid}))


@cache
def _amount_domain() -> tuple[str, ...]:
    grid = (i * 0.01 for i in range(0, 6101))
    return ("",) + tuple(sorted({amount_words(d) for d in grid} - {""}))


@cache
def _lap_time_domain() -> tuple[str, ...]:
    """spoken_lap_time over whole seconds 65 s-125 s, covering realistic
    race lap times; out-of-range times render but stay volatile."""
    grid = range(65_000, 125_001, 1000)
    return ("?",) + tuple(sorted({spoken_lap_time(ms) for ms in grid}))


@cache
def _run_plan_why_domain() -> tuple[str, ...]:
    """run_plan_why over every Plan.reason plus confirm_push's "driver":
    ers 0-80 on the 5 % grid, each wheel x 90-140 on the 5-degree temp grid,
    5-60 minutes in 5-minute steps. Unhandled reasons render "" (already in the set)."""
    out = {
        run_plan_why(r, ers_pct=0.0, hot_wheel="", hot_temp_c=0.0, minutes_left=0.0)
        for r in ("", "ready", "safe", "fuel", "flag", "invalid", "driver")
    }
    out.update(
        run_plan_why("battery", ers_pct=ers, hot_wheel="", hot_temp_c=0.0, minutes_left=0.0)
        for ers in range(0, 81, 5)
    )
    out.update(
        run_plan_why("tyres", ers_pct=0.0, hot_wheel=w, hot_temp_c=t, minutes_left=0.0)
        for w in _WHEELS
        for t in range(90, 141, 5)
    )
    out.update(
        run_plan_why("time", ers_pct=0.0, hot_wheel="", hot_temp_c=0.0, minutes_left=m)
        for m in (*range(0, 5), *range(5, 61, 5))
    )
    return tuple(sorted(out))


def _pressure_pairs(thresholds: Mapping[str, Any]) -> tuple[tuple[float, float], ...]:
    """Every (low_c, high_c) pressure_window can produce under `thresholds`:
    one per mapped compound plus the unmapped-compound default (-1)."""
    cold_map = thresholds.get("tyre_inner_cold_by_compound_c", {})
    return tuple(sorted({pressure_window(thresholds, c) for c in (*cold_map, -1)}))


def _cool_hint_inputs(low: float, high: float) -> Iterable[tuple[float, ...]]:
    """A covering input set for cool_tyre_hint_text on the 5-degree temp
    grid: each wheel as strict hottest/coldest (covers both wheel branches)
    plus every all-in-window 4-tuple (covers the averaged form). Temps
    outside 40-160 still render but stay volatile."""
    grid = list(range(40, 161, 5))
    in_window = [t for t in grid if low <= t <= high]
    fill = in_window[0] if in_window else grid[0]
    for i in range(4):
        for t in grid:
            for other in (max(40, t - 5), min(160, t + 5), fill, t):
                yield tuple(float(t if j == i else other) for j in range(4))
    yield from itertools.product(in_window, repeat=4)


@cache
def _cool_hint_domain(pairs: tuple[tuple[float, float], ...]) -> tuple[str, ...]:
    """cool_tyre_hint_text over the covering input grid of
    _cool_hint_inputs, once per pressure_window pair the vocab's thresholds
    can produce."""
    out = {
        cool_tyre_hint_text(temps, low, high, _WHEELS)
        for low, high in pairs
        for temps in _cool_hint_inputs(low, high)
    }
    return tuple(sorted(out))


@cache
def _mistakes_domain() -> tuple[str, ...]:
    """mistakes_text over synthetic HotLaps: lock-ups 0-4, spins 0-2, the
    invalid flag, and a worst-sector loss in each sector ("under half a
    second" or 0.5 s steps to 10 s), gated at the mindset
    sector_loss_call_ms values {50, 100}. Counts or losses beyond these
    bounds still render but stay volatile."""
    ref = (20_000, 30_000, 25_000)
    losses_ms: list[int | None] = [None, 100, *range(500, 10_001, 500)]
    out = set()
    for lockups, spins, invalid in itertools.product(range(5), range(3), (False, True)):
        for sector in range(3):
            for loss_ms in losses_ms:
                mine = list(ref)
                if loss_ms is not None:
                    mine[sector] += loss_ms
                lap = HotLap(
                    sum(mine), mine[0], mine[1], mine[2], 64.0, 6.0, lockups, spins, invalid
                )
                for gate in (50.0, 100.0):
                    out.add(mistakes_text(lap, ref, sector_loss_call_ms=gate))
    return tuple(sorted(out))


@cache
def _pressure_domain() -> tuple[str, ...]:
    """pressure_text over synthetic PressureCalls: each corner absent,
    moving by a 0.2-grid delta within +-1.0 psi (covers the native
    0.2/0.4/0.8 steps), or limited at either range end. Larger deltas still
    render but stay volatile."""
    deltas = tuple(round(0.2 * i, 1) for i in range(-5, 6) if i)
    kinds: list[float | str | None] = [None, "min", "max", *deltas]
    order = tuple(corner for corner, _ in _PRESSURE_ORDER)
    names = dict(_PRESSURE_ORDER)
    out = set()
    for combo in itertools.product(kinds, repeat=4):
        calls = tuple(
            PressureCall(
                corner=corner,
                name=names[corner],
                avg_c=0.0,
                size="small",
                delta_psi=kind if isinstance(kind, float) else 0.0,
                target_psi=0.0,
                limited=kind in ("min", "max"),
                wanted_psi=-1.0 if kind == "min" else 1.0,
            )
            for corner, kind in zip(order, combo, strict=True)
            if kind is not None
        )
        out.add(pressure_text(calls))
    return tuple(sorted(out))


def domain(slot: str, spec: str, vocab: Vocab) -> tuple[str, ...] | None:
    """The strings `slot` can render to under `spec` ("" = bare spec), or
    None when the slot is volatile or unbounded."""
    if slot.startswith("th."):
        value = _resolve_threshold(vocab.thresholds, slot[3:])
        if value is _MISSING or isinstance(value, Mapping):
            return None
        return _rendered((value,), spec)
    if slot.startswith("damage."):
        attr = slot.partition(".")[2]
        if attr not in _DAMAGE_ATTRS:
            return None
        return _rendered(_grid(*_DAMAGE_BOUNDS), spec)
    if slot in _ENUMS:
        return _rendered(_ENUMS[slot], spec)
    if slot.endswith("_name"):
        return _rendered(vocab.drivers, spec)
    if slot in _INT_SETS:
        return _rendered(_INT_SETS[slot], spec)
    if slot in _INTS:
        return _rendered(range(_INTS[slot][0], _INTS[slot][1] + 1), spec)
    if slot in _BUCKETS:
        return _rendered(_grid(*_BUCKETS[slot]), spec)
    if slot in _PLAN_SLOTS:
        return _rendered(_plan_domain(), spec)
    if slot in _PACE_SLOTS:
        return _rendered(_pace_domain(), spec)
    if slot in _PACE_SELF_SLOTS:
        return _rendered(_pace_self_domain(), spec)
    if slot in _AMOUNT_SLOTS:
        return _rendered(_amount_domain(), spec)
    if slot in _LAP_TIME_SLOTS:
        return _rendered(_lap_time_domain(), spec)
    if slot in _RUN_WHY_SLOTS:
        return _rendered(_run_plan_why_domain(), spec)
    if slot in _COOL_HINT_SLOTS:
        return _rendered(_cool_hint_domain(_pressure_pairs(vocab.thresholds)), spec)
    if slot in _MISTAKES_SLOTS:
        return _rendered(_mistakes_domain(), spec)
    if slot in _PRESSURE_SLOTS:
        return _rendered(_pressure_domain(), spec)
    return None


def expand(template: str, priority: int, vocab: Vocab, *, cap: int = 500) -> list[tuple[str, int]]:
    """Cross-product of domain() over all fields of `template`.

    [] when any slot has no domain or the product exceeds `cap`. Plain
    templates (no fields) expand to themselves."""
    parts: list[str | tuple[str, ...]] = []
    choices: list[tuple[str, ...]] = []
    for literal, field_name, spec, conversion in _FORMATTER.parse(template):
        parts.append(literal)
        if field_name is None:
            continue
        if conversion is not None or (spec and "{" in spec):
            return []
        values = domain(field_name, spec or "", vocab)
        if not values:
            return []
        parts.append(values)
        choices.append(values)
    total = 1
    for values in choices:
        total *= len(values)
        if total > cap:
            return []
    out: list[tuple[str, int]] = []
    for combo in itertools.product(*choices):
        rendered = iter(combo)
        out.append(
            (
                "".join(piece if isinstance(piece, str) else next(rendered) for piece in parts),
                priority,
            )
        )
    return out
