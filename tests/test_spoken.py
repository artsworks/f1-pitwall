import math

import pytest

from pitwall.rules.spoken import domain, expand, extract_bounds, make_vocab, quantize

VOCAB = make_vocab(
    drivers=("VERSTAPPEN", "PÉREZ", "NORRIS"),
    thresholds={"track_limits_flag_warnings": 3},
)


def test_quantize_gap_bucket_fixed_point() -> None:
    assert quantize("gap_ahead_s", 0.2) == 0.2
    assert quantize("gap_ahead_s", 0.3) == 0.3
    assert quantize("gap_ahead_s", 0.9) == 0.9
    assert quantize("gap_ahead_s", 1.24) == 1.2
    assert quantize("gap_ahead_s", 1.26) == 1.3
    assert quantize("gap_ahead_s", 0.04) == 0.04


def test_quantize_passthrough() -> None:
    # Out of domain, inf, nan and non-numeric values pass through unchanged.
    assert quantize("gap_ahead_s", 16.3) == 16.3
    assert quantize("gap_ahead_s", math.inf) == math.inf
    assert quantize("gap_ahead_s", -math.inf) == -math.inf
    assert math.isnan(quantize("gap_ahead_s", math.nan))
    assert quantize("rival_ahead_name", "VERSTAPPEN") == "VERSTAPPEN"
    assert quantize("gap_ahead_s", True) is True
    assert quantize("unknown_slot", 1.23) == 1.23


def test_quantize_negative_zero() -> None:
    quantized = quantize("gap_ahead_s", -0.0)
    assert quantized == 0.0
    assert math.copysign(1.0, quantized) > 0
    assert math.copysign(1.0, quantize("no_such_slot", -0.0)) > 0


def test_quantize_signed_slots() -> None:
    assert quantize("penalty_margin_s", -2.7) == -2.5
    assert quantize("safety_car_delta_s", -0.6) == -0.5
    assert quantize("safety_car_delta_s", 0.2) == 0.2
    assert quantize("penalty_margin_s", -61.0) == -61.0


def test_quantize_int_slots_noop() -> None:
    assert quantize("position", 7) == 7


def test_quantize_damage_view() -> None:
    from pitwall.state.session import Damage

    view = quantize("damage", Damage(front_left_wing=34, drs_fault=1))
    assert view.front_left_wing == 40
    assert view.drs_fault == 1  # flags are not percent-bucketed


@pytest.mark.parametrize(
    ("slot", "member", "absent"),
    [
        ("coldest_tyre", "rear left", "rear-left"),
        ("brake_temp_corner", "Rear left", "rear left"),
        ("puncture_corner", "front right", "front-right"),
        ("lockup_wheel", "front left", "front-left"),
        ("pu_wear_component", "MGU-K", "MGUK"),
        ("penalty_kind_text", "drive-through", "drive_through"),
        ("penalty_unserved_text", "stop-go", "stop_go"),
        ("contact_damage", "front left wing", "front-left-wing"),
        ("tyre_switch_to", "inters", "inter"),
        ("crossover_to", "wets", "wet"),
        ("rain_box_tyre", "wets", "slicks"),
        ("field_wet_tyre", "inters", "slicks"),
        ("plan_next_compound", "medium", "mediums"),
        ("teammate_compound_name", "soft", "softs"),
        ("active_plan", "B", "F"),
        ("plan_switched_from", "C", "F"),
        ("setup_call_reason", "rears locking on entry", "rears locking"),
        ("count_word", "seven", "eleven"),
    ],
)
def test_domain_enums(slot: str, member: str, absent: str) -> None:
    words = domain(slot, "", VOCAB)
    assert words is not None
    assert member in words
    assert absent not in words


def test_domain_name_slots_use_drivers() -> None:
    words = domain("rival_ahead_name", "", VOCAB)
    assert words == ("VERSTAPPEN", "PÉREZ", "NORRIS")
    assert domain("teammate_compound_name", "", VOCAB) is not None  # enum, not a driver
    assert domain("track_name", "", VOCAB) is None


def test_domain_numeric() -> None:
    gaps = domain("gap_ahead_s", ".1f", VOCAB)
    assert gaps is not None
    assert "0.1" in gaps and "0.5" in gaps and "1.0" in gaps and "15.0" in gaps
    assert "0.0" not in gaps and "15.5" not in gaps
    gains = domain("pit_plan_gain_s", ".1f", VOCAB)
    assert gains is not None and "0.0" not in gains and "0.5" in gains
    margins = domain("penalty_margin_s", ".1f", VOCAB)
    assert margins is not None
    assert "-2.5" in margins and "-15.0" in margins
    sc = domain("safety_car_delta_s", ".1f", VOCAB)
    assert sc is not None and "-0.5" in sc and "0.0" not in sc and "0.5" not in sc
    pcts = domain("ers_store_pct", ".0f", VOCAB)
    assert pcts == tuple(str(n) for n in range(0, 101, 20))
    temps = domain("brake_max_c", ".0f", VOCAB)
    assert temps is not None and "1000" in temps and "200" in temps
    hot_brakes = domain("brake_temp_max_c", ".0f", VOCAB)
    assert hot_brakes is not None and "1000" in hot_brakes and "950" not in hot_brakes


def test_domain_bare_float_matches_one_decimal() -> None:
    # Bare specs render like _OneDecimal: 2.0 -> "2", 1.5 -> "1.5".
    words = domain("gap_ahead_s", "", VOCAB)
    assert words is not None
    assert "2" in words and "2.0" not in words
    assert "1.5" in words and "2.5" in words


def test_domain_ints() -> None:
    positions = domain("position", "", VOCAB)
    assert positions == tuple(str(n) for n in range(1, 23))
    sectors = domain("pole_worst_sector", "", VOCAB)
    assert sectors == ("1", "2", "3")
    assert domain("track_warning_count", ".0f", VOCAB) == tuple(str(n) for n in range(1, 6))
    rain = domain("rain_onset_min", "", VOCAB)
    assert rain == ("1", "2", "3", "4", "5", "10", "15")
    assert "51" not in rain
    for slot in ("puncture_corner", "rain_box_tyre", "pit_cancel"):
        assert "" not in (domain(slot, "", VOCAB) or ())


def test_domain_threshold_constant() -> None:
    assert domain("th.track_limits_flag_warnings", ".0f", VOCAB) == ("3",)
    assert domain("th.missing_key", ".0f", VOCAB) is None
    assert domain("th.track_limits_flag_warnings", "", VOCAB) == ("3",)


def test_domain_damage_attributes() -> None:
    words = domain("damage.front_left_wing", "", VOCAB)
    assert words == tuple(str(n) for n in range(0, 101, 20))
    assert domain("damage.drs_fault", "", VOCAB) is None


def test_domain_composite_plan_spoken() -> None:
    for slot in ("plan_spoken", "plan_b_spoken", "plan_c_spoken"):
        words = domain(slot, "", VOCAB)
        assert words is not None and len(words) == 156
        assert "no stop, medium to the end" in words
        assert "one stop, medium then hard" in words
        assert "two stop, soft then medium then hard" in words


def test_domain_composite_pace() -> None:
    ahead = domain("battle_pace_ahead", "", VOCAB)
    behind = domain("battle_pace_behind", "", VOCAB)
    assert ahead == behind
    assert ahead is not None
    for member in ("", "on the same pace", "a tenth faster", "1.5 seconds slower"):
        assert member in ahead
    delta = domain("pace_delta", "", VOCAB)
    assert delta is not None
    assert "three tenths" in delta and "5 seconds" in delta and "over a minute" not in delta
    for slot in ("crossover_gap", "crossover_rate", "field_lap_trend"):
        words = domain(slot, "", VOCAB)
        assert words is not None
        assert "" in words and "half a second" in words and "10 seconds" in words


@pytest.mark.parametrize(
    "slot",
    [
        "finish_details",
        "final_details",
        "pit_plan_reason",
        "never_heard_of_this",
        "damage.mood",
        "th.nothing",
    ],
)
def test_domain_none_for_deferred_and_unknown(slot: str) -> None:
    assert domain(slot, "", VOCAB) is None


def test_quantize_domain_consistency() -> None:
    # Every bucketed render lands inside domain().
    for raw in (0.11, 0.7, 1.24, 1.26, 3.3, 9.9, 14.9, 15.0):
        rendered = f"{quantize('gap_ahead_s', raw):.1f}"
        assert rendered in (domain("gap_ahead_s", ".1f", VOCAB) or ())


def test_expand_plain_template() -> None:
    assert expand("Box box.", 3, VOCAB) == [("Box box.", 3)]


def test_expand_cross_product() -> None:
    phrases = expand("Tyre {puncture_corner}, {lockup_wheel}", 2, VOCAB)
    assert len(phrases) == 4 * 4
    assert all(priority == 2 for _, priority in phrases)
    assert all("{" not in text for text, _ in phrases)
    assert ("Tyre rear left, rear right", 2) in phrases


def test_expand_deterministic() -> None:
    template = "{rival_ahead_name} is {battle_pace_ahead}"
    assert expand(template, 1, VOCAB) == expand(template, 1, VOCAB)


def test_expand_cap() -> None:
    template = "{damage.front_left_wing} and {damage.front_right_wing}"
    assert len(expand(template, 1, VOCAB)) == 36
    assert expand(template, 1, VOCAB, cap=35) == []
    # Two drivers slots exceed the default cap with this vocab? 3*3=9, fine.
    many = expand("{position} {position}", 1, VOCAB, cap=100)
    assert many == []


def test_expand_volatile_slot_empties() -> None:
    assert expand("{finish_details}. Cool lap", 1, VOCAB) == []
    assert expand("{unknown_slot}", 1, VOCAB) == []


def test_expand_spec_rendering() -> None:
    phrases = expand("Gap {gap_ahead_s:.1f}", 1, VOCAB)
    assert ("Gap 1.5", 1) in phrases
    assert ("Gap 15.0", 1) in phrases
    assert ("Gap 1.26", 1) not in phrases


def test_expand_say_many_count_word() -> None:
    phrases = expand("{count_word} slow cars ahead. Careful", 3, VOCAB)
    texts = [text for text, _ in phrases]
    assert "seven slow cars ahead. Careful" in texts
    assert "20 slow cars ahead. Careful" in texts
    assert len(texts) == 19


def test_domain_deduplicates_rendered_values() -> None:
    values = domain("plan_off_s", ".0f", VOCAB)
    assert values is not None
    assert len(values) == len(set(values)) == 7
    expanded = expand("Plan {active_plan} is {plan_off_s:.0f} off", 2, VOCAB)
    assert len(expanded) == 3 * 7


def test_rule_engine_quantizes_say_only_and_preserves_raw_inputs() -> None:
    from pitwall.config.models import RuleDefModel
    from pitwall.rules.engine import RuleEngine
    from pitwall.state.session import Damage, Snapshot

    rule = RuleDefModel.model_validate(
        {
            "id": "quantize_check",
            "priority": 2,
            "when": "gap_ahead_s > 0",
            "say": ["Gap {gap_ahead_s}, {gap_ahead_s:.1f}, wing {damage.front_left_wing}"],
            "brief": "Gap {gap_ahead_s:.2f}, wing {damage.front_left_wing}",
            "inputs": ["gap_ahead_s", "damage"],
        }
    )
    engine = RuleEngine([rule], thresholds={}, mode={})
    raw_damage = Damage(front_left_wing=24)
    snap = Snapshot(now=1.0, gap_ahead_s=1.24, damage=raw_damage)
    (candidate,) = engine.evaluate(snap).candidates
    assert candidate.text == "Gap 1.2, 1.2, wing 20"
    assert candidate.brief == "Gap 1.24, wing 24"
    assert candidate.inputs["gap_ahead_s"] == 1.24
    assert candidate.inputs["damage"]["front_left_wing"] == 24


def test_pit_cancel_domain_and_expansion() -> None:
    values = domain("pit_cancel", "", VOCAB)
    assert values is not None
    assert "Stay out" in values and "Hold for rain" in values and "target lap 20" in values
    assert len(expand("Cancel box. {pit_cancel}", 1, VOCAB)) == 45


def test_tightened_domains_and_out_of_domain_passthrough() -> None:
    assert domain("positions_gained", "", VOCAB) == ("1", "2", "3", "4", "5")
    assert domain("off_track_lost", "", VOCAB) == ("1", "2", "3", "4", "5")
    assert domain("lockup_spot_laps", "", VOCAB) == ("2", "3", "4", "5", "6")
    assert domain("front_brake_bias", "", VOCAB) == tuple(str(n) for n in range(52, 65))
    assert domain("coldest_tyre_c", ".0f", VOCAB) == tuple(str(n) for n in range(30, 91, 10))
    assert domain("fuel_short_laps", ".1f", VOCAB) == ("0.5", "1.0", "2.0", "3.0", "4.0")
    assert domain("weather_crossover_pct", "", VOCAB) == tuple(str(n) for n in range(20, 101, 20))
    # Out-of-domain values pass through unquantized.
    assert quantize("fuel_short_laps", 6.3) == 6.3
    assert quantize("coldest_tyre_c", 92.4) == 92.4
    assert quantize("weather_crossover_pct", 12) == 12


def test_nonuniform_grid_quantization() -> None:
    # Fine 0.1 s steps 0.1..2.0 s, 0.5 s at 2.5..3 s, 1 s steps 3..6 s,
    # 8/10/15 s, passthrough <0.1 or >15 s.
    assert quantize("gap_ahead_s", 1.24) == 1.2
    assert quantize("gap_ahead_s", 2.4) == 2.5
    assert quantize("gap_ahead_s", 3.4) == 3.0
    assert quantize("gap_ahead_s", 3.6) == 4.0
    assert quantize("gap_ahead_s", 7.1) == 8.0
    assert quantize("gap_ahead_s", 12.6) == 15.0
    assert quantize("gap_ahead_s", 15.1) == 15.1
    assert quantize("safety_car_delta_s", -2.2) == -2.0
    assert quantize("safety_car_delta_s", -7.1) == -8.0
    assert quantize("pit_plan_gain_s", 12.4) == 10.0


def test_extract_bounds_and_filtered_expand() -> None:
    thresholds = {
        "pu_dirty_air_gap_s": 1.0,
        "engine_temp_warn_c": 128.0,
        "front_wing_damage_warn_pct": 15.0,
        "front_wing_lost_pct": 50.0,
    }
    bounds = extract_bounds(
        "0 < gap_ahead_s <= th.pu_dirty_air_gap_s and engine_temp_c >= th.engine_temp_warn_c",
        thresholds,
    )
    assert bounds["gap_ahead_s"] == ((">", 0.0), ("<=", 1.0))
    assert bounds["engine_temp_c"] == ((">=", 128.0),)

    # 128.0 is reachable via 130 (Voronoi cell [127.5, 132.5]), 125 has hi=127.5 < 128.0.
    # gap_ahead_s: 0.1..1.0 are all in (0, 1.0], 1.1 has lo=1.05 > 1.0 -> 10 values.
    phrases = expand(
        "Engine {engine_temp_c:.0f}, {gap_ahead_s:.1f}",
        2,
        VOCAB,
        bounds=bounds,
    )
    assert len(phrases) == 7 * 10
    assert ("Engine 130, 0.5", 2) in phrases
    assert all("Engine 125" not in text for text, _ in phrases)
    assert all("1.1" not in text for text, _ in phrases)

    # Semantic flags in `when`.
    sem = extract_bounds("overtake_available and energy_mode == 'over'", thresholds)
    assert sem["gap_ahead_s"] == (("<=", 1.0),)
    assert sem["energy_lap_delta_mj"] == ((">=", 1.0),)

    # No-stop plan_spoken collapses to 5 single-compound names.
    no_stop = expand("{plan_spoken}", 2, VOCAB, when="plan_stops_left == 0")
    assert len(no_stop) == 5

    # Penalty pair keeps penalty_s >= penalty_time_s.
    pen = expand("{penalty_time_s} then {penalty_s}", 1, VOCAB)
    assert len(pen) == 21  # 6+5+4+3+2+1

    # Wing damage window keeps max(L, R) in {20, 40}.
    wing_when = (
        "th.front_wing_damage_warn_pct <= "
        "max(damage.front_left_wing, damage.front_right_wing) < th.front_wing_lost_pct"
    )
    wing = expand(
        "{damage.front_left_wing}-{damage.front_right_wing}",
        2,
        VOCAB,
        when=wing_when,
    )
    assert len(wing) == 8  # (0,20),(20,0),(20,20),(0,40),(20,40),(40,0),(40,20),(40,40)
