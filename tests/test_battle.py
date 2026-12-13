"""Battle state, episodes, pass model and racecraft calls (docs/20 L3)."""

from __future__ import annotations

import dataclasses
import math
from pathlib import Path

import pytest

from pitwall.clock import VirtualClock
from pitwall.config.loader import ConfigStore
from pitwall.engine import build_engine
from pitwall.model.driver import DriverScale
from pitwall.rules.engine import RuleEngine
from pitwall.rules.expr import Predicate
from pitwall.server.app import strategy_payload
from pitwall.state.session import CarLap, Snapshot
from pitwall.store.db import Database
from pitwall.strategy.battle import (
    ATTACKING,
    CATCHING,
    DEFENDING,
    FREE,
    HOLD,
    MANAGING,
    PASS_COMPOUND,
    PASS_OT,
    THREAT,
    Battle,
    BattleInputs,
    BattleRates,
    BattleTracker,
    Episode,
    classify,
    shrink,
)

from .race_synth import RaceSpec
from .race_synth import replay_race as _replay
from .test_race_replay import _ids

TH: dict[str, object] = {}


def _inp(**kw: object) -> BattleInputs:
    base: dict[str, object] = {
        "now": 0.0,
        "lap_num": 10,
        "position": 5,
        "laps_remaining": 20,
        "ahead_idx": 1,
        "behind_idx": 2,
        "gap_ahead_s": 8.0,
        "gap_behind_s": 8.0,
        "trend_ahead_s": 0.0,
        "trend_behind_s": 0.0,
        "own_pace_ms": 90_000,
        "ahead_pace_ms": 90_000,
        "behind_pace_ms": 90_000,
        "own_age": 10,
        "ahead_age": 10,
        "behind_age": 10,
        "ahead_age_known": True,
        "behind_age_known": True,
        "overtake_active": False,
        "attack_gap_s": 1.0,
    }
    base.update(kw)
    return BattleInputs(**base)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("kw", "mode"),
    [
        ({}, FREE),
        ({"gap_behind_s": 0.8, "gap_ahead_s": 0.5}, DEFENDING),
        ({"gap_ahead_s": 0.9}, ATTACKING),
        ({"gap_ahead_s": 3.0, "ahead_pace_ms": 90_400}, CATCHING),
        ({"gap_ahead_s": 3.0, "trend_ahead_s": 0.5}, CATCHING),
        ({"gap_behind_s": 2.5, "behind_pace_ms": 89_500}, THREAT),
        ({"gap_ahead_s": 3.0, "gap_behind_s": 2.5}, MANAGING),
        # closing too slowly to reach him before the flag: manage, don't push
        ({"gap_ahead_s": 4.5, "ahead_pace_ms": 90_300, "laps_remaining": 5}, MANAGING),
        ({"gap_ahead_s": math.inf, "ahead_idx": -1}, FREE),
    ],
)
def test_classify(kw: dict[str, object], mode: str) -> None:
    assert classify(_inp(**kw), TH) == mode


@pytest.mark.parametrize(
    ("kw", "raw_pass_prob", "expected"),
    [
        ({}, None, FREE),
        ({"gap_ahead_s": 2.5, "ahead_pace_ms": 90_500}, None, CATCHING),
        ({"gap_ahead_s": 0.7}, None, ATTACKING),
        ({"gap_behind_s": 0.8}, None, DEFENDING),
        ({"gap_behind_s": 2.2, "behind_pace_ms": 89_500}, None, THREAT),
        ({"gap_ahead_s": 3.0, "gap_behind_s": 2.5}, None, MANAGING),
    ],
)
def test_classify_characterisation(
    kw: dict[str, object], raw_pass_prob: float | None, expected: str
) -> None:
    assert classify(_inp(**kw), TH, raw_pass_prob=raw_pass_prob) == expected


def test_tracker_marks_behind_changes_and_reset() -> None:
    tracker, rates = BattleTracker(), BattleRates()
    changed = [
        tracker.update(_inp(behind_idx=idx), TH, rates).behind_changed for idx in (4, 4, 5, 5, -1)
    ]
    assert changed == [True, False, True, False, False]

    tracker.reset()
    assert tracker.prev_behind_idx == -1
    assert tracker.update(_inp(behind_idx=4), TH, rates).behind_changed


def test_zero_closing_with_zero_minimum_rate_does_not_divide() -> None:
    thresholds = {"battle_closing_min_s": 0}
    assert classify(_inp(gap_ahead_s=3.0), thresholds) == MANAGING
    assert classify(_inp(gap_behind_s=2.5), thresholds) == MANAGING


def test_attack_hysteresis() -> None:
    inp = _inp(gap_ahead_s=1.2)
    assert classify(inp, TH) == MANAGING
    assert classify(inp, TH, prev=ATTACKING) == ATTACKING


def test_tracker_catch_laps_and_offsets() -> None:
    b = BattleTracker().update(
        _inp(gap_ahead_s=3.0, ahead_pace_ms=90_500, ahead_age=18), TH, BattleRates()
    )
    assert b.mode == CATCHING
    assert b.closing_ahead_s == 0.5
    assert b.catch_laps == 4.0
    assert b.tyre_offset_ahead == 8
    assert b.pass_prob == BattleRates().pass_no_overtake


def test_tracker_unknown_behind_age_does_not_create_fresh_tyre_offset() -> None:
    battle = BattleTracker().update(
        _inp(own_age=8, behind_age=0, behind_age_known=False), TH, BattleRates()
    )
    assert battle.tyre_offset_behind == 0
    assert not battle.tyre_known_behind


def test_tracker_known_zero_behind_age_has_fresh_tyre_offset() -> None:
    battle = BattleTracker().update(
        _inp(own_age=8, behind_age=0, behind_age_known=True), TH, BattleRates()
    )
    assert battle.tyre_offset_behind == -8
    assert battle.tyre_known_behind


def test_catch_and_chase_probabilities_use_gap_spread() -> None:
    rates = BattleRates(pass_overtake=0.73)
    spread = BattleTracker().update(
        _inp(gap_ahead_s=3.0, ahead_pace_ms=90_500, laps_remaining=10, closing_sd_s=0.2),
        TH,
        rates,
    )
    parity = BattleTracker().update(
        _inp(gap_ahead_s=6.0, ahead_pace_ms=90_500, laps_remaining=10, closing_sd_s=0.2),
        TH,
        rates,
    )
    deterministic_catch = BattleTracker().update(
        _inp(gap_ahead_s=3.0, ahead_pace_ms=90_500, laps_remaining=5), TH, rates
    )
    deterministic_miss = BattleTracker().update(
        _inp(gap_ahead_s=8.0, ahead_pace_ms=90_500, laps_remaining=5), TH, rates
    )

    assert spread.catch_prob == 1.0
    assert spread.chase_prob == 0.73
    assert parity.catch_prob == pytest.approx(0.5, abs=0.01)
    assert deterministic_catch.catch_prob == 1.0
    assert deterministic_catch.chase_prob == 0.73
    assert deterministic_miss.catch_prob == 0.0


@pytest.mark.parametrize(
    ("overtake_active", "confidence_factor", "pass_overtake", "expected_chase_rate"),
    [
        pytest.param(False, 1.0, 0.6, 0.6, id="neutral-without-overtake"),
        pytest.param(True, 0.7, 0.6, 0.42, id="low-confidence-overtake"),
        pytest.param(True, 0.7, 0.4, 0.0, id="scaled-rate-below-floor"),
    ],
)
def test_chase_probability_uses_confidence_scaled_overtake_rate(
    overtake_active: bool,
    confidence_factor: float,
    pass_overtake: float,
    expected_chase_rate: float,
) -> None:
    driver = DriverScale(pass_prob_min=0.30, confidence_factor=confidence_factor)
    rates = BattleRates(pass_overtake=pass_overtake, pass_no_overtake=0.25)
    battle = BattleTracker().update(
        _inp(
            gap_ahead_s=3.0,
            ahead_pace_ms=90_500,
            overtake_active=overtake_active,
            driver=driver,
        ),
        TH,
        rates,
    )

    assert battle.chase_prob == round(battle.catch_prob * expected_chase_rate, 2)


def test_overtake_now_uses_overtake_active_under_2026_regs() -> None:
    rates = BattleRates()
    close = _inp(gap_ahead_s=0.6, regulations_2026=True)
    assert BattleTracker().update(close, TH, rates).pass_prob == rates.pass_no_overtake
    active = dataclasses.replace(close, overtake_active=True)
    assert BattleTracker().update(active, TH, rates).pass_prob == rates.pass_overtake


def test_overtake_now_legacy_gap_fallback() -> None:
    rates = BattleRates()
    close = _inp(gap_ahead_s=0.6)
    assert BattleTracker().update(close, TH, rates).pass_prob == rates.pass_overtake
    far = _inp(gap_ahead_s=1.4)
    assert BattleTracker().update(far, TH, rates).pass_prob == rates.pass_no_overtake


def test_attack_episode_passed_and_encouragement_window() -> None:
    tr = BattleTracker()
    rates = BattleRates()
    tr.update(_inp(now=0.0, gap_ahead_s=0.8, overtake_active=True), TH, rates)
    # passed: P4, the old rival is now the car behind
    b = tr.update(
        _inp(now=12.0, position=4, ahead_idx=3, behind_idx=1, gap_ahead_s=6.0, gap_behind_s=2.0),
        TH,
        rates,
    )
    assert tr.drain() == [Episode("attack", 1, 10, 10, True, "passed")]
    assert b.result == "passed" and b.result_recent and b.result_rival_idx == 1
    late = tr.update(
        _inp(now=60.0, position=4, ahead_idx=3, behind_idx=1, gap_ahead_s=6.0), TH, rates
    )
    assert late.result == "" and not late.result_recent


def test_defend_episode_held_and_lost() -> None:
    tr = BattleTracker()
    tr.update(_inp(now=0.0, gap_behind_s=0.6), TH, BattleRates())
    tr.update(_inp(now=30.0, gap_behind_s=2.5), TH, BattleRates())
    assert [e.result for e in tr.drain()] == ["held"]
    tr.update(_inp(now=40.0, gap_behind_s=0.4), TH, BattleRates())
    tr.update(
        _inp(now=41.0, position=6, ahead_idx=2, behind_idx=4, gap_ahead_s=0.3), TH, BattleRates()
    )
    assert [e.result for e in tr.drain()] == ["lost"]


def _pos(**by_idx: int) -> tuple[int, ...]:
    out = [0] * 6
    for k, v in by_idx.items():
        out[int(k[1:])] = v
    return tuple(out)


def test_pass_while_defending_names_the_car_passed() -> None:
    tr, rates = BattleTracker(), BattleRates()
    th = {"battle_result_confirm_s": 3.0}
    # car 1 ahead within attack range, car 2 behind within defend range
    tr.update(
        _inp(now=0.0, gap_ahead_s=0.5, gap_behind_s=0.8, positions=_pos(c1=4, c2=6)), th, rates
    )
    passed = _inp(
        now=10.0,
        position=4,
        ahead_idx=3,
        behind_idx=1,
        gap_ahead_s=4.0,
        gap_behind_s=0.4,
        positions=_pos(c1=5, c2=6, c3=3),
    )
    assert tr.update(passed, th, rates).result == ""  # not confirmed yet
    b = tr.update(dataclasses.replace(passed, now=13.5), th, rates)
    assert (b.result, b.result_rival_idx) == ("passed", 1)
    # car 2 is still behind but no longer the car behind: no "held off" for him
    assert [(e.kind, e.rival_idx, e.result) for e in tr.drain()] == [
        ("defend", 2, "held"),
        ("attack", 1, "passed"),
    ]


def test_pass_swapped_straight_back_is_not_called() -> None:
    tr, rates = BattleTracker(), BattleRates()
    th = {"battle_result_confirm_s": 3.0}
    tr.update(_inp(now=0.0, gap_ahead_s=0.5, positions=_pos(c1=4)), th, rates)
    tr.update(
        _inp(
            now=5.0,
            position=4,
            ahead_idx=3,
            behind_idx=1,
            gap_ahead_s=3.0,
            gap_behind_s=0.2,
            positions=_pos(c1=5, c3=3),
        ),
        th,
        rates,
    )
    back = _inp(now=6.0, position=5, ahead_idx=1, gap_ahead_s=0.2, positions=_pos(c1=4))
    tr.update(back, th, rates)
    b = tr.update(dataclasses.replace(back, now=12.0), th, rates)
    assert b.result == "" and tr.drain() == []


def test_rival_pitting_is_not_a_result() -> None:
    tr, rates = BattleTracker(), BattleRates()
    tr.update(_inp(now=0.0, gap_behind_s=0.6), TH, rates)
    b = tr.update(_inp(now=30.0, behind_idx=4, gap_behind_s=6.0, pitting=frozenset({2})), TH, rates)
    assert b.result == "" and tr.drain() == []


def test_pending_pass_dropped_when_he_boxes() -> None:
    """Silverstone race L7: the car ahead was passed at 665.6 s, then entered the
    pit lane (pit_status 1) at 667.5 s, before the confirm at 670.2 s."""
    tr, rates = BattleTracker(), BattleRates()
    th = {"battle_result_confirm_s": 3.0}
    tr.update(_inp(now=0.0, gap_ahead_s=0.5, positions=_pos(c1=4)), th, rates)
    passed = _inp(
        now=10.0,
        position=4,
        ahead_idx=3,
        behind_idx=1,
        gap_ahead_s=4.0,
        gap_behind_s=0.4,
        positions=_pos(c1=5, c3=3),
    )
    assert tr.update(passed, th, rates).result == ""
    b = tr.update(dataclasses.replace(passed, now=13.5, pitting=frozenset({1})), th, rates)
    assert b.result == "" and tr.drain() == []


def test_short_failed_attack_not_learned() -> None:
    tr = BattleTracker()
    tr.update(_inp(now=0.0, gap_ahead_s=0.9), TH, BattleRates())
    tr.update(_inp(now=2.0, gap_ahead_s=3.0), TH, BattleRates())
    assert tr.drain() == []


def test_shrink() -> None:
    assert shrink(None, 0, 0.35, 4) == 0.35
    assert shrink(1.0, 4, 0.0, 4) == 0.5


def test_engine_folds_episodes_into_pass_model(tmp_path: Path) -> None:
    db = Database(":memory:")
    engine = build_engine(
        clock=VirtualClock(), sinks=[], db=db, decision_log_path=tmp_path / "d.jsonl"
    )
    snap = dataclasses.replace(Snapshot(now=0.0), track_id=7)
    prior = engine.battle_rates(7).pass_overtake
    for _ in range(4):
        engine.battle._persist_episode(snap, Episode("attack", 1, 3, 4, True, "passed"))
    p = db.get_param(7, PASS_COMPOUND, PASS_OT)
    assert p is not None and p.value == 1.0
    assert engine.battle_rates(7).pass_overtake > prior


def test_strategy_payload_battle() -> None:
    snap = dataclasses.replace(
        Snapshot(now=0.0),
        session_type=15,
        session_kind="race",
        race_phase="racing",
        lap_num=20,
        laps_remaining=30,
        battle_mode="catching",
        battle_catch_laps=4.0,
        battle_closing_ahead_s=0.5,
        battle_pass_prob=0.35,
    )
    s = strategy_payload(snap)
    assert s is not None
    assert s["battle"]["mode"] == "catching"
    assert s["battle"]["catch_laps"] == 4.0
    assert s["battle"]["threat_laps"] is None
    assert s["battle"]["result"] is None


def test_strategy_payload_rival_card() -> None:
    cars = [
        CarLap(last_lap_time_ms=90_000),
        CarLap(last_lap_time_ms=90_300, penalties=5, total_warnings=2),
    ]
    snap = dataclasses.replace(
        Snapshot(now=0.0),
        session_type=15,
        session_kind="race",
        race_phase="racing",
        rival_ahead_idx=1,
        rival_ahead_name="ALBON",
        gap_ahead_s=0.8,
        battle_pace_ahead="three tenths slower",
        player_last_lap_ms=90_000,
        cars=tuple(cars),
    )
    s = strategy_payload(snap)
    assert s is not None
    a = s["ahead"]
    assert a["pace_words"] == "three tenths slower"
    assert a["last_lap_ms"] == 90_300 and a["last_lap_delta_s"] == 0.3
    assert a["infringements"]["penalty_s"] == 5 and a["infringements"]["warnings"] == 2


@pytest.fixture(scope="module")
def battle_runs(tmp_path_factory: pytest.TempPathFactory):
    specs = {
        "attack": RaceSpec(laps=6, gap_ahead_s=0.8),
        "defend": RaceSpec(laps=6, gap_behind_s=0.7),
        "free": RaceSpec(laps=6, gap_ahead_s=12.0, gap_behind_s=12.0),
    }
    runs = {k: _replay(tmp_path_factory.mktemp(k), s) for k, s in specs.items()}
    let_by_spec = RaceSpec(
        laps=12,
        base_ms=12_000,
        compound=7,
        gap_behind_s=0.9,
        gap_behind_from_lap=(4, 0.5),
        extra={"car_status": {"cars": {0: {"tyres_age_laps": 10}, 2: {"tyres_age_laps": 2}}}},
    )
    seeded_db = Database(":memory:")
    seeded_db.set_param(7, PASS_COMPOUND, HOLD, 0.0, 12.0)
    runs["let_by"] = _replay(tmp_path_factory.mktemp("let_by"), let_by_spec, db=seeded_db)
    runs["let_by_prior"] = _replay(tmp_path_factory.mktemp("let_by_prior"), let_by_spec)
    return runs


@pytest.mark.replay
def test_replay_attack_call(battle_runs) -> None:
    calls, rows = battle_runs["attack"]
    assert "battle_attack" in _ids(calls)
    row = next(r for r in rows if r.get("rule_id") == "battle_attack" and r["outcome"] == "fired")
    assert row["inputs"]["battle_mode"] == "attacking"


@pytest.mark.replay
def test_replay_defend_call(battle_runs) -> None:
    calls, _ = battle_runs["defend"]
    assert "battle_defend" in _ids(calls)
    assert "battle_attack" not in _ids(calls)


@pytest.mark.replay
def test_replay_let_by_call_with_learned_hold_rate(battle_runs) -> None:
    calls, rows = battle_runs["let_by"]
    assert "battle_let_by" in _ids(calls)
    row = next(r for r in rows if r.get("rule_id") == "battle_let_by" and r["outcome"] == "fired")
    assert row["inputs"]["battle_hold_prob"] < 0.25
    assert row["inputs"]["battle_tyre_known_behind"] is True


@pytest.mark.replay
def test_replay_let_by_requires_learned_hold_rate(battle_runs) -> None:
    calls, _ = battle_runs["let_by_prior"]
    ids = _ids(calls)
    assert "battle_let_by" not in ids
    assert "battle_defend" in ids


def test_battle_defend_urgent_phrases_include_battery_and_tyre_info() -> None:
    def phrase_for_tyre_offset(offset: int) -> str:
        store = ConfigStore()
        settings = store.current()
        engine = RuleEngine(
            list(settings.rules),
            thresholds=settings.thresholds,
            mode=store.current().resolved_mindset(),
            staleness_s=settings.engine.staleness_s,
        )
        snapshot = Snapshot(
            now=0.0,
            session_kind="race",
            session_type=15,
            lap_num=5,
            phase="racing",
            rival_behind_name="NORRIS",
            gap_behind_s=0.5,
            battle_mode="defending",
            battle_closing_behind_s=0.3,
            battle_tyre_offset_behind=offset,
            battle_pace_behind="three tenths faster",
            ers_store_pct=42.0,
            _ages={"lap_data": 0.1},
        )
        candidates = engine.evaluate(snapshot).candidates
        return next(c.text for c in candidates if c.rule.defn.id == "battle_defend")

    assert "Battery" in phrase_for_tyre_offset(0)
    assert "older tyres" in phrase_for_tyre_offset(6)
    assert "fresher tyres" in phrase_for_tyre_offset(-6)


@pytest.mark.replay
def test_replay_free_air_is_quiet(battle_runs) -> None:
    calls, _ = battle_runs["free"]
    assert not {i for i in _ids(calls) if i and i.startswith("battle_")}


def test_repeated_swaps_become_one_fight_call() -> None:
    tr = BattleTracker()
    th = {"battle_swap_window_s": 120.0, "battle_swap_count": 3, "battle_scrap_count": 4}
    for t, res in ((0.0, "passed"), (20.0, "lost")):
        tr._announce(Episode("attack", 7, 10, 10, True, res), t, th)
        assert tr.result == res
    tr._announce(Episode("attack", 7, 11, 11, True, "passed"), 40.0, th)
    assert (tr.result, tr.result_rival) == ("swap_ahead", 7)
    tr._announce(Episode("defend", 7, 11, 11, True, "lost"), 60.0, th)
    assert tr.result == "swap_behind"
    tr._announce(Episode("attack", 7, 20, 20, True, "passed"), 500.0, th)
    assert tr.result == "passed"  # old swaps aged out


def test_swap_count_within_window() -> None:
    tr = BattleTracker()
    th = {"battle_swap_window_s": 120.0}
    for t in (0.0, 20.0, 40.0):
        tr._announce(Episode("attack", 7, 10, 10, True, "passed"), t, th)
    assert tr.swap_count(40.0, th) == 3
    assert tr.swap_count(130.0, th) == 2  # the 0 s swap aged out
    assert tr.swap_count(145.0, th) == 1


def test_engine_battle_swaps_land_on_snapshot(tmp_path: Path) -> None:
    engine = build_engine(clock=VirtualClock(), sinks=[], decision_log_path=tmp_path / "d.jsonl")
    engine.battle.battle_tracker._announce(
        Episode("attack", 1, 3, 4, True, "passed"),
        0.0,
        {"battle_swap_window_s": 120.0},
    )
    snap = dataclasses.replace(Snapshot(now=10.0), session_kind="race", race_phase="racing")
    assert engine.battle._battle(snap).battle_swaps == 1


def test_engine_does_not_defend_against_rival_in_pit_lane(tmp_path: Path) -> None:
    engine = build_engine(clock=VirtualClock(), sinks=[], decision_log_path=tmp_path / "d.jsonl")
    received: list[BattleInputs] = []

    class CaptureTracker:
        def update(self, inp: BattleInputs, _th, _rates) -> Battle:
            received.append(inp)
            return Battle()

        def drain(self) -> list[Episode]:
            return []

        def swap_count(self, _now: float, _th: object) -> int:
            return 0

    engine.battle.battle_tracker = CaptureTracker()  # type: ignore[assignment]
    snap = dataclasses.replace(
        Snapshot(now=10.0),
        session_kind="race",
        race_phase="racing",
        rival_behind_idx=2,
        gap_behind_s=0.7,
        rival_behind_in_pit_lane=True,
    )
    engine.battle._battle(snap)

    assert received[0].behind_idx == -1
    assert received[0].gap_behind_s == math.inf


def test_swaps_with_several_cars_are_a_scrap() -> None:
    tr = BattleTracker()
    th = {"battle_swap_window_s": 120.0, "battle_swap_count": 3, "battle_scrap_count": 4}
    for t, (rival, res) in enumerate(((3, "passed"), (4, "lost"), (3, "lost"), (5, "passed"))):
        tr._announce(Episode("attack", rival, 10, 10, False, res), t * 10.0, th)
    assert tr.result == "scrap"


@pytest.mark.replay
def test_replay_ct2_attack_episode_logs_overtake(tmp_path: Path) -> None:
    spec = RaceSpec(
        laps=5,
        base_ms=30_000,
        ct2=True,
        gap_ahead_s=0.5,
        overtake_detect_m=2000,
        gap_ahead_from_lap=(4, 3.0),
    )
    _, rows = _replay(tmp_path, spec)
    episodes = [r for r in rows if r.get("outcome") == "battle" and r["kind"] == "attack"]
    assert episodes and all(r["overtake"] is True for r in episodes)
    assert all("drs" not in r for r in episodes)


def test_driver_scaled_pass_prob_floor_gates_battle_attack() -> None:
    from pitwall.config.models import resolve_mindset
    from pitwall.model.driver import advice_scale

    settings = ConfigStore().current()
    th = settings.thresholds
    aggr = resolve_mindset(settings.mindsets, "aggressive")
    rates = BattleRates(pass_overtake=0.25, pass_no_overtake=0.25, hold=0.7)

    low_drv = advice_scale(0.3, 0.8, th, aggr, source="track")
    high_drv = advice_scale(0.9, 1.0, th, aggr, source="track")

    low_wide = BattleTracker().update(
        _inp(
            gap_ahead_s=1.2,
            attack_gap_s=1.5,
            overtake_active=True,
            pass_prob_min=low_drv.pass_prob_min,
            driver=low_drv,
        ),
        th,
        rates,
    )
    high_wide = BattleTracker().update(
        _inp(
            gap_ahead_s=1.2,
            attack_gap_s=1.5,
            overtake_active=True,
            pass_prob_min=high_drv.pass_prob_min,
            driver=high_drv,
        ),
        th,
        rates,
    )
    assert low_wide.mode != ATTACKING
    assert high_wide.mode == ATTACKING
    assert low_wide.attack_pass_prob < float(th["battle_attack_prob_min"])
    assert high_wide.attack_pass_prob >= float(th["battle_attack_prob_min"])


@pytest.mark.parametrize(("floor", "attack_prob"), [(0.20, 0.35), (0.30, 0.25)])
def test_attack_probability_keeps_raw_outcome_score(floor: float, attack_prob: float) -> None:
    settings = ConfigStore().current()
    battle = BattleTracker().update(
        _inp(
            gap_ahead_s=0.5,
            driver=DriverScale(pass_prob_min=floor, confidence_factor=1.0),
        ),
        settings.thresholds,
        BattleRates(pass_overtake=0.25, pass_no_overtake=0.25, hold=0.7),
    )
    assert battle.pass_prob == 0.25
    assert battle.attack_pass_prob == attack_prob
    rule = next(rule for rule in settings.rules if rule.id == "battle_attack")
    assert rule.outcome_score == "battle_pass_prob * 2 - 1"
    assert (
        Predicate(rule.outcome_score)(
            {
                "battle_pass_prob": battle.pass_prob,
                "battle_attack_pass_prob": battle.attack_pass_prob,
            }
        )
        == -0.5
    )


@pytest.mark.parametrize(
    ("kw", "rates", "expected"),
    [
        # F1 26: overtake_available keeps ATTACKING stable across braking zones
        (
            {
                "gap_ahead_s": 0.6,
                "gap_behind_s": 0.7,
                "ahead_pace_ms": 90_300,
                "regulations_2026": True,
                "overtake_available": True,
            },
            BattleRates(pass_overtake=0.7, pass_no_overtake=0.2),
            ATTACKING,
        ),
        # No overtake or closing <= 0 -> DEFENDING
        (
            {
                "gap_ahead_s": 0.6,
                "gap_behind_s": 0.7,
                "ahead_pace_ms": 90_000,
                "regulations_2026": True,
                "overtake_available": True,
            },
            BattleRates(pass_overtake=0.7, pass_no_overtake=0.2),
            DEFENDING,
        ),
        # Driver-scaled pass_prob_min below base_floor elevates eff_pass -> ATTACKING
        (
            {
                "gap_ahead_s": 0.6,
                "gap_behind_s": 0.7,
                "ahead_pace_ms": 90_300,
                "regulations_2026": True,
                "overtake_active": True,
                "driver": DriverScale(pass_prob_min=0.20, confidence_factor=1.0),
            },
            BattleRates(pass_overtake=0.25, pass_no_overtake=0.25),
            ATTACKING,
        ),
        # Low pass probability -> DEFENDING (no dead zone)
        (
            {
                "gap_ahead_s": 0.6,
                "gap_behind_s": 0.7,
                "ahead_pace_ms": 90_300,
                "regulations_2026": True,
                "overtake_active": True,
            },
            BattleRates(pass_overtake=0.2, pass_no_overtake=0.2),
            DEFENDING,
        ),
    ],
)
def test_three_car_train_attack_vs_defend(
    kw: dict[str, object], rates: BattleRates, expected: str
) -> None:
    battle = BattleTracker().update(_inp(**kw), TH, rates)
    assert battle.mode == expected
    assert classify(_inp(gap_ahead_s=0.6, gap_behind_s=0.7), TH, raw_pass_prob=None) == DEFENDING


@pytest.mark.parametrize(
    ("kw", "ahead_off", "behind_off"),
    [
        # Car ahead owes a stop or has a penalty -> road_ahead_adjusted_gap_s > 0
        ({"road_ahead_adjusted_gap_s": 12.0}, True, False),
        # Car behind has already stopped (0 owed vs 1 owed by player)
        ({"player_stops_owed": 1, "road_behind_stops_owed": 0}, False, True),
        # Player carries a time penalty (equal stops owed): never rival_behind_off_strategy
        (
            {
                "player_stops_owed": 0,
                "road_behind_stops_owed": 0,
                "road_behind_adjusted_gap_s": -4.0,
            },
            False,
            False,
        ),
    ],
)
def test_off_strategy_signals_and_player_penalty_guard(
    kw: dict[str, object], ahead_off: bool, behind_off: bool
) -> None:
    battle = BattleTracker().update(_inp(**kw), TH, BattleRates())
    assert battle.rival_ahead_off_strategy is ahead_off
    assert battle.rival_behind_off_strategy is behind_off


def test_off_strategy_rule_phrasing_and_sync() -> None:
    from tests.factories import make_snapshot

    settings = ConfigStore(isolated=True).current()
    engine = RuleEngine(
        settings.rules, thresholds=settings.thresholds, mode=settings.resolved_mindset()
    )
    attack_snap = make_snapshot(
        10.0,
        session_kind="race",
        phase="racing",
        lap_num=5,
        sector=1,
        laps_remaining=10,
        battle_mode="attacking",
        battle_attack_pass_prob=0.7,
        rival_ahead_name="NORRIS",
        gap_ahead_s=0.6,
        rival_ahead_off_strategy=True,
        _ages={"lap_data": 0.1},
    )
    attack_cand = next(
        c for c in engine.evaluate(attack_snap).candidates if c.rule.id == "battle_attack"
    )
    assert "not in our race" in attack_cand.text or "isn't in our race" in attack_cand.text

    defend_closing = make_snapshot(
        10.0,
        session_kind="race",
        phase="racing",
        lap_num=5,
        sector=1,
        laps_remaining=10,
        battle_mode="defending",
        rival_behind_name="LECLERC",
        gap_behind_s=0.6,
        rival_behind_off_strategy=True,
        battle_closing_behind_s=0.4,
        _ages={"lap_data": 0.1},
    )
    closing_ids = {c.rule.id: c.text for c in engine.evaluate(defend_closing).candidates}
    assert "battle_let_by" in closing_ids and "battle_defend" not in closing_ids
    assert (
        "already stopped" in closing_ids["battle_let_by"]
        or "off strategy" in closing_ids["battle_let_by"]
    )

    defend_holding = make_snapshot(
        10.0,
        session_kind="race",
        phase="racing",
        lap_num=5,
        sector=1,
        laps_remaining=10,
        battle_mode="defending",
        rival_behind_name="LECLERC",
        gap_behind_s=0.6,
        rival_behind_off_strategy=True,
        battle_closing_behind_s=0.0,
        _ages={"lap_data": 0.1},
    )
    holding_ids = {c.rule.id for c in engine.evaluate(defend_holding).candidates}
    assert "battle_defend" in holding_ids and "battle_let_by" not in holding_ids
