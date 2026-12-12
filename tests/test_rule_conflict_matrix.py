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
