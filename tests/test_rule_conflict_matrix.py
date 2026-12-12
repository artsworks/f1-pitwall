from __future__ import annotations

import pytest

from pitwall.config.loader import ConfigStore
from pitwall.rules.engine import RuleEngine
from tests.factories import make_snapshot


def _rules_by_id():
    settings = ConfigStore(isolated=True).current()
    return {r.id: r for r in settings.rules}, settings


@pytest.mark.parametrize(
    ("higher", "lower"),
    [
        ("puncture", "weather_box_now"),
        ("puncture", "rain_box_now"),
        ("puncture", "sc_escalated_box"),
        ("puncture", "box_now"),
        ("puncture", "box_in_n"),
        ("front_wing_lost_box", "weather_box_now"),
        ("front_wing_lost_box", "box_now"),
        ("penalty_serve_this_lap", "weather_box_now"),
        ("penalty_serve_this_lap", "box_now"),
        ("weather_box_now", "rain_box_now"),
        ("weather_box_now", "tyre_switch_slicks_traffic"),
        ("weather_box_now", "tyre_switch"),
        ("weather_box_now", "rain_follow_field"),
        ("weather_box_now", "weather_to_inter"),
        ("weather_box_now", "weather_to_wet"),
        ("weather_box_now", "sc_escalated_box"),
        ("weather_box_now", "box_now"),
        ("rain_box_now", "tyre_switch_slicks_traffic"),
        ("rain_box_now", "tyre_switch"),
        ("rain_box_now", "rain_follow_field"),
        ("tyre_switch_slicks_traffic", "tyre_switch"),
        ("tyre_switch_slicks_traffic", "rain_follow_field"),
        ("tyre_switch", "rain_follow_field"),
        ("rain_follow_field", "sc_escalated_box"),
        ("rain_follow_field", "box_now"),
        ("rain_follow_field", "pit_cancel_box"),
        ("sc_escalated_box", "box_now"),
        ("sc_escalated_box", "plan_sc_box"),
        ("sc_escalated_box", "overcut_stay_out"),
        ("sc_escalated_box", "overcut_defend"),
        ("box_now", "plan_sc_box"),
        ("box_now", "box_in_n"),
        ("box_now", "rain_stay_out"),
        ("pit_cancel_box", "sc_stay_out"),
        ("pit_cancel_box", "overcut_stay_out"),
        ("pit_cancel_box", "overcut_defend"),
        ("pit_cancel_box", "box_in_n"),
        ("sc_stay_out", "overcut_stay_out"),
        ("sc_stay_out", "overcut_defend"),
        ("sc_stay_out", "box_in_n"),
    ],
)
def test_phase1_transitive_supersedes(higher: str, lower: str) -> None:
    rules, _ = _rules_by_id()
    assert lower in rules[higher].supersedes


def test_phase1_box_now_does_not_supersede_overcut_stay_out() -> None:
    rules, _ = _rules_by_id()
    assert "overcut_stay_out" not in rules["box_now"].supersedes
    assert "plan_target_lap" not in rules


def test_phase1_cooldown_and_freeze_invariants() -> None:
    rules, _ = _rules_by_id()
    for stay_id in ("sc_stay_out", "overcut_stay_out", "overcut_defend"):
        assert rules[stay_id].cooldown_group != "pit"
    for weather_box_id in ("weather_box_now", "rain_box_now"):
        assert rules[weather_box_id].cooldown_group not in ("weather", "weather_forecast")
        assert "pit_decision_key" not in rules[weather_box_id].unchanged
    assert rules["rain_box_now"].cooldown_s == 30.0
    for forecast_id in ("weather_to_inter", "weather_to_wet", "weather_to_dry"):
        assert rules[forecast_id].cooldown_group == "weather_forecast"
    for pit_id in (
        "box_now",
        "cover_box",
        "overcut_stay_out",
        "overcut_defend",
        "plan_sc_box",
        "sc_escalated_box",
        "sc_stay_out",
        "pit_cancel_box",
        "box_in_n",
    ):
        assert "pit_decision_key" in rules[pit_id].unchanged


@pytest.mark.parametrize(
    "rule_id",
    [
        "tyre_life",
        "wear_front_left",
        "wear_front_right",
        "wear_rear_left",
        "wear_rear_right",
        "wear_fronts",
        "wear_rears",
        "tyre_overheat",
        "tyre_overheat_wet",
        "tyre_blister",
        "energy_over",
        "battle_manage",
        "battle_patience",
    ],
)
def test_phase1_in_lap_box_gating_and_practice_wear_preserved(rule_id: str) -> None:
    rules, settings = _rules_by_id()
    rule = rules[rule_id]
    assert "in_lap_box" in rule.suppress_when
    assert "box_now" in rule.resolved_by
    assert "weather_box_now" in rule.resolved_by

    if rule_id == "wear_front_left":
        engine = RuleEngine(
            settings.rules, thresholds=settings.thresholds, mode=settings.resolved_mindset()
        )
        practice_snap = make_snapshot(
            10.0,
            session_kind="practice",
            session_type=1,
            phase="racing",
            wear_hot_corner="front left",
            laps_remaining=5,
            pit_action="box",
            box_call_spoken_this_lap=True,
            _ages={"car_damage": 0.1, "lap_data": 0.1},
        )
        assert "wear_front_left" in {c.rule.id for c in engine.evaluate(practice_snap).candidates}


@pytest.mark.parametrize(
    ("higher", "lower"),
    [
        ("teammate_fight", "battle_attack"),
        ("teammate_fight_behind", "battle_defend"),
        ("teammate_fight_behind", "battle_let_by"),
        ("teammate_hold", "teammate_fight"),
        ("teammate_hold", "battle_attack"),
        ("three_to_go", "penalty_cost"),
        ("last_lap", "penalty_cost"),
        ("last_lap_attack", "battle_attack"),
        ("last_lap_attack", "battle_defend"),
        ("last_lap_attack", "battle_let_by"),
        ("last_lap_attack", "battle_patience"),
        ("last_lap_attack", "penalty_cost"),
        ("last_lap_defend", "battle_attack"),
        ("last_lap_defend", "battle_defend"),
        ("last_lap_defend", "battle_let_by"),
        ("last_lap_defend", "battle_patience"),
        ("last_lap_defend", "penalty_cost"),
    ],
)
def test_phase2_supersedes(higher: str, lower: str) -> None:
    rules, _ = _rules_by_id()
    assert lower in rules[higher].supersedes


def test_phase2_resolved_by_and_penalty_rearm_invariants() -> None:
    rules, _ = _rules_by_id()
    assert "last_lap_attack" in rules["battle_attack"].resolved_by
    assert {"teammate_fight_behind", "last_lap_defend"} <= set(rules["battle_defend"].resolved_by)
    assert {"teammate_fight_behind", "last_lap_defend"} <= set(rules["battle_let_by"].resolved_by)
    assert "teammate_behind" in rules["battle_let_by"].suppress_when
    assert "penalty_s" in rules["penalty_cost"].rearm_on_change
    assert not (
        {"three_to_go", "last_lap", "last_lap_attack", "last_lap_defend"}
        & set(rules["penalty_cost"].resolved_by)
    )


def test_phase2_penalty_last_lap_dedup_and_new_penalty_rearm() -> None:
    from pitwall.audio.dispatcher import Dispatcher
    from pitwall.clock import VirtualClock

    settings = ConfigStore(isolated=True).current()
    engine = RuleEngine(
        settings.rules, thresholds=settings.thresholds, mode=settings.resolved_mindset()
    )
    clock = VirtualClock(10.0)
    disp = Dispatcher(settings.policy, clock)

    # (a) Existing penalty at lap start: last_lap speaks penalty info and supersedes penalty_cost
    snap_start = make_snapshot(
        10.0,
        session_kind="race",
        phase="racing",
        total_laps=10,
        lap_num=10,
        laps_remaining=1,
        sector=0,
        position=3,
        penalty_s=5,
        penalty_position=4,
        penalty_margin_s=-1.2,
        penalty_threat_name="NORRIS",
        _ages={"lap_data": 0.1},
    )
    disp.submit(engine.evaluate(snap_start).candidates, snap_start)
    assert [d.rule_id for d in disp.drain(10.0)] == ["last_lap"]

    # (b) Plain last_lap at lap start, then a new penalty 10s later fires penalty_cost immediately
    engine2 = RuleEngine(
        settings.rules, thresholds=settings.thresholds, mode=settings.resolved_mindset()
    )
    clock2 = VirtualClock(10.0)
    disp2 = Dispatcher(settings.policy, clock2)
    snap_clean = make_snapshot(
        10.0,
        session_kind="race",
        phase="racing",
        total_laps=10,
        lap_num=10,
        laps_remaining=1,
        sector=0,
        position=3,
        penalty_s=0,
        penalty_position=3,
        _ages={"lap_data": 0.1},
    )
    disp2.submit(engine2.evaluate(snap_clean).candidates, snap_clean)
    assert [d.rule_id for d in disp2.drain(10.0)] == ["last_lap"]

    clock2.advance(10.0)
    snap_new_pen = make_snapshot(
        20.0,
        session_kind="race",
        phase="racing",
        total_laps=10,
        lap_num=10,
        laps_remaining=1,
        sector=1,
        position=3,
        penalty_s=5,
        penalty_position=4,
        penalty_margin_s=-1.2,
        penalty_threat_name="NORRIS",
        _ages={"lap_data": 0.1},
    )
    disp2.submit(engine2.evaluate(snap_new_pen).candidates, snap_new_pen)
    assert "penalty_cost" in [d.rule_id for d in disp2.drain(20.0)]
