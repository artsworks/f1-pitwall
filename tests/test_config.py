from __future__ import annotations

import math
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from pitwall.config import loader
from pitwall.config.loader import ConfigStore
from pitwall.config.models import (
    MenuSettings,
    Settings,
    SpeechSettings,
    TrackOverlay,
    call_budget,
    resolve_mindset,
)
from pitwall.learning.calibrate import write_overlays


def test_volume_steps_clamp() -> None:
    assert SpeechSettings(volume_steps=[-1, 70, 151]).volume_steps == [0, 70, 150]
    assert SpeechSettings().volume_steps == [70, 40, 70, 100]


@pytest.mark.parametrize(
    ("steps", "percent", "label"),
    [
        ([70, 40, 70, 100], 70, "normal"),
        ([70, 40, 70, 100], 40, "low"),
        ([70, 40, 70, 100], 100, "max"),
        ([70, 70, 100], 70, "normal"),
        ([70, 70, 100], 100, "max"),
        ([70, 40], 70, "normal"),
        ([70, 40], 40, "low"),
        ([100], 100, "normal"),
        ([], 70, "normal"),
        ([70, 70, 40, 40, 70, 100, 100], 70, "normal"),
        ([70, 70, 40, 40, 70, 100, 100], 40, "low"),
        ([70, 70, 40, 40, 70, 100, 100], 100, "max"),
    ],
)
def test_volume_label_relative_to_first_step(steps: list[int], percent: int, label: str) -> None:
    assert SpeechSettings(volume_steps=steps).volume_label(percent) == label


def test_defaults_load() -> None:
    store = ConfigStore()
    s = store.current()
    assert s.connection.udp_port == 20777
    assert s.engine.tick_hz == 10
    assert s.thresholds["tyre_inner_cold_c"] == 80
    assert s.thresholds["tyre_window_min_width_c"] == 15
    assert s.thresholds["fuel_kg_per_lap_default"] == 1.2
    assert s.thresholds["energy_over_tolerance_j"] == 400_000
    assert s.thresholds["battle_pass_overtake_prior"] == 0.6
    assert s.thresholds["battle_pass_no_overtake_prior"] == 0.6
    advance = s.thresholds["quali_advance"]
    assert isinstance(advance, dict)
    assert advance == {5: 15, 6: 10, 7: 0}
    assert all(type(value) is int for value in advance.values())
    assert s.rules and s.rules[0].id == "out_lap_s3_tyres_cold"
    m = s.resolved_mindset()
    assert m["phrasing"] == "advisory"
    assert resolve_mindset(s.mindsets, "balanced")["call_budget_per_lap"] == 15
    assert resolve_mindset(s.mindsets, "aggressive")["call_budget_per_lap"] == "unlimited"
    assert s.menu.budget_steps == [0, 15, "unlimited"]


def test_call_budget_and_menu_steps() -> None:
    assert call_budget("unlimited") == math.inf
    assert call_budget(0) == 0
    assert call_budget(None) is None
    with pytest.raises(ValueError):
        call_budget("lots")
    with pytest.raises(ValueError):
        call_budget(-1)
    with pytest.raises(ValueError):
        call_budget(-0.5)
    with pytest.raises(ValidationError):
        MenuSettings(budget_steps=[-1])
    with pytest.raises(ValidationError):
        MenuSettings(budget_steps=["lots"])


def test_track_thresholds_apply_only_after_selecting_track() -> None:
    tracks_dir = loader.DEFAULTS_DIR / "tracks"
    silverstone = yaml.safe_load((tracks_dir / "7.yaml").read_text())
    interlagos = yaml.safe_load((tracks_dir / "16.yaml").read_text())
    store = ConfigStore()

    assert store.current().track is None
    assert store.current().thresholds["energy_over_tolerance_j"] == 400_000
    assert store.set_track(7) is True
    assert (
        store.current().thresholds["energy_over_tolerance_j"]
        == silverstone["thresholds"]["energy_over_tolerance_j"]
    )
    assert store.current().track is not None
    assert store.current().track.fuel_kg_per_lap == silverstone["fuel_kg_per_lap"]
    assert store.set_track(16) is True
    assert (
        store.current().thresholds["energy_over_tolerance_j"]
        == interlagos["thresholds"]["energy_over_tolerance_j"]
    )


def test_mindset_inherits() -> None:
    s = Settings.model_validate({"mindset": {"active": "aggressive"}})
    s.mindsets = yaml.safe_load(
        (Path(__file__).parent.parent / "src/pitwall/config/defaults/mindsets.yaml").read_text()
    )["mindsets"]
    m = s.resolved_mindset()
    assert m["thermal_warn_offset_c"] == 3
    assert m["pit_gain_min_s"] == 0.4  # overridden
    assert m["fuel_margin_laps"] == 0.10


def test_layered_overrides() -> None:
    store = ConfigStore(overrides={"policy": {"calls_per_lap": 2, "quiet": True}})
    s = store.current()
    assert s.policy.calls_per_lap == 2
    assert s.policy.quiet is True
    assert s.policy.min_gap_s == 3.0  # untouched defaults survive the merge


def test_invalid_override_keeps_last_good(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile = tmp_path / "profile.yaml"
    profile.write_text("policy:\n  calls_per_lap: 2\n")
    monkeypatch.setenv("PITWALL_PROFILE", str(profile))
    store = ConfigStore()
    assert store.current().policy.calls_per_lap == 2
    profile.write_text("policy:\n  verbosity: bogus\n")
    assert store.reload() is False
    assert store.last_error is not None
    assert store.current().policy.calls_per_lap == 2  # last good kept


def test_profile_action10_shortcut_keeps_binding(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile = tmp_path / "profile.yaml"
    profile.write_text("input:\n  shortcuts:\n    - {bit: 0x20000000, item: oversteer}\n")
    monkeypatch.setenv("PITWALL_PROFILE", str(profile))
    s = ConfigStore().current()
    assert [(sc.bit, sc.item) for sc in s.input.shortcuts] == [(0x20000000, "oversteer")]
    assert s.input.volume_cycle_bit == 0

    profile.write_text(
        "input:\n  volume_cycle_bit: 0x20000000\n"
        "  shortcuts:\n    - {bit: 0x20000000, item: oversteer}\n"
    )
    store = ConfigStore()
    assert store.last_error is not None and "share bit" in store.last_error


def test_profile_unknown_bit_key_keeps_volume_cycle(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile = tmp_path / "profile.yaml"
    profile.write_text("input:\n  volum_cycle_bit: 0x20000000\n")
    monkeypatch.setenv("PITWALL_PROFILE", str(profile))
    assert ConfigStore().current().input.volume_cycle_bit == 0x20000000


def test_warm_phrases_default_and_profile_override(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("PITWALL_PROFILE", str(tmp_path / "missing.yaml"))
    speech = ConfigStore().current().speech
    assert speech.warm_phrases == 1450
    assert speech.warm_workers is None
    assert "VERSTAPPEN" in speech.warm_drivers and "PÉREZ" in speech.warm_drivers
    profile = tmp_path / "profile.yaml"
    profile.write_text("speech:\n  warm_phrases: 50\n  warm_workers: 4\n")
    monkeypatch.setenv("PITWALL_PROFILE", str(profile))
    speech = ConfigStore().current().speech
    assert speech.warm_phrases == 50
    assert speech.warm_workers == 4
    with pytest.raises(ValidationError):
        SpeechSettings(warm_workers=0)


def test_isolated_config_skips_profile(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile = tmp_path / "profile.yaml"
    profile.write_text("thresholds:\n  tyre_inner_cold_c: 42\n")
    monkeypatch.setenv("PITWALL_PROFILE", str(profile))

    configured = ConfigStore()
    isolated = ConfigStore(isolated=True)

    assert configured.current().thresholds["tyre_inner_cold_c"] == 42
    assert isolated.current().thresholds["tyre_inner_cold_c"] == 80
    assert profile not in isolated._sources()  # noqa: SLF001


def test_hash_stable() -> None:
    a = ConfigStore()
    b = ConfigStore()
    assert a.hash == b.hash
    assert len(a.hash) == 8
    c = ConfigStore(overrides={"policy": {"quiet": True}})
    assert c.hash != a.hash


def test_poll_detects_change(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile = tmp_path / "profile.yaml"
    profile.write_text("mindset:\n  active: balanced\n")
    monkeypatch.setenv("PITWALL_PROFILE", str(profile))
    store = ConfigStore()
    store._last_poll = -10  # noqa: SLF001
    profile.write_text("mindset:\n  active: aggressive\n")
    assert store.poll(0.0) is True


def test_poll_detects_new_file_in_rules_dir(tmp_path: Path) -> None:
    rules_dir = tmp_path / "rules"
    rules_dir.mkdir()
    (rules_dir / "a.yaml").write_text("thresholds:\n  poll_cache_a: 1\n")
    store = ConfigStore(rules_dir=rules_dir, isolated=True)
    store._last_poll = -10  # noqa: SLF001
    (rules_dir / "b.yaml").write_text("thresholds:\n  poll_cache_b: 2\n")
    assert store.poll(0.0) is True
    assert store.current().thresholds["poll_cache_b"] == 2


def test_poll_detects_deleted_file_in_rules_dir(tmp_path: Path) -> None:
    rules_dir = tmp_path / "rules"
    rules_dir.mkdir()
    (rules_dir / "a.yaml").write_text("thresholds:\n  poll_cache_a: 1\n")
    doomed = rules_dir / "b.yaml"
    doomed.write_text("thresholds:\n  poll_cache_b: 2\n")
    store = ConfigStore(rules_dir=rules_dir, isolated=True)
    assert store.current().thresholds["poll_cache_b"] == 2
    store._last_poll = -10  # noqa: SLF001
    doomed.unlink()
    assert store.poll(0.0) is True
    assert "poll_cache_b" not in store.current().thresholds
    assert store.current().thresholds["poll_cache_a"] == 1


def test_poll_detects_restored_profile(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    profile = tmp_path / "profile.yaml"
    profile.write_text("thresholds:\n  poll_cache_p: 1\n")
    monkeypatch.setenv("PITWALL_PROFILE", str(profile))
    store = ConfigStore()
    profile.unlink()
    store._last_poll = -10  # noqa: SLF001
    assert store.poll(0.0) is True
    assert "poll_cache_p" not in store.current().thresholds
    profile.write_text("thresholds:\n  poll_cache_p: 2\n")
    store._last_poll = -10  # noqa: SLF001
    assert store.poll(0.0) is True
    assert store.current().thresholds["poll_cache_p"] == 2


def test_poll_detects_rules_dir_created_later(tmp_path: Path) -> None:
    rules_dir = tmp_path / "rules"
    store = ConfigStore(rules_dir=rules_dir, isolated=True)
    rules_dir.mkdir()
    (rules_dir / "a.yaml").write_text("thresholds:\n  poll_cache_a: 1\n")
    store._last_poll = -10  # noqa: SLF001
    assert store.poll(0.0) is True
    assert store.current().thresholds["poll_cache_a"] == 1


def test_poll_does_not_rescan_sources(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    store = ConfigStore(isolated=True)

    def fail() -> list[Path]:
        raise AssertionError("poll rescanned sources")

    monkeypatch.setattr(store, "_sources", fail)
    store._last_poll = -10  # noqa: SLF001
    assert store.poll(0.0) is False


def test_calibration_overlay_round_trips_per_compound_thresholds(
    tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    report = {
        "tracks": [
            {
                "track_id": 10,
                "compounds": {
                    17: {
                        "n_laps": 5,
                        "thermal": {
                            "n_laps": 5,
                            "thermal_lo_c": 92.5,
                            "thermal_hi_c": 97.5,
                        },
                    }
                },
            }
        ]
    }

    assert write_overlays(report, ConfigStore().current())

    store = ConfigStore()
    assert store.set_track(10) is True
    assert store.last_error is None
    assert store.current().track is not None
    assert store.current().thresholds["tyre_inner_cold_by_compound_c"][17] == 92.5


def test_packaged_track_overlays_validate() -> None:
    tracks_dir = Path(__file__).parent.parent / "src" / "pitwall" / "config" / "defaults" / "tracks"
    paths = sorted(tracks_dir.glob("*.yaml"))

    assert paths
    for path in paths:
        overlay = TrackOverlay.model_validate(yaml.safe_load(path.read_text()))
        assert overlay.track_id == int(path.stem)


def test_zero_pressure_size_large_override_keeps_last_good() -> None:
    store = ConfigStore()
    assert store.current().thresholds["pressure_size_large_c"] == 6
    assert store.set_override(("thresholds", "pressure_size_large_c"), 0) is False
    assert store.last_error is not None and "pressure_size_large_c" in store.last_error
    assert store.current().thresholds["pressure_size_large_c"] == 6
    assert store.reload() is False
    assert store.last_error is None
    assert store.current().thresholds["pressure_size_large_c"] == 6


def test_pressure_size_medium_above_large_is_rejected() -> None:
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="pressure_size_medium_c"):
        Settings(thresholds={"pressure_size_medium_c": 7.0, "pressure_size_large_c": 6.0})
    with pytest.raises(ValidationError, match="pressure_size_medium_c"):
        Settings(thresholds={"pressure_size_medium_c": -1.0})
    with pytest.raises(ValidationError, match="pressure_size_large_c"):
        Settings(thresholds={"pressure_size_large_c": 2.0})
    Settings(thresholds={"pressure_size_medium_c": 0.0, "pressure_size_large_c": 0.5})


def test_load_yaml_matches_safe_load_on_packaged_defaults() -> None:
    files = sorted(loader.DEFAULTS_DIR.rglob("*.yaml"))
    assert files
    for f in files:
        text = f.read_text(encoding="utf-8")
        assert loader._load_yaml(text) == yaml.safe_load(text), f  # noqa: SLF001


@pytest.mark.skipif(not hasattr(yaml, "CSafeLoader"), reason="libyaml not available")
def test_yaml_loader_uses_libyaml() -> None:
    assert loader._YAML_LOADER is yaml.CSafeLoader  # noqa: SLF001


def test_yaml_loader_is_safe() -> None:
    allowed = (
        (yaml.SafeLoader, yaml.CSafeLoader) if hasattr(yaml, "CSafeLoader") else (yaml.SafeLoader,)
    )
    assert loader._YAML_LOADER in allowed  # noqa: SLF001
