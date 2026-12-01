from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import threading
import time
from collections.abc import Coroutine
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import pitwall.learning.learnpack
from pitwall.audio.dispatcher import Call
from pitwall.audio.speaker import STARTUP_LINES, STARTUP_PRIORITY
from pitwall.cli import common
from pitwall.cli import serve as cli
from pitwall.config.loader import ConfigStore
from pitwall.engine import Engine
from pitwall.model.driver import DRIVER_COMPOUND, GLOBAL_TRACK_ID, RATING
from pitwall.ops.doctor import BELOW_NORMAL_PRIORITY_CLASS, set_below_normal_priority
from pitwall.store.db import Database, _uid_to_sql


def _make_profile(tmp_path: Path, monkeypatch) -> Path:  # type: ignore[no-untyped-def]
    db_path = tmp_path / "pitwall.sqlite"
    profile_path = tmp_path / "profile.yaml"
    profile_path.write_text(
        json.dumps(
            {
                "persistence": {"enabled": True, "path": str(db_path)},
                "recording": {"enabled": False, "directory": str(tmp_path / "recordings")},
                "speech": {"enabled": False},
                "learning": {"pack_dir": str(tmp_path / "learning")},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("PITWALL_PROFILE", str(profile_path))
    return db_path


def _fake_serve(uid: int):  # type: ignore[no-untyped-def]
    async def fake_serve(
        engine: Any,
        hub: Any,
        store: Any,
        live: Coroutine[Any, Any, None],
        **kwargs: Any,
    ) -> None:
        live.close()
        engine.db.upsert_session(uid, track_id=7, session_type=15, started_at=1.0)
        engine.state.session_uid = uid
        engine.db.write_heartbeat(uid, 1.0, 2.0, "", 1)
        raise KeyboardInterrupt

    return fake_serve


def _fake_serve_session_end(uid: int):  # type: ignore[no-untyped-def]
    async def fake_serve(
        engine: Any,
        hub: Any,
        store: Any,
        live: Coroutine[Any, Any, None],
        **kwargs: Any,
    ) -> None:
        live.close()
        print(cli._banner(kwargs.get("banner", [])))
        engine.db.upsert_session(uid, track_id=7, session_type=15, started_at=1.0)
        engine.state.session_uid = uid
        engine.state.session_type = 15
        engine.state.track_id = 7
        engine.state.session_ended = True
        engine.tick(engine.clock.now())
        raise KeyboardInterrupt

    return fake_serve


def _start_args() -> argparse.Namespace:
    return argparse.Namespace(child=False, no_watchdog=True, record=None, log_level="warning")


def test_driver_rating_text_uses_global_and_track_learning() -> None:
    db = Database(":memory:")
    th = ConfigStore().current().thresholds

    assert cli._driver_rating_text(db, th) == "not learned yet"
    db.fold_param(GLOBAL_TRACK_ID, DRIVER_COMPOUND, RATING, 0.62, 10)
    assert cli._driver_rating_text(db, th) == "0.62 (confidence 0.50, global)"
    db.fold_param(7, DRIVER_COMPOUND, RATING, 0.41, 1)
    assert cli._driver_rating_text(db, th, 7) == "0.41 (confidence 0.09, track)"


def test_speech_line_reports_health_counts_and_gpu() -> None:
    health = {
        "engine": "kokoro (af_heart, cuda)",
        "slow_renders": 4,
        "render_timeouts": 2,
        "render_failures": 1,
        "provisional_plays": 3,
        "dropped": 5,
        "breaker_open": True,
    }
    assert cli._speech_line(health, 812.4, "gpu 97 %, 15200/16303 MB") == (
        "speech: kokoro (af_heart, cuda), handoff to playback p99 812 ms, slow 4, "
        "timeouts 2, failures 1, provisional 3, dropped 5, breaker open, "
        "gpu 97 %, 15200/16303 MB"
    )


def test_speech_line_tolerates_missing_health_keys() -> None:
    assert cli._speech_line({}, 0.0, None) == (
        "speech: ?, handoff to playback p99 0 ms, slow 0, timeouts 0, failures 0, "
        "provisional 0, dropped 0, breaker closed"
    )


def test_print_speech_line_samples_gpu_off_the_caller_thread(monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    release = threading.Event()

    def blocked_gpu() -> str:
        release.wait(5.0)
        return "gpu 12 %, 1/2 MB"

    monkeypatch.setattr(cli, "gpu_status", blocked_gpu)
    cli._print_speech_line({"engine": "kokoro"}, 100.0)
    assert capsys.readouterr().out == ""
    release.set()
    printed = ""
    deadline = time.monotonic() + 2.0
    while "gpu 12 %" not in printed and time.monotonic() < deadline:
        printed += capsys.readouterr().out
        time.sleep(0.01)
    assert printed.startswith("speech: kokoro, handoff to playback p99 100 ms")
    assert printed.endswith("gpu 12 %, 1/2 MB\n")


def test_speak_startup_warms_before_speaking_at_current_time() -> None:
    events: list[tuple[str, object]] = []
    clock = [10.0]

    class Warmable:
        def warm(self, phrases: list[tuple[str, int]]) -> int:
            events.append(("warm", phrases))
            clock[0] = 20.0
            return len(phrases)

        def speak(self, call: Call) -> None:
            events.append(("speak", call))

    speaker = Warmable()
    thread = cli._speak_startup(speaker, STARTUP_LINES, lambda: clock[0], prerender=True)

    assert thread is not None
    assert thread.name == "startup-voice"
    thread.join(timeout=2)
    assert not thread.is_alive()
    assert events[0] == (
        "warm",
        [(text, STARTUP_PRIORITY) for _, text in STARTUP_LINES],
    )
    calls = [event for name, event in events if name == "speak"]
    assert len(calls) == len(STARTUP_LINES)
    for (call_id, text), event in zip(STARTUP_LINES, calls, strict=True):
        assert isinstance(event, Call)
        assert (event.id, event.rule_id, event.priority, event.text) == (
            call_id,
            "startup",
            STARTUP_PRIORITY,
            text,
        )
        assert (event.deadline_ms, event.lap, event.tags, event.t, event.trigger_t) == (
            5000,
            0,
            [],
            20.0,
            20.0,
        )


def test_speak_startup_speaks_after_warm_failure(caplog) -> None:  # type: ignore[no-untyped-def]
    spoken: list[Call] = []

    class Warmable:
        def warm(self, phrases: list[tuple[str, int]]) -> int:
            raise RuntimeError("render failed")

        def speak(self, call: Call) -> None:
            spoken.append(call)

    thread = cli._speak_startup(Warmable(), STARTUP_LINES, lambda: 1.0, prerender=True)

    assert thread is not None
    thread.join(timeout=2)
    assert not thread.is_alive()
    assert [call.text for call in spoken] == [text for _, text in STARTUP_LINES]
    assert "startup lines not pre-rendered: render failed" in caplog.text


def test_speak_startup_skips_warming_when_unavailable_or_disabled() -> None:
    class Direct:
        def __init__(self) -> None:
            self.calls: list[Call] = []

        def speak(self, call: Call) -> None:
            self.calls.append(call)

    class Warmable(Direct):
        def warm(self, phrases: list[tuple[str, int]]) -> int:
            raise AssertionError("warm should not run")

    direct = Direct()
    assert cli._speak_startup(direct, STARTUP_LINES, lambda: 1.0, prerender=True) is None
    assert [call.text for call in direct.calls] == [text for _, text in STARTUP_LINES]

    warmable = Warmable()
    assert cli._speak_startup(warmable, STARTUP_LINES, lambda: 1.0, prerender=False) is None
    assert [call.text for call in warmable.calls] == [text for _, text in STARTUP_LINES]


def test_start_leaves_session_open_and_clears_heartbeat_on_clean_ctrl_c(
    tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    db_path = _make_profile(tmp_path, monkeypatch)
    uid = 123

    monkeypatch.setattr(cli, "_serve", _fake_serve(uid))

    assert cli.cmd_start(_start_args()) == 0

    db = Database(db_path)
    session = db.session_row(uid)
    assert session is not None and session["ended_at"] is None
    assert db.read_heartbeat() is None
    assert db.maintenance_version(f"graded:{_uid_to_sql(uid)}") == 0


def test_start_shutdown_pack_refreshes_only_current_session(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _make_profile(tmp_path, monkeypatch)
    uid = 456

    monkeypatch.setattr(cli, "_serve", _fake_serve(uid))
    captured: dict[str, Any] = {}

    def fake_write_pack(db: Any, pack_dir: Path, **kwargs: Any) -> Path:
        captured.update(kwargs)
        return Path(pack_dir) / "pack.json"

    monkeypatch.setattr(pitwall.learning.learnpack, "write_pack", fake_write_pack)

    assert cli.cmd_start(_start_args()) == 0
    assert captured["refresh_quality"] == [uid]


def test_start_runs_upkeep_and_pack_at_session_end(tmp_path: Path, monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    db_path = _make_profile(tmp_path, monkeypatch)
    uid = 654
    monkeypatch.setattr(cli, "_serve", _fake_serve_session_end(uid))

    import pitwall.learning.maintenance

    real_maintain = pitwall.learning.maintenance.maintain
    calls: list[tuple[bool | None, Any]] = []

    def tracked_maintain(*args: Any, **kwargs: Any) -> Any:
        report = real_maintain(*args, **kwargs)
        calls.append((kwargs.get("refit"), report))
        return report

    monkeypatch.setattr(pitwall.learning.maintenance, "maintain", tracked_maintain)

    assert cli.cmd_start(_start_args()) == 0

    assert len(calls) == 2
    assert calls[1][0] is True
    lines = capsys.readouterr().out.splitlines()
    assert any("driver rating not learned yet" in line for line in lines)
    assert any(line.startswith("driver rating:") for line in lines)
    progress = "learning: session ended, updating track learning…"
    progress_index = lines.index(progress)
    second_report = calls[1][1]
    assert lines[progress_index + 1] == f"learning: {second_report.summary()}"
    assert lines[progress_index + 2].startswith("learning pack: saved ")
    assert any(line.startswith("digest: saved ") for line in lines)
    debrief_url = (
        f"http://localhost:8000/debrief/{uid}  (all sessions: http://localhost:8000/debrief)"
    )
    assert f"debrief: {debrief_url}" in lines

    digest = json.loads((tmp_path / "digests" / f"{uid}.json").read_text(encoding="utf-8"))
    assert digest["session"]["uid"] == uid

    session = Database(db_path).session_row(uid)
    assert session is not None and session["ended_at"] is not None
    assert Database(db_path).maintenance_version(f"graded:{_uid_to_sql(uid)}") == 1


def test_start_session_end_keeps_alive_touched_and_reports_duration(
    tmp_path: Path, monkeypatch, capsys
) -> None:  # type: ignore[no-untyped-def]
    _make_profile(tmp_path, monkeypatch)
    monkeypatch.setattr(cli, "_serve", _fake_serve_session_end(656))
    touches: list[int] = []
    real_touch = Engine.touch_alive

    def counting_touch(self: Engine) -> None:
        touches.append(1)
        real_touch(self)

    monkeypatch.setattr(Engine, "touch_alive", counting_touch)

    assert cli.cmd_start(_start_args()) == 0

    assert len(touches) >= 4
    assert "learning: session end took" in capsys.readouterr().out


def test_start_session_end_digest_failure_still_prints_link(
    tmp_path: Path, monkeypatch, capsys
) -> None:  # type: ignore[no-untyped-def]
    _make_profile(tmp_path, monkeypatch)
    uid = 321
    monkeypatch.setattr(cli, "_serve", _fake_serve_session_end(uid))

    import pitwall.learning.digest

    def fail_build_digest(*args: Any, **kwargs: Any) -> Any:
        raise sqlite3.OperationalError("boom")

    monkeypatch.setattr(pitwall.learning.digest, "build_digest", fail_build_digest)

    assert cli.cmd_start(_start_args()) == 0
    lines = capsys.readouterr().out.splitlines()
    skipped_index = lines.index("digest: skipped (boom)")
    assert lines[skipped_index + 2] == (
        f"debrief: http://localhost:8000/debrief/{uid}  (all sessions: http://localhost:8000/debrief)"
    )


def test_start_session_end_digest_uses_reloaded_thresholds(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _make_profile(tmp_path, monkeypatch)
    session_end = _fake_serve_session_end(987)

    async def fake_serve(engine: Any, hub: Any, store: Any, live: Any, **kwargs: Any) -> None:
        assert store.set_override(("thresholds", "hind_fuel_tol_laps"), 1.0)
        await session_end(engine, hub, store, live, **kwargs)

    monkeypatch.setattr(cli, "_serve", fake_serve)

    import pitwall.learning.digest

    real_build_digest = pitwall.learning.digest.build_digest
    seen: list[Any] = []

    def tracked_build_digest(db: Any, uid: int, th: Any, **kwargs: Any) -> Any:
        seen.append(th["hind_fuel_tol_laps"])
        return real_build_digest(db, uid, th, **kwargs)

    monkeypatch.setattr(pitwall.learning.digest, "build_digest", tracked_build_digest)

    assert cli.cmd_start(_start_args()) == 0
    assert seen == [1.0]


def test_local_url_uses_https_and_port() -> None:
    def settings(host: str, cert: str, key: str) -> SimpleNamespace:
        connection = SimpleNamespace(http_host=host, http_port=9443, https_cert=cert, https_key=key)
        return SimpleNamespace(connection=connection)

    assert cli._local_url(settings("0.0.0.0", "c.pem", "k.pem")) == "https://localhost:9443"
    assert cli._local_url(settings("0.0.0.0", "c.pem", "")) == "http://localhost:9443"
    assert cli._local_url(settings("192.168.1.5", "", "")) == "http://192.168.1.5:9443"


def test_start_session_end_upkeep_failure_still_saves_pack(
    tmp_path: Path, monkeypatch, capsys
) -> None:  # type: ignore[no-untyped-def]
    _make_profile(tmp_path, monkeypatch)
    uid = 987
    monkeypatch.setattr(cli, "_serve", _fake_serve_session_end(uid))

    import pitwall.learning.maintenance

    real_maintain = pitwall.learning.maintenance.maintain
    calls = 0

    def fail_session_end_maintain(*args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise sqlite3.OperationalError("boom")
        return real_maintain(*args, **kwargs)

    monkeypatch.setattr(pitwall.learning.maintenance, "maintain", fail_session_end_maintain)

    assert cli.cmd_start(_start_args()) == 0
    lines = capsys.readouterr().out.splitlines()
    skipped_index = lines.index("learning: upkeep skipped (boom)")
    assert lines[skipped_index + 1].startswith("learning pack: saved ")


def test_start_second_ctrl_c_during_pack_write_exits_quietly(
    tmp_path: Path, monkeypatch, capsys
) -> None:  # type: ignore[no-untyped-def]
    db_path = _make_profile(tmp_path, monkeypatch)
    uid = 789

    monkeypatch.setattr(cli, "_serve", _fake_serve(uid))

    def fake_write_pack(db: Any, pack_dir: Path, **kwargs: Any) -> Path:
        raise KeyboardInterrupt

    monkeypatch.setattr(pitwall.learning.learnpack, "write_pack", fake_write_pack)

    assert cli.cmd_start(_start_args()) == 0
    assert "learning pack: interrupted" in capsys.readouterr().out
    assert Database(db_path).read_heartbeat() is None


def test_folder_link_plain_when_terminal_has_no_links(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(common, "_terminal_links", lambda: False)
    saved = tmp_path / "learnings" / "learning-latest.json"
    assert common._folder_link(saved) == str(saved)


def test_folder_link_targets_parent_folder(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(common, "_terminal_links", lambda: True)
    saved = tmp_path / "learnings" / "learning-latest.json"
    out = common._folder_link(saved)
    uri = saved.resolve().parent.as_uri()
    assert out == f"\x1b]8;;{uri}\x07{saved}\x1b]8;;\x07"


def test_terminal_links_needs_tty_and_known_env(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    monkeypatch.setenv("WT_SESSION", "x")
    assert not common._terminal_links()
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    for var in ("WT_SESSION", "WEZTERM_PANE", "VTE_VERSION", "KONSOLE_VERSION", "TERM_PROGRAM"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.delenv("TERM", raising=False)
    assert not common._terminal_links()
    monkeypatch.setenv("WT_SESSION", "x")
    assert common._terminal_links()


def test_start_supervised_forwards_log_level(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    settings = SimpleNamespace(
        recording=SimpleNamespace(profile="off", directory=str(tmp_path), enabled=False),
        connection=SimpleNamespace(udp_host="127.0.0.1", udp_port=20777),
        engine="test",
    )
    store = SimpleNamespace(current=lambda: settings)
    captured: dict[str, Any] = {}

    class FakeSupervisor:
        def __init__(
            self,
            _engine: str,
            _recorder: Any,
            cmd: list[str],
            _directory: Path,
            **_kwargs: Any,
        ) -> None:
            captured["cmd"] = cmd

        def run(self) -> None:
            captured["ran"] = True

    monkeypatch.setattr(cli, "Supervisor", FakeSupervisor)
    monkeypatch.setattr(cli, "runtime_dir", lambda _directory: tmp_path / "runtime")

    args = argparse.Namespace(record=None, log_level="debug")
    assert cli._start_supervised(args, store) == 0

    assert captured["cmd"][3:] == ["--log-level", "debug", "start", "--child"]
    assert captured["ran"]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows-only priority class check")
def test_set_below_normal_priority_uses_typed_64bit_handles() -> None:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.argtypes = []
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.GetPriorityClass.argtypes = [wintypes.HANDLE]
    kernel32.GetPriorityClass.restype = wintypes.DWORD
    kernel32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.SetPriorityClass.restype = wintypes.BOOL

    proc = kernel32.GetCurrentProcess()
    original = kernel32.GetPriorityClass(proc)
    assert original != 0
    try:
        set_below_normal_priority()
        assert kernel32.GetPriorityClass(proc) == BELOW_NORMAL_PRIORITY_CLASS
    finally:
        kernel32.SetPriorityClass(proc, original)
