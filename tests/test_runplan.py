from __future__ import annotations

import asyncio
import json
import math
import os
from pathlib import Path

import pytest

from pitwall.clock import VirtualClock
from pitwall.config.loader import ConfigStore
from pitwall.engine import build_engine, run_replay
from pitwall.metrics import Metrics
from pitwall.protocol.enums import DriverStatus
from pitwall.protocol.layouts import Corners
from pitwall.rules.engine import RuleEngine
from pitwall.server.app import quali_payload, state_payload
from pitwall.state.quali import quali_margin_ms
from pitwall.state.runplan import COOL, HOT, HotLap, Plan, RunTracker, mistakes_text, run_plan
from pitwall.state.session import SessionState, Snapshot

from .race_synth import RaceSpec, qualifying_stream
from .synth import write_packet_stream

PUSH = Plan("push", "ready")


def _plan(**kw: object) -> Plan:
    base: dict[str, object] = {
        "margin_ms": -500,
        "margin_kind": "cut",
        "safe_margin_ms": 1000,
        "ers_pct": 60.0,
        "ers_min_pct": 20.0,
        "hottest_c": 98.0,
        "tyre_hot_c": 104.0,
        "time_left_s": 600.0,
        "cool_lap_s": 98.0,
        "fuel_laps": 10.0,
    }
    base.update(kw)
    return run_plan(**base)  # type: ignore[arg-type]


def test_run_plan_decisions() -> None:
    assert _plan() == Plan("push", "ready")
    assert _plan(ers_pct=2.0) == Plan("cool", "battery")
    assert _plan(hottest_c=105.0) == Plan("cool", "tyres")
    assert _plan(margin_ms=1200) == Plan("box", "safe")
    assert _plan(margin_ms=1200, margin_kind="pole") == Plan("box", "safe")
    assert _plan(ers_pct=2.0, time_left_s=60.0) == Plan("push_now", "time")
    assert _plan(ers_pct=2.0, fuel_laps=2.5) == Plan("push_now", "fuel")
    assert _plan(fuel_laps=1.5) == Plan("box", "fuel")
    assert _plan(time_left_s=0.0) == Plan("box", "flag")
    # unknown margin (no field times yet) is never "safe"
    assert _plan(margin_ms=0, margin_kind="", ers_pct=5.0) == Plan("cool", "battery")


def test_incomplete_quali_margin_does_not_plan_box_safe() -> None:
    field = [81_000, 79_000, 79_500, 80_000, 80_500, 81_500, 82_000, 82_500, 82_800, 82_900]
    field.extend([0] * 6)
    margin_ms, margin_kind = quali_margin_ms(field, 0, 16, 6, {5: 15, 6: 10, 7: 0})
    assert margin_ms < 0 and margin_kind == "cut"
    assert _plan(margin_ms=margin_ms, margin_kind=margin_kind) != Plan("box", "safe")


def test_mistakes_text() -> None:
    lap = HotLap(76_200, 20_700, 39_800, 15_700, 64.0, 6.0, 2, 1, True)
    assert mistakes_text(lap, (19_200, 39_700, 15_600)) == (
        "2 lock-ups, a spin, lap invalid, 1.5 lost in sector 1 to your best"
    )
    clean = HotLap(75_400, 19_200, 39_700, 15_650, 50.0, 2.0, 0, 0, False)
    assert mistakes_text(clean, (19_200, 39_700, 15_600)) == ""
    assert (
        mistakes_text(clean, (19_200, 39_700, 15_600), sector_loss_call_ms=50.0)
        == "under half a second lost in sector 3 to your best"
    )

    lap_vs_theo = HotLap(75_400, 19_200, 39_700, 15_600, 50.0, 2.0, 0, 0, False)
    best_lap_s = (19_200, 39_700, 15_600)
    theo_best_s = (19_200, 39_500, 15_600)
    settings = ConfigStore().current()
    bal_mode = settings.resolved_mindset()
    aggr_mode = {**bal_mode, **settings.mindsets["aggressive"]}
    assert (
        mistakes_text(lap_vs_theo, best_lap_s, theoretical_best_s=theo_best_s, mode=bal_mode) == ""
    )
    assert (
        mistakes_text(lap_vs_theo, best_lap_s, theoretical_best_s=theo_best_s, mode=aggr_mode)
        == "under half a second lost in sector 2 to your best"
    )


@pytest.mark.parametrize(
    ("sectors", "gate_ms", "expected"),
    [
        pytest.param(
            (20_050, 40_000, 15_000),
            50,
            "under half a second lost in sector 1 to your best",
            id="50-ms-loss-at-gate",
        ),
        pytest.param(
            (20_030, 40_000, 15_000),
            20,
            "under half a second lost in sector 1 to your best",
            id="30-ms-loss",
        ),
        pytest.param(
            (19_970, 39_970, 14_970),
            -50,
            "",
            id="all-sectors-faster",
        ),
        pytest.param(
            (20_140, 40_000, 15_000),
            100,
            "under half a second lost in sector 1 to your best",
            id="140-ms-loss",
        ),
    ],
)
def test_mistakes_text_small_loss_not_overstated(
    sectors: tuple[int, int, int], gate_ms: float, expected: str
) -> None:
    best = (20_000, 40_000, 15_000)
    lap = HotLap(
        sum(sectors),
        sectors[0],
        sectors[1],
        sectors[2],
        50.0,
        2.0,
        0,
        0,
        False,
    )

    assert mistakes_text(lap, best, sector_loss_call_ms=gate_ms) == expected


def _feed(
    rt: RunTracker,
    t: float,
    ms: int,
    dist: float,
    sector: int,
    *,
    s1: int = 0,
    ers: float = 50.0,
    plan: Plan = PUSH,
    phase: str = "flying",
    best_s1: int = 20_000,
    throttle: float = 0.0,
    invalid: bool = False,
    extend_cool: bool = False,
    fuel_short: bool = False,
    fuel_cool_short: bool = False,
) -> HotLap | None:
    return rt.update(
        t=t,
        phase=phase,
        lap_time_ms=ms,
        lap_distance=dist,
        sector=sector,
        sector1_ms=s1,
        sector2_ms=0,
        invalid=invalid,
        ers_pct=ers,
        lockups=0,
        spins=0,
        best_s1_ms=best_s1,
        cool_pace_pct=10.0,
        decide=lambda: plan,
        throttle=throttle,
        extend_cool=extend_cool,
        fuel_short=fuel_short,
        fuel_cool_short=fuel_cool_short,
    )


def test_run_tracker_hot_cool_transitions() -> None:
    rt = RunTracker()
    _feed(rt, 0.0, 0, 100.0, 0, phase="out_lap")
    assert rt.kind == "out"
    _feed(rt, 1.0, 100, 10.0, 0)
    assert rt.kind == HOT and rt.crossings == 1
    _feed(rt, 60.0, 75_000, 5000.0, 2)
    done = _feed(rt, 61.0, 50, 5.0, 0, ers=3.0, plan=Plan("cool", "battery"))
    assert done is not None and done.lap_time_ms == 75_000 and done.ers_end_pct == 3.0
    assert rt.kind == COOL and rt.plan == Plan("cool", "battery") and rt.crossings == 2
    # driver ignores the plan and pushes through sector 1: back to a hot lap
    _feed(rt, 70.0, 20_000, 1500.0, 0)
    _feed(rt, 71.0, 20_500, 1600.0, 1, s1=20_400)
    assert rt.kind == HOT
    # next lap: plan says push but sector 1 is slow -> driver is cooling
    _feed(rt, 130.0, 75_000, 5000.0, 2)
    _feed(rt, 131.0, 50, 5.0, 0)
    _feed(rt, 160.0, 26_000, 1600.0, 1, s1=25_000)
    assert rt.kind == COOL
    # a cool lap ending produces no HotLap and the next lap starts hot
    _feed(rt, 230.0, 100_000, 5000.0, 2)
    assert _feed(rt, 231.0, 50, 5.0, 0) is None
    assert rt.kind == HOT and rt.plan == Plan("", "")
    _feed(rt, 300.0, 0, 50.0, 0, phase="in_lap")
    assert rt.kind == ""


def test_run_tracker_carries_track_limits_into_next_lap() -> None:
    rt = RunTracker()
    _feed(rt, 0.0, 0, 100.0, 0, phase="out_lap")
    _feed(rt, 1.0, 100, 10.0, 0)
    assert rt.kind == HOT
    # cut in sector 3: this lap and the next are invalid, the flag stays set over the line
    rt.update(
        t=60.0,
        phase="flying",
        lap_time_ms=70_000,
        lap_distance=4100.0,
        sector=2,
        sector1_ms=0,
        sector2_ms=0,
        invalid=True,
        ers_pct=40.0,
        lockups=0,
        spins=0,
        best_s1_ms=20_000,
        cool_pace_pct=10.0,
        decide=lambda: PUSH,
    )
    done = rt.update(
        t=64.0,
        phase="flying",
        lap_time_ms=50,
        lap_distance=5.0,
        sector=0,
        sector1_ms=0,
        sector2_ms=0,
        invalid=True,
        ers_pct=40.0,
        lockups=0,
        spins=0,
        best_s1_ms=20_000,
        cool_pace_pct=10.0,
        decide=lambda: PUSH,
    )
    assert done is not None and done.invalid
    assert rt.plan == Plan("cool", "invalid") and rt.kind == COOL and rt.next_lap_invalid
    # the flag clears at the next line: back to the plan
    _feed(rt, 130.0, 70_000, 4100.0, 2)
    assert _feed(rt, 131.0, 50, 5.0, 0) is None
    assert rt.kind == HOT and not rt.next_lap_invalid
    # a lap deleted mid-lap that clears before the line carries nothing
    rt2 = RunTracker()
    _feed(rt2, 0.0, 0, 100.0, 0, phase="out_lap")
    _feed(rt2, 1.0, 100, 10.0, 0)
    rt2.update(
        t=30.0,
        phase="flying",
        lap_time_ms=30_000,
        lap_distance=2000.0,
        sector=1,
        sector1_ms=0,
        sector2_ms=0,
        invalid=True,
        ers_pct=40.0,
        lockups=0,
        spins=0,
        best_s1_ms=20_000,
        cool_pace_pct=10.0,
        decide=lambda: PUSH,
    )
    done = _feed(rt2, 64.0, 50, 5.0, 0)
    assert done is not None and done.invalid and rt2.plan == PUSH and not rt2.next_lap_invalid


@pytest.mark.parametrize(
    ("fuel_cool_short", "expected_plan"),
    [
        (True, Plan("box", "fuel")),
        (False, Plan("cool", "invalid")),
    ],
)
def test_run_tracker_invalid_hot_lap_reserves_cool_and_hot_fuel(
    fuel_cool_short: bool, expected_plan: Plan
) -> None:
    rt = RunTracker()
    _feed(rt, 0.0, 0, 100.0, 0, phase="out_lap")
    _feed(rt, 1.0, 100, 10.0, 0)
    _feed(rt, 60.0, 70_000, 4100.0, 2)
    _feed(rt, 64.0, 50, 5.0, 0, invalid=True, fuel_cool_short=fuel_cool_short)
    assert rt.plan == expected_plan


def test_run_tracker_ignores_flashback() -> None:
    rt = RunTracker()
    _feed(rt, 0.0, 0, 100.0, 0, phase="out_lap")
    _feed(rt, 1.0, 100, 10.0, 0)
    _feed(rt, 40.0, 40_000, 3000.0, 1)
    rt.note_rewind()
    assert _feed(rt, 41.0, 30_000, 300.0, 1) is None
    assert rt.crossings == 1


def test_run_tracker_full_throttle_share_resets_each_lap() -> None:
    rt = RunTracker()
    _feed(rt, 0.0, 0, 100.0, 0, phase="out_lap")
    _feed(rt, 1.0, 100, 10.0, 0, throttle=1.0)
    _feed(rt, 2.0, 200, 200.0, 0, throttle=0.0)
    _feed(rt, 3.0, 15_000, 700.0, 1, throttle=1.0)
    assert rt.full_throttle_share == pytest.approx(0.5)

    _feed(rt, 60.0, 90_000, 4200.0, 2)
    _feed(rt, 61.0, 50, 5.0, 0, plan=Plan("cool", "battery"), throttle=0.0)
    _feed(rt, 62.0, 200, 200.0, 0, throttle=0.0)
    assert rt.full_throttle_share == 0.0


def test_run_tracker_confirm_push_and_hold_cool() -> None:
    rt = RunTracker()
    rt.kind = COOL
    rt.plan = Plan("cool", "battery")
    rt.confirm_push()
    assert rt.kind == HOT
    assert rt.plan == Plan("push", "driver")

    rt.kind = HOT
    rt.plan = Plan("push", "ready")
    rt.confirm_push()
    assert rt.kind == HOT
    assert rt.plan == Plan("push", "ready")

    rt.kind = COOL
    rt.plan = Plan("cool", "battery")
    rt.hold_cool()
    _feed(rt, 1.0, 14_000, 500.0, 0)
    _feed(rt, 2.0, 20_000, 1200.0, 1, s1=18_000)
    assert rt.kind == COOL
    assert rt.plan == Plan("cool", "battery")


def _push_suspect(
    *,
    distance: float = 500.0,
    current_lap_time_ms: int = 10_500,
    ers_deploy_mode: int = 2,
    cool_held: bool = False,
) -> bool:
    settings = ConfigStore().current()
    thresholds = dict(settings.thresholds)
    thresholds.update(
        cool_pace_pct=10.0,
        cool_push_check_m=400.0,
        cool_push_throttle_share=0.4,
        ers_recharge_mode=0,
    )
    state = SessionState(thresholds=thresholds)
    state.track_length_m = 4294.0
    state.lap_distance = distance
    state.current_lap_time_ms = current_lap_time_ms
    state.ers_deploy_mode = ers_deploy_mode
    for i, throttle in enumerate((1.0, 1.0, 0.0, 0.0, 1.0)):
        _feed(state.run, float(i + 1), 100 * (i + 1), 100.0 + i, 0, throttle=throttle)
    state.run.kind = COOL
    state.run.plan = Plan("cool", "battery")
    state.run.cool_held = cool_held
    view = state._cool_view(
        0.0,
        "qualifying",
        "flying",
        92_000,
        Corners(90.0, 90.0, 90.0, 90.0),
    )
    return bool(view["cool_push_suspect"])


def test_cool_push_suspect_uses_pace_throttle_and_recharge_gates() -> None:
    assert _push_suspect()
    assert not _push_suspect(ers_deploy_mode=0)
    assert not _push_suspect(current_lap_time_ms=15_000)
    assert not _push_suspect(cool_held=True)
    assert not _push_suspect(distance=399.0)


def _cool_state() -> SessionState:
    state = SessionState(thresholds=ConfigStore().current().thresholds)
    state.session_type = 5
    state.driver_status = DriverStatus.FLYING_LAP
    state.lap_num = 3
    state.track_length_m = 4294.0
    state.lap_distance = 500.0
    state.current_lap_time_ms = 10_500
    state.ers_deploy_mode = 2
    state._best_laps[0] = 92_000
    state.run.kind = COOL
    state.run.plan = Plan("cool", "battery")
    return state


def test_answer_push_check_updates_snapshot_and_quali_payload() -> None:
    settings = ConfigStore().current()
    state = _cool_state()
    assert state.snapshot(1.0).cool_lap

    state.answer_push_check(True)
    snapshot = state.snapshot(2.0)
    assert not snapshot.cool_lap
    assert snapshot.run_plan == "push"
    assert snapshot.run_plan_reason == "driver"
    payload = state_payload(snapshot, settings=settings, metrics=Metrics(), quiet=False)
    assert "cool" not in payload["quali"]

    state = _cool_state()
    state.answer_push_check(False)
    assert state.snapshot(1.0).cool_lap
    assert state.run.cool_held


def _rules(**mode: object) -> RuleEngine:
    settings = ConfigStore().current()
    return RuleEngine(list(settings.rules), thresholds=settings.thresholds, mode=mode)


def _qsnap(**kw: object) -> Snapshot:
    base: dict[str, object] = {
        "now": 0.0,
        "session_kind": "qualifying",
        "session_type": 5,
        "lap_num": 3,
        "phase": "flying",
        "_ages": {k: 0.1 for k in ("lap_data", "car_status", "car_telemetry", "session_history")},
    }
    base.update(kw)
    return Snapshot(**base)  # type: ignore[arg-type]


def _ids(snap: Snapshot) -> dict[str, str]:
    return {c.rule.defn.id: c.text for c in _rules().evaluate(snap).candidates}


def test_plan_rules_at_the_line() -> None:
    ids = _ids(
        _qsnap(
            sector=0,
            run_plan="cool",
            run_plan_reason="battery",
            run_plan_why="Battery's 2",
            ers_store_pct=2.0,
        )
    )
    assert "plan_cool" in ids and ids["plan_cool"].startswith("Battery's 2.")
    ids = _ids(
        _qsnap(
            sector=0,
            run_plan="push_now",
            run_plan_reason="time",
            run_plan_why="2 minutes left",
            ers_store_pct=4.0,
        )
    )
    assert "plan_push_now" in ids
    ids = _ids(_qsnap(sector=0, run_plan="box", run_plan_reason="safe", quali_margin_s=1.3))
    assert "plan_box_safe" in ids and "plan_box" not in ids
    ids = _ids(
        _qsnap(
            sector=0,
            run_plan="cool",
            run_plan_reason="invalid",
            run_plan_why="Next lap's gone too, track limits",
            next_lap_invalid=True,
        )
    )
    assert "next_lap_invalid" in ids and "plan_cool" not in ids
    assert ids["next_lap_invalid"].startswith(("Next lap's gone too", "That one's deleted"))
    assert not {k for k in _ids(_qsnap(sector=1, run_plan="cool")) if k.startswith("plan_")}


def test_cool_lap_coaching_rules() -> None:
    cool = {
        "cool_lap": True,
        "run_lap_kind": "cool",
        "run_plan": "cool",
        "track_length_m": 4300.0,
        "lap_distance": 1000.0,
        "ers_store_pct": 40.0,
        "fuel_for_hot_lap": True,
    }
    # plan_cool already said "recharge"; the separate reminder is for driver-initiated cools
    assert "cool_recharge" not in _ids(_qsnap(sector=0, **cool))
    assert "cool_recharge" in _ids(_qsnap(sector=0, cool_lap=True, run_plan="push"))
    # recharge is deploy mode 0; the check nags only once the cool lap is under way
    assert "cool_recharge_check" in _ids(_qsnap(cool_elapsed_s=30.0, ers_deploy_mode=2, **cool))
    assert "cool_recharge_check" not in _ids(_qsnap(cool_elapsed_s=5.0, ers_deploy_mode=2, **cool))
    assert "cool_recharge_check" not in _ids(_qsnap(cool_elapsed_s=30.0, ers_deploy_mode=0, **cool))
    # battery full or inside the hot-lap prep zone: no nag (Q1/Q3 recordings, 6 Oct)
    full = {**cool, "ers_store_pct": 100.0}
    assert "cool_recharge_check" not in _ids(_qsnap(cool_elapsed_s=30.0, ers_deploy_mode=1, **full))
    late = {**cool, "lap_distance": 4050.0}
    assert "cool_recharge_check" not in _ids(_qsnap(cool_elapsed_s=80.0, ers_deploy_mode=3, **late))
    # a queued reminder drops once either gate closes
    nag = next(
        c
        for c in _rules()
        .evaluate(_qsnap(cool_elapsed_s=30.0, ers_deploy_mode=2, **cool))
        .candidates
        if c.rule.defn.id == "cool_recharge_check"
    )
    assert nag.still_true(_qsnap(cool_elapsed_s=40.0, ers_deploy_mode=2, **cool))
    assert not nag.still_true(_qsnap(cool_elapsed_s=40.0, ers_deploy_mode=2, **full))
    assert not nag.still_true(_qsnap(cool_elapsed_s=40.0, ers_deploy_mode=2, **late))
    ids = _ids(
        _qsnap(
            sector=1,
            pole_gap_ms=2_200,
            pole_gap_s=2.2,
            pole_worst_sector=2,
            pole_worst_sector_s=1.9,
            last_hot_mistakes="a lock-up",
            cool_tyre_hint="tyres fine",
            **cool,
        )
    )
    assert {"cool_status", "cool_vs_pole", "cool_mistakes"} <= set(ids)

    assert ids["cool_vs_pole"] in (
        "2.0 to pole. Most in sector 2, 2.0",
        "2.0 to pole. Sector 2, 2.0",
    )
    ids = _ids(
        _qsnap(
            sector=1,
            pole_gap_ms=402,
            pole_gap_s=0.4,
            pole_worst_sector=2,
            pole_worst_sector_s=1.0,
            **cool,
        )
    )
    assert "cool_vs_pole" not in ids
    assert ids["cool_vs_pole_split"] in (
        "0.4 to pole. Sector 2 costs 1.0, you gain elsewhere",
        "0.4 to pole. Lose 1.0 in sector 2, gain some back",
    )
    assert "cool_car_behind" in _ids(_qsnap(hot_car_behind_s=2.0, **cool))
    assert "cool_car_behind" not in _ids(_qsnap(hot_car_behind_s=math.inf, **cool))
    ids = _ids(_qsnap(cool_prep=True, tyre_inner_front_c=96.0, **cool))
    assert "cool_hot_mode" in ids and "cool_status" not in ids


def test_cool_push_rule_suppresses_recharge_check_and_plan_push() -> None:
    cool = {
        "cool_lap": True,
        "run_lap_kind": "cool",
        "run_plan": "cool",
        "run_plan_reason": "battery",
        "sector": 0,
        "cool_push_suspect": True,
        "cool_elapsed_s": 30.0,
        "ers_deploy_mode": 2,
        "ers_store_pct": 40.0,
        "track_length_m": 4300.0,
        "lap_distance": 1000.0,
    }
    ids = _ids(_qsnap(**cool))
    assert "cool_push_check" in ids
    assert "cool_recharge_check" not in ids
    assert "plan_push" not in _ids(_qsnap(sector=0, run_plan="push", run_plan_reason="driver"))


def test_cool_hot_mode_requires_fuel_for_hot_lap() -> None:
    ids = _ids(_qsnap(cool_prep=True, fuel_for_hot_lap=False))
    assert "cool_hot_mode" not in ids
    ids = _ids(_qsnap(cool_prep=True, fuel_for_hot_lap=True))
    assert "cool_hot_mode" in ids


def test_lap_deleted_requires_fuel_for_cool_and_hot_lap() -> None:
    base = {
        "run_lap_kind": "hot",
        "current_lap_invalid": True,
        "time_for_cool_and_hot": True,
        "fuel_for_hot_lap": True,
    }
    assert "lap_deleted" not in _ids(_qsnap(fuel_for_cool_and_hot=False, **base))
    assert "lap_deleted" in _ids(_qsnap(fuel_for_cool_and_hot=True, **base))


def test_cool_payload_swaps_layout() -> None:
    settings = ConfigStore().current()

    def payload(**kw: object) -> dict[str, object]:
        p = state_payload(_qsnap(**kw), settings=settings, metrics=Metrics(), quiet=False)
        q = p["quali"]
        assert isinstance(q, dict)
        return q

    q = payload(
        cool_lap=True,
        run_plan="cool",
        run_plan_reason="battery",
        ers_store_pct=12.0,
        track_length_m=5000.0,
        dist_to_hot_mode_m=1800.0,
        tyre_inner_ema_fast=Corners(90.0, 105.0, 92.0, 93.0),
        pole_gap_ms=2_000,
        pole_sector_gaps_ms=(100, 1_700, 200),
        hot_car_behind_s=math.inf,
    )
    cool = q["cool"]
    assert isinstance(cool, dict)
    assert cool["ers_pct"] == 12.0 and cool["dist_to_hot_m"] == 1800.0
    assert cool["ers_min_pct"] == 40 and cool["window_c"] == [88, 102]
    assert cool["pole"] == {
        "driver": None,
        "gap_ms": 2_000,
        "sector_gaps_ms": [100, 1_700, 200],
        "sectors_ms": [0, 0, 0],
        "pole_sectors_ms": [0, 0, 0],
        "worst_sector": None,
    }
    assert cool["car_behind_s"] is None and cool["mistakes"] is None
    assert cool["fuel_need_laps"] == settings.thresholds["fuel_push_need_laps"]
    assert q["plan"] == {"plan": "cool", "reason": "battery"}
    # hot-lap-mode point reached: normal layout returns
    assert "cool" not in payload(cool_lap=True, cool_prep=True, run_plan="cool")
    assert "cool" not in payload(cool_lap=False)


def test_cool_fuel_need_follows_push_threshold() -> None:
    snap = _qsnap(
        cool_lap=True,
        run_plan="cool",
        run_plan_reason="battery",
        ers_store_pct=12.0,
        track_length_m=5000.0,
        dist_to_hot_mode_m=1800.0,
        tyre_inner_ema_fast=Corners(90.0, 105.0, 92.0, 93.0),
    )
    cool = quali_payload(snap, {"fuel_push_need_laps": 0.9})["cool"]
    assert isinstance(cool, dict)
    assert cool["fuel_need_laps"] == 0.9


Q1 = Path(os.environ.get("PITWALL_Q1_RECORDING", "~/recordings/q1.f1bin.zst")).expanduser()


@pytest.mark.skipif(not Q1.exists(), reason="set PITWALL_Q1_RECORDING to a real Q1 recording")
def test_q1_recording_run_plan(tmp_path: Path) -> None:
    import asyncio
    import json

    from pitwall.clock import VirtualClock
    from pitwall.engine import build_engine, run_replay

    log = tmp_path / "d.jsonl"
    engine = build_engine(clock=VirtualClock(), decision_log_path=log)
    asyncio.run(run_replay(Q1, engine, None))
    fired = [
        d["rule_id"]
        for d in map(json.loads, log.read_text().splitlines())
        if d.get("outcome") == "fired" and str(d.get("rule_id", "")).startswith("plan_")
    ]
    # Q1 run 1 (2026-09-25): battery 31% after lap 1, then 2% and 6% at the line
    assert fired[:3] == ["plan_push", "plan_cool", "plan_cool"]


def test_wet_compound_lowers_battery_floor() -> None:
    thresholds = {
        "cool_ers_min_pct": 40,
        "cool_wet_ers_min_pct": 20,
        "cool_ers_need_max_pct": 70,
    }
    st = SessionState(thresholds=thresholds)
    st.run.last_hot = HotLap(84_104, 21_460, 44_257, 18_387, 47.4, 37.5, 0, 0, False)
    st.tyre_compound = 17
    assert st._ers_need_pct() == 40.0
    st.tyre_compound = 7
    assert st._ers_need_pct() == 20.0
    st.tyre_compound = 8
    assert st._ers_need_pct() == 20.0
    # the learned raise still applies on a wet compound
    st.tyre_compound = 7
    st.run.last_hot = HotLap(84_104, 21_460, 44_257, 18_387, 60.0, 30.0, 0, 0, False, compound=7)
    assert st._ers_need_pct() == 30.0
    # Brazil wet quali: 37.5% at the line, hottest carcass 74.5 vs 84
    assert _plan(ers_pct=37.5, ers_min_pct=20.0, hottest_c=74.5, tyre_hot_c=84.0) == PUSH
    assert _plan(ers_pct=37.5, ers_min_pct=40.0, hottest_c=74.5, tyre_hot_c=84.0) == Plan(
        "cool", "battery"
    )


def test_tyre_change_drops_other_compound_battery_use() -> None:
    thresholds = {
        "cool_ers_min_pct": 40,
        "cool_wet_ers_min_pct": 20,
        "cool_ers_need_max_pct": 70,
    }
    st = SessionState(thresholds=thresholds)
    st.session_time_left = 600.0
    st.fuel_remaining_laps = 10.0

    # a dry hot lap that spent 45% must not block pushing on inters
    st.run.last_hot = HotLap(84_104, 21_460, 44_257, 18_387, 80.0, 35.0, 0, 0, False, compound=17)
    st.tyre_compound = 7
    st.ers_store_pct = 30.0
    assert st._decide_plan() == Plan("push", "ready")

    # a wet hot lap that spent 50% must not raise the need on slicks
    st.run.last_hot = HotLap(84_104, 21_460, 44_257, 18_387, 80.0, 30.0, 0, 0, False, compound=7)
    st.tyre_compound = 17
    st.ers_store_pct = 45.0
    assert st._decide_plan() == Plan("push", "ready")
    st.ers_store_pct = 35.0
    assert st._decide_plan() == Plan("cool", "battery")

    # same compound: the learned 45 still applies
    st.run.last_hot = HotLap(84_104, 21_460, 44_257, 18_387, 80.0, 35.0, 0, 0, False, compound=17)
    st.tyre_compound = 17
    st.ers_store_pct = 42.0
    assert st._decide_plan() == Plan("cool", "battery")


WET_Q = Path(os.environ.get("PITWALL_WET_Q_RECORDING", "~/recordings/wet_q.f1bin.zst")).expanduser()
Q2_THROUGH_RAW = os.environ.get("PITWALL_Q2_THROUGH_RECORDING")
Q2_THROUGH = Path(Q2_THROUGH_RAW).expanduser() if Q2_THROUGH_RAW else None


@pytest.mark.skipif(
    not WET_Q.exists(), reason="set PITWALL_WET_Q_RECORDING to a real wet quali recording"
)
def test_wet_q_recording_run_plan(tmp_path: Path) -> None:
    import asyncio
    import json

    from pitwall.clock import VirtualClock
    from pitwall.engine import build_engine, run_replay

    log = tmp_path / "d.jsonl"
    engine = build_engine(clock=VirtualClock(), decision_log_path=log)
    asyncio.run(run_replay(WET_Q, engine, None))
    fired = [
        d["rule_id"]
        for d in map(json.loads, log.read_text().splitlines())
        if d.get("outcome") == "fired" and str(d.get("rule_id", "")).startswith("plan_")
    ]
    # Brazil wet quali on inters (2026-10-13): battery 37.5% and 34.5% at the
    # line, laps spent 9.9% and 3.0%
    assert fired[:2] == ["plan_push", "plan_push"]


@pytest.mark.slow
@pytest.mark.skipif(
    Q2_THROUGH is None or not Q2_THROUGH.exists(),
    reason="set PITWALL_Q2_THROUGH_RECORDING to the Q2 recording",
)
def test_q2_recording_does_not_call_through_early(tmp_path: Path) -> None:
    import asyncio
    import json

    from pitwall.clock import VirtualClock
    from pitwall.engine import build_engine, run_replay

    assert Q2_THROUGH is not None
    log = tmp_path / "q2-through.jsonl"
    engine = build_engine(
        clock=VirtualClock(),
        sinks=[],
        decision_log_path=log,
    )
    asyncio.run(run_replay(Q2_THROUGH, engine, None))
    engine.dispatcher.log.flush()
    rows = [json.loads(line) for line in log.read_text().splitlines()]
    assert not any(
        row.get("rule_id") == "quali_through" and row.get("outcome") in {"queued", "fired"}
        for row in rows
    )


def _replay_rows(tmp_path: Path, spec: RaceSpec) -> list[dict[str, object]]:
    recording = write_packet_stream(tmp_path / "quali.f1bin", qualifying_stream(spec))
    log = tmp_path / "decisions.jsonl"
    engine = build_engine(clock=VirtualClock(), sinks=[], decision_log_path=log)
    asyncio.run(run_replay(recording, engine, None))
    engine.dispatcher.log.flush()
    return [json.loads(line) for line in log.read_text().splitlines() if line]


def _battery_spec(battery_pct: tuple[float, ...], **overrides: object) -> RaceSpec:
    """Out lap, then flying laps; battery in percent of the 4 MJ store, per lap."""
    fields: dict[str, object] = {
        "laps": len(battery_pct),
        "session_type": 5,
        "base_ms": 90_000,
        "deg_ms": 0,
        "dt": 0.25,
        "lap_timer": True,
        "session_time_left_s": 600,
        "ers_store_by_lap": tuple(pct * 40_000.0 for pct in battery_pct),
        "extra_by_lap": {
            1: {"lap_data": {"cars": {0: {"driver_status": 3}}}},
            2: {"lap_data": {"cars": {0: {"driver_status": 1}}}},
        },
    }
    fields.update(overrides)
    return RaceSpec(**fields)  # type: ignore[arg-type]


def test_synthetic_q1_battery_profile_run_plan(tmp_path: Path) -> None:
    # Q1 run 1 (2026-09-25): battery 2% and 6% at the line after the 31% read
    rows = _replay_rows(tmp_path, _battery_spec((10.0, 60.0, 31.0, 2.0, 6.0, 6.0)))
    fired = [
        row["rule_id"]
        for row in rows
        if row.get("outcome") == "fired" and str(row.get("rule_id", "")).startswith("plan_")
    ]
    assert fired[:3] == ["plan_push", "plan_cool", "plan_cool"]


def test_synthetic_wet_quali_battery_profile_run_plan(tmp_path: Path) -> None:
    # Brazil wet quali on inters (2026-10-13): battery 37.5% and 34.5% at the line
    spec = _battery_spec((10.0, 37.5, 34.5, 34.5), compound=7, tyre_inner_profile=(74.5,) * 4)
    rows = _replay_rows(tmp_path, spec)
    fired = [
        row["rule_id"]
        for row in rows
        if row.get("outcome") == "fired" and str(row.get("rule_id", "")).startswith("plan_")
    ]
    assert fired[:2] == ["plan_push", "plan_push"]


def test_synthetic_q2_does_not_call_through_early(tmp_path: Path) -> None:
    # Early Q2 with the best lap 0.5 s inside the 10th place cut-off (fix in 0a12b2b)
    spec = RaceSpec(
        laps=2,
        session_type=6,
        base_ms=81_000,
        deg_ms=0,
        dt=0.25,
        session_time_left_s=600,
        qualifying_field_best_ms=(
            80_500,
            80_600,
            80_700,
            80_800,
            80_900,
            81_500,
            82_000,
            82_100,
            82_200,
            82_300,
            82_400,
            82_500,
        ),
        positions_by_lap=((9, 8, 10, 1),) * 2,
        player_history=True,
        extra_by_lap={1: {"lap_data": {"cars": {0: {"driver_status": 1}}}}},
    )
    rows = _replay_rows(tmp_path, spec)
    assert not any(
        row.get("rule_id") == "quali_through" and row.get("outcome") in {"queued", "fired"}
        for row in rows
    )


def test_run_tracker_extends_cool_lap() -> None:
    rt = RunTracker()
    _feed(rt, 0.0, 0, 100.0, 0, phase="out_lap")
    _feed(rt, 1.0, 100, 10.0, 0)
    _feed(rt, 60.0, 75_000, 5000.0, 2)
    _feed(rt, 61.0, 50, 5.0, 0, ers=0.0, plan=Plan("cool", "battery"))
    assert rt.kind == COOL
    _feed(rt, 150.0, 90_000, 5000.0, 2)
    rt.update(
        t=151.0,
        phase="flying",
        lap_time_ms=50,
        lap_distance=5.0,
        sector=0,
        sector1_ms=0,
        sector2_ms=0,
        invalid=False,
        ers_pct=34.0,
        lockups=0,
        spins=0,
        best_s1_ms=0,
        cool_pace_pct=10.0,
        decide=lambda: Plan("push", "ready"),
        extend_cool=True,
    )
    assert rt.kind == COOL and rt.plan == Plan("cool", "battery")


def _cool_run() -> RunTracker:
    rt = RunTracker()
    _feed(rt, 0.0, 0, 100.0, 0, phase="out_lap")
    _feed(rt, 1.0, 100, 10.0, 0)
    _feed(rt, 60.0, 75_000, 5000.0, 2)
    _feed(rt, 61.0, 50, 5.0, 0, plan=Plan("cool", "battery"))
    _feed(rt, 150.0, 100_000, 5000.0, 2)
    assert rt.kind == COOL
    return rt


@pytest.mark.parametrize(
    ("fuel_short", "extend_cool", "expected_plan", "expected_kind"),
    [
        (True, False, Plan("box", "fuel"), HOT),
        (True, True, Plan("box", "fuel"), HOT),
        (False, False, Plan("", ""), HOT),
        (False, True, Plan("cool", "battery"), COOL),
    ],
)
def test_run_tracker_cool_crossing_respects_fuel_gate(
    fuel_short: bool,
    extend_cool: bool,
    expected_plan: Plan,
    expected_kind: str,
) -> None:
    rt = _cool_run()
    _feed(
        rt,
        151.0,
        50,
        5.0,
        0,
        fuel_short=fuel_short,
        extend_cool=extend_cool,
    )
    assert rt.plan == expected_plan and rt.kind == expected_kind


def test_run_tracker_fuel_box_survives_invalid_new_lap() -> None:
    rt = _cool_run()
    _feed(rt, 151.0, 50, 5.0, 0, fuel_short=True, invalid=True)
    assert rt.plan == Plan("box", "fuel")
    assert rt.kind == HOT and rt.next_lap_invalid


def test_fuel_thresholds_configurable() -> None:
    thresholds = ConfigStore(isolated=True).current().thresholds
    fuel_push_laps = float(thresholds["fuel_push_need_laps"])
    fuel_cool_laps = float(thresholds["fuel_cool_need_laps"])
    assert fuel_push_laps >= 1.01

    # Brazil short-quali recording: at 1.0 lap, do not start a hot lap.
    assert _plan(
        fuel_laps=1.0,
        fuel_push_laps=fuel_push_laps,
        fuel_cool_laps=fuel_cool_laps,
    ) == Plan("box", "fuel")
    # Brazil short-quali recording: 0.976 laps at 3866 m projects below the threshold.
    assert _plan(
        ers_pct=0.0,
        fuel_laps=0.976,
        fuel_push_laps=fuel_push_laps,
        fuel_cool_laps=fuel_cool_laps,
    ) == Plan("box", "fuel")

    # Q2 recording: 2.84 laps at the line was enough for cool + hot + in.
    assert _plan(ers_pct=0.0, fuel_laps=2.84, fuel_cool_laps=2.2) == Plan("cool", "battery")
    assert _plan(ers_pct=0.0, fuel_laps=2.0, fuel_cool_laps=2.2) == Plan("push_now", "fuel")


def test_run_tracker_flag_first_set_at_the_line_cools_the_new_lap_only() -> None:
    rt = RunTracker()
    _feed(rt, 0.0, 0, 100.0, 0, phase="out_lap")
    _feed(rt, 1.0, 100, 10.0, 0)
    assert rt.kind == HOT
    _feed(rt, 60.0, 70_000, 4100.0, 2)
    # clean lap, then the first tick of the next lap already carries a cut
    done = rt.update(
        t=64.0,
        phase="flying",
        lap_time_ms=50,
        lap_distance=5.0,
        sector=0,
        sector1_ms=0,
        sector2_ms=0,
        invalid=True,
        ers_pct=40.0,
        lockups=0,
        spins=0,
        best_s1_ms=20_000,
        cool_pace_pct=10.0,
        decide=lambda: PUSH,
    )
    assert done is not None and not done.invalid
    assert rt.plan == Plan("cool", "invalid")
    assert rt.kind == COOL
    assert rt.next_lap_invalid
    # the cool lap completes clean and the next lap is a normal push
    _feed(rt, 120.0, 70_000, 4100.0, 2)
    done = rt.update(
        t=130.0,
        phase="flying",
        lap_time_ms=40,
        lap_distance=4.0,
        sector=0,
        sector1_ms=0,
        sector2_ms=0,
        invalid=False,
        ers_pct=40.0,
        lockups=0,
        spins=0,
        best_s1_ms=20_000,
        cool_pace_pct=10.0,
        decide=lambda: PUSH,
    )
    assert done is None
    assert rt.plan == Plan("", "")
    assert rt.kind == HOT
    assert not rt.next_lap_invalid


@pytest.mark.parametrize("mistake", ["a spin", "lap invalid"])
def test_cool_mistakes_fires_with_zero_sector_gate(mistake: str) -> None:
    snap = _qsnap(
        sector=1,
        cool_lap=True,
        run_lap_kind="cool",
        run_plan="cool",
        track_length_m=4300.0,
        lap_distance=1000.0,
        last_hot_mistakes=mistake,
    )
    cands = _rules(sector_loss_call_ms=0).evaluate(snap).candidates
    assert "cool_mistakes" in {c.rule.defn.id for c in cands}


def test_abort_lap_is_silent_on_a_cool_lap() -> None:
    abort = {"abort_advised": True, "abort_deficit_s": 5.6}
    assert "abort_lap" in _ids(_qsnap(run_lap_kind="hot", **abort))
    assert "abort_lap" not in _ids(_qsnap(cool_lap=True, run_lap_kind="cool", **abort))


def test_cool_hot_mode_is_silent_when_through() -> None:
    prep = {"cool_lap": True, "cool_prep": True, "fuel_for_hot_lap": True}
    assert "cool_hot_mode" in _ids(_qsnap(**prep))
    assert "cool_hot_mode" not in _ids(_qsnap(quali_through=True, **prep))
