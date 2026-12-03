"""M1 part 2: WS protocol, hub broadcast, speaker, doctor."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import re
import socket
import threading
import time
from types import SimpleNamespace

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from pitwall.audio.dispatcher import Call
from pitwall.audio.speaker import NullSpeaker
from pitwall.config.loader import ConfigStore
from pitwall.metrics import Metrics
from pitwall.server.app import create_app, state_payload
from pitwall.server.hub import Hub
from pitwall.state.session import Snapshot

from .factories import make_snapshot, make_state

_now = 0.0


def _call(call_id: str = "c1", priority: int = 2) -> Call:
    return Call(
        id=call_id,
        rule_id="r",
        priority=priority,
        text="Front left is cold.",
        tags=["tyres"],
        deadline_ms=3000,
        lap=2,
        t=_now,
        trigger_t=_now,
        still_true=lambda s: True,
    )


def _app(store: ConfigStore | None = None) -> tuple[TestClient, Hub]:
    hub = Hub()
    metrics = Metrics()
    state = make_state()

    client = TestClient(
        create_app(
            hub,
            store or ConfigStore(),
            metrics,
            speaker_name="null",
            latest_snapshot=lambda: state.snapshot(_now),
        )
    )
    return client, hub


def test_websocket_hello_and_state_shape() -> None:
    client, hub = _app()
    with client.websocket_connect("/ws") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello"
        assert hello["payload"]["protocol"] == 1
        assert hello["payload"]["config_hash"]
        assert hello["payload"]["audio"] is False
        assert hello["payload"]["volume"] == {"label": "normal", "pct": 70}
        ws.send_json({"type": "hello", "v": 1, "last_seq": 7})
        snap = ws.receive_json()
        assert snap["type"] == "snapshot"
        assert snap["payload"]["volume"] == {"label": "normal", "pct": 70}
        assert snap["payload"]["driver"] is None
        assert set(snap["payload"]["latency"]) == {
            "queue_count",
            "queue_oldest_s",
            "queue_wait_p99_ms",
            "tts_p99_ms",
            "packet_to_ws_p99_ms",
            "tick_p99_ms",
            "parse_p99_us",
            "cpu_pct",
            "rss_mb",
        }
        for key in ("live", "tyres", "brakes", "phase", "latency"):
            assert key in snap["payload"]
        assert snap["payload"]["voice"] == {"available": False, "listening": False}
        for corner in ("fl", "fr", "rl", "rr"):
            assert set(snap["payload"]["tyres"][corner]) == {
                "surface",
                "inner",
                "tyre_inner_ema_slow",
                "lockup",
                "wear",
                "status",
            }
        assert "calls" in snap["payload"]


@pytest.mark.parametrize("percent,label", [(40, "low"), (70, "normal"), (100, "max")])
def test_volume_payload_live_override(percent: int, label: str) -> None:
    payload = state_payload(
        Snapshot(now=1.0),
        settings=ConfigStore().current(),
        metrics=Metrics(),
        quiet=False,
        volume_pct=percent,
    )
    assert payload["volume"] == {"label": label, "pct": percent}


def test_websocket_audio_subscription_is_removed_on_disconnect() -> None:
    client, hub = _app()
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "hello", "v": 1, "last_seq": None})
        ws.receive_json()
        ws.send_json({"type": "audio", "on": True})
        end = time.monotonic() + 2
        while not hub.audio_clients and time.monotonic() < end:
            time.sleep(0.01)
        assert len(hub.audio_clients) == 1
    assert not hub.audio_clients


def test_websocket_version_mismatch_close() -> None:
    client, _ = _app()
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "hello", "v": 99, "last_seq": None})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()


def test_hub_broadcast_order_and_snapshot() -> None:
    hub = Hub()
    hub.speak(_call("a"))
    hub.spoken("a", _now)
    hub.cancel("a")
    types = [f["type"] for f in hub.outbox]
    assert types == ["call", "spoken", "cancel"]
    assert len(hub.recent_calls) == 1
    # reconnect snapshot carries last calls
    client, _ = _app()
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "hello", "v": 1, "last_seq": 0})
        snap = ws.receive_json()
        assert snap["type"] == "snapshot"


def test_hub_audio_is_not_buffered_without_subscribers() -> None:
    hub = Hub()
    hub.audio("c1", 2, b"wav")
    assert hub.outbox == []


def test_hub_audio_frame_targets_audio_clients_without_loop() -> None:
    hub = Hub()
    client = object()
    wav = b"test wav"
    hub.audio_clients.add(client)
    hub.audio("c1", 1, wav)
    assert len(hub.outbox) == 1
    frame = hub.outbox[0]
    assert frame["type"] == "audio"
    assert frame["payload"]["id"] == "c1"
    assert frame["payload"]["priority"] == 1
    assert frame["payload"]["format"] == "wav"
    assert base64.b64decode(frame["payload"]["data"]) == wav
    assert len(hub.recent_calls) == 0


def test_reconnect_snapshot_has_calls() -> None:
    hub = Hub()
    metrics = Metrics()
    store = ConfigStore()
    hub.speak(_call("x"))
    client = TestClient(create_app(hub, store, metrics))
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "hello", "v": 1, "last_seq": 3})
        snap = ws.receive_json()
        calls = snap["payload"]["calls"]
        assert any(c["id"] == "x" for c in calls)


def test_api_health_and_config() -> None:
    client, _ = _app()
    h = client.get("/api/health").json()
    assert h["speaker"] == "null"
    assert "config_hash" in h
    c = client.get("/api/config").json()
    assert c["ui"]["state_hz"] == 5
    assert client.get("/").status_code == 200
    assert client.get("/radio").status_code == 200


DASHBOARD_ASSETS = [
    "/static/app.js",
    "/static/style.css",
    "/static/v2/app.js",
    "/static/v2/style.css",
]


def test_dashboard_v3_and_v2_pages_load_their_assets() -> None:
    client, _ = _app()
    root = client.get("/")
    assert root.status_code == 200
    assert "/static/app.js" in root.text and "/static/style.css" in root.text
    v2 = client.get("/v2")
    assert v2.status_code == 200
    assert "/static/v2/app.js" in v2.text and "/static/v2/style.css" in v2.text
    assert client.get("/radio").status_code == 200
    for path in DASHBOARD_ASSETS:
        assert client.get(path).status_code == 200


@pytest.mark.parametrize("path", ["/", "/v2", "/radio"])
def test_page_element_ids_are_unique(path: str) -> None:
    client, _ = _app()
    ids = re.findall(r'\sid="([^"]+)"', client.get(path).text)
    assert sorted({i for i in ids if ids.count(i) > 1}) == []


def test_service_worker_precaches_dashboard_assets() -> None:
    client, _ = _app()
    sw = client.get("/sw.js").text
    match = re.search(r"const ASSETS = (\[.*?\]);", sw, re.S)
    assert match is not None
    assets = json.loads(match.group(1))
    assert set(DASHBOARD_ASSETS) <= set(assets)
    for path in assets:
        assert client.get(path).status_code == 200


def test_websocket_voice_control_reaches_engine_callback() -> None:
    received: list[dict[str, object]] = []
    called = threading.Event()

    def on_client_message(message: dict[str, object]) -> None:
        received.append(message)
        called.set()

    hub = Hub()
    state = make_state()
    client = TestClient(
        create_app(
            hub,
            ConfigStore(),
            Metrics(),
            latest_snapshot=lambda: state.snapshot(_now),
            on_client_message=on_client_message,
        )
    )
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "hello", "v": 1, "last_seq": None})
        ws.receive_json()
        ws.send_json({"type": "voice"})
        assert called.wait(timeout=1.0)
        assert received == [{"type": "voice"}]


def test_voice_blip_endpoint_returns_wav() -> None:
    client, _ = _app()
    response = client.get("/api/voice/blip.wav")
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.content.startswith(b"RIFF")


def test_null_speaker_on_spoken() -> None:
    speaker = NullSpeaker()
    got: list[tuple[str, float]] = []
    speaker.on_spoken = lambda cid, t: got.append((cid, t))
    speaker.speak(_call("n"))
    assert got and got[0][0] == "n"
    speaker.cancel("n")  # no-op, must not raise


def test_win32com_not_imported_on_linux() -> None:
    import sys

    if sys.platform == "win32":
        pytest.skip("windows-only check")
    assert "win32com" not in sys.modules
    assert "pythoncom" not in sys.modules


def test_doctor_pass_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    from pitwall.ops import doctor

    out = io.StringIO()

    async def fake_listen(host: str, port: int, ingest: object, clock: object) -> object:
        class T:
            def get_extra_info(self, name: str) -> None:
                return None

            def close(self) -> None:
                pass

        return T()

    monkeypatch.setattr(doctor, "listen", fake_listen)

    async def _noop(s: float) -> None:
        pass

    monkeypatch.setattr(doctor.asyncio, "sleep", _noop)

    rc = doctor.run_doctor(seconds=0, out=out, store=ConfigStore())
    text = out.getvalue()
    assert "PASS" in text
    assert "config loads" in text
    assert "UDP receive buffer 0.0 MiB" in text
    assert rc in (0, 1)  # FAIL only if env is bad; lines must render


def test_cli_start_help(capsys: pytest.CaptureFixture[str]) -> None:
    from pitwall.cli import main

    with pytest.raises(SystemExit) as e:
        main(["start", "--help"])
    assert e.value.code == 0
    assert "usage" in capsys.readouterr().out


def test_packet_age_uses_receive_clock_not_session_time() -> None:
    """Session time (seconds since session start) must never be mixed with the
    tick clock; a packet received 0.1 s ago is LIVE whatever its session_time."""
    from pitwall.protocol.header import PacketId, parse_header
    from pitwall.server.app import state_payload

    from .synth import make_packet

    store = ConfigStore()
    store.poll(0.0)
    settings = store.current()
    state = make_state()
    payload = make_packet(PacketId.CAR_TELEMETRY, session_time=4879.5)
    recv = 1_000_000.0
    state.on_packet(parse_header(payload), payload, recv)
    snap = state.snapshot(recv + 0.1)
    assert snap.last_packet_t == recv
    body = state_payload(snap, settings=settings, metrics=Metrics(), quiet=False)
    assert body["live"] is True
    assert 90.0 <= body["packet_age_ms"] <= 110.0
    later = state_payload(
        state.snapshot(recv + 5), settings=settings, metrics=Metrics(), quiet=False
    )
    assert later["live"] is False


def test_health_includes_packet_age_and_live() -> None:
    from pitwall.server.app import packet_age_ms

    hub = Hub()
    metrics = Metrics()
    state = make_state()
    snap = state.snapshot(0.0)
    hub.health_source = lambda: {
        "packet_age_ms": packet_age_ms(snap),
        "live": False,
    }
    client = TestClient(create_app(hub, ConfigStore(), metrics))
    h = client.get("/api/health").json()
    assert "packet_age_ms" in h
    assert "live" in h
    assert h["live"] is False


def test_health_includes_speech_only_when_speech_source_is_set() -> None:
    hub = Hub()
    client = TestClient(create_app(hub, ConfigStore(), Metrics()))
    assert "speech" not in client.get("/api/health").json()
    hub.speech_health_source = lambda: {"engine": "fake", "breaker_open": False}
    assert client.get("/api/health").json()["speech"] == {
        "engine": "fake",
        "breaker_open": False,
    }


class _FakeSocket:
    def __init__(self, stall: asyncio.Event | None = None) -> None:
        self.stall = stall
        self.frames: list[dict[str, object]] = []
        self.close_code: int | None = None

    async def send_text(self, data: str) -> None:
        if self.stall is not None:
            await self.stall.wait()
        self.frames.append(json.loads(data))

    async def close(self, code: int = 1000) -> None:
        self.close_code = code


class _StuckSocket(_FakeSocket):
    """send_text and close both wait on an event that never fires."""

    async def send_text(self, data: str) -> None:
        assert self.stall is not None
        await self.stall.wait()

    async def close(self, code: int = 1000) -> None:
        assert self.stall is not None
        await self.stall.wait()


async def _settle() -> None:
    for _ in range(5):
        await asyncio.sleep(0)


def test_frames_from_speaker_thread_keep_order_and_state() -> None:
    async def scenario() -> None:
        hub = Hub()
        hub.attach_loop(asyncio.get_running_loop())
        ws = _FakeSocket()
        hub.clients.add(ws)
        hub.speak(_call("c1"))

        def from_speaker() -> None:
            hub.spoken("c1", 1.0)
            hub.cancel("c1")

        await asyncio.to_thread(from_speaker)
        await _settle()
        assert [f["type"] for f in ws.frames] == ["call", "spoken", "cancel"]
        seqs = [f["seq"] for f in ws.frames]
        assert seqs == sorted(set(seqs))
        assert hub.recent_calls[0]["audio"] == "interrupted"

    asyncio.run(scenario())


def test_slow_client_is_evicted_and_fast_client_gets_every_frame() -> None:
    async def scenario() -> None:
        hub = Hub()
        hub.attach_loop(asyncio.get_running_loop())
        stall = asyncio.Event()
        slow = _FakeSocket(stall)
        fast = _FakeSocket()
        aborted: list[object] = []
        hub.abort_ws = aborted.append
        hub.clients.update({slow, fast})
        for _ in range(64):
            hub.broadcast("state", {})
            await asyncio.sleep(0)
        pending = list(hub._pending[slow])
        hub.broadcast("state", {})
        await _settle()
        assert slow not in hub.clients
        assert slow.close_code == 1013
        assert aborted == []
        assert all(task.cancelled() for task in pending)
        assert len(fast.frames) == 65

    asyncio.run(scenario())


def test_slow_client_eviction_aborts_when_close_stalls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("pitwall.server.hub.EVICT_CLOSE_S", 0.05)

    async def scenario() -> None:
        hub = Hub()
        hub.attach_loop(asyncio.get_running_loop())
        stall = asyncio.Event()
        slow = _StuckSocket(stall)
        fast = _FakeSocket()
        aborted: list[object] = []
        hub.abort_ws = aborted.append
        hub.clients.update({slow, fast})
        for _ in range(64):
            hub.broadcast("state", {})
            await asyncio.sleep(0)
        hub.broadcast("state", {})
        await asyncio.sleep(0.2)
        assert slow not in hub.clients
        assert aborted == [slow]
        assert len(fast.frames) == 65

    asyncio.run(scenario())


def test_spoken_queued_while_loop_busy_cancel_keeps_enqueue_order() -> None:
    """A busy dispatcher drain blocks the loop, so a spoken frame posted from
    the speaker thread stays queued while sink.cancel runs on the loop. The
    cancel must not overtake the spoken frame."""

    async def scenario() -> None:
        hub = Hub()
        hub.attach_loop(asyncio.get_running_loop())
        ws = _FakeSocket()
        hub.clients.add(ws)
        hub.speak(_call("c1"))

        posted = threading.Event()

        def from_speaker() -> None:
            hub.spoken("c1", 1.0)
            posted.set()

        thread = threading.Thread(target=from_speaker)
        thread.start()
        assert posted.wait(timeout=2)
        hub.cancel("c1")
        thread.join(timeout=2)
        await _settle()
        assert [f["type"] for f in ws.frames] == ["call", "spoken", "cancel"]
        assert hub.recent_calls[0]["audio"] == "interrupted"

    asyncio.run(scenario())


def test_abort_websocket_aborts_only_the_matching_connection() -> None:
    import uvicorn

    from pitwall.server.serve import PitwallServer

    config = uvicorn.Config(
        create_app(Hub(), ConfigStore(), Metrics()),
        host="127.0.0.1",
        port=0,
        log_level="warning",
    )
    server = PitwallServer(config)

    class _Transport:
        def __init__(self) -> None:
            self.aborted = False

        def abort(self) -> None:
            self.aborted = True

    class _Conn:
        def __init__(self, scope: object = None, transport: object = None) -> None:
            self.scope = scope
            self.transport = transport

    scope = {"type": "websocket", "path": "/ws"}
    match = _Conn(scope, _Transport())
    other = _Conn({"type": "websocket"}, _Transport())
    no_scope = _Conn(None, _Transport())
    server.server_state.connections.update({match, other, no_scope})

    server.abort_websocket(SimpleNamespace(scope=scope))

    assert match.transport.aborted
    assert not other.transport.aborted
    assert not no_scope.transport.aborted


@pytest.mark.slow
def test_evicted_slow_client_gets_tcp_abort() -> None:
    """Real uvicorn backend: with a full write buffer ws.close() stalls, so
    evicting a client that never reads must abort the TCP connection."""
    import uvicorn

    from pitwall.server.serve import PitwallServer

    hub = Hub()
    app = create_app(hub, ConfigStore(), Metrics())
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=0,
        log_level="warning",
        timeout_graceful_shutdown=2,
    )
    server = PitwallServer(config)

    listen = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listen.bind(("127.0.0.1", 0))
    listen.listen()
    port = listen.getsockname()[1]

    def run_server() -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        hub.attach_loop(loop)
        abort = getattr(server, "abort_websocket", None)
        if abort is not None:
            hub.abort_ws = abort
        loop.run_until_complete(server.serve(sockets=[listen]))

    thread = threading.Thread(target=run_server, daemon=True)
    thread.start()
    sock: socket.socket | None = None
    try:
        deadline = time.monotonic() + 5
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.01)
        assert server.started

        sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
        sock.settimeout(5)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        sock.sendall(
            (
                "GET /ws HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\n"
                "Sec-WebSocket-Version: 13\r\n"
                "\r\n"
            ).encode("ascii")
        )
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = sock.recv(4096)
            assert chunk, "websocket handshake failed"
            resp += chunk
        assert resp.startswith(b"HTTP/1.1 101")

        deadline = time.monotonic() + 5
        while not hub.clients and time.monotonic() < deadline:
            time.sleep(0.01)
        assert hub.clients

        # Never read again: fill the server's write buffer until the hub
        # evicts this client, then the graceful close must time out.
        pad = base64.b64encode(os.urandom(8192)).decode("ascii")
        for _ in range(256):
            hub.broadcast("state", {"pad": pad})
            time.sleep(0.001)

        # Keep the receive window closed while the stalled ws.close() hits
        # EVICT_CLOSE_S and the transport abort fires.
        time.sleep(2.5)

        sock.settimeout(0.5)
        deadline = time.monotonic() + 8
        closed = False
        while time.monotonic() < deadline:
            try:
                data = sock.recv(65536)
            except (ConnectionResetError, ConnectionAbortedError):
                closed = True
                break
            except TimeoutError:
                continue
            if data == b"":
                closed = True
                break
        if not closed:
            time.sleep(0.5)
            closed = not server.server_state.connections
        assert closed, "server kept the evicted client's TCP connection open"
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        if sock is not None:
            sock.close()
        listen.close()


def test_packet_age_ms_helper() -> None:
    from pitwall.server.app import packet_age_ms

    snap = make_state().snapshot(2.0)
    snap.last_packet_t = 1.5
    assert packet_age_ms(snap) == 500.0
    snap.last_packet_t = None
    assert packet_age_ms(snap) is None


def test_replay_hub_sink_emits_call(tmp_path) -> None:
    """build_engine with a Hub sink: a firing rule produces a call frame."""
    import asyncio

    from pitwall.audio.dispatcher import LogSink
    from pitwall.clock import VirtualClock
    from pitwall.engine import build_engine, run_replay
    from pitwall.net.recording import RecordingWriter
    from pitwall.protocol.header import PacketId

    # recording: race session + lap data on_track + car damage FL wing 30
    from .synth import pack_packet

    packets = (
        [pack_packet(PacketId.SESSION, {"session_type": 15}, session_time=t) for t in (0.0, 1.0)]
        + [
            pack_packet(
                PacketId.LAP_DATA,
                {"cars": {0: {"driver_status": 4, "current_lap_num": 5}}},
                session_time=t,
            )
            for t in (0.0, 1.0)
        ]
        + [
            pack_packet(
                PacketId.CAR_DAMAGE,
                {"cars": {0: {"front_left_wing_damage": 30}}},
                session_time=t,
            )
            for t in (0.5, 1.5)
        ]
    )
    path = tmp_path / "d.f1bin"
    with RecordingWriter(path, packet_format=2026) as w:
        for i, pkt in enumerate(packets):
            w.write_datagram(i * 0.5, pkt)

    hub = Hub()
    engine = build_engine(clock=VirtualClock(), sinks=[hub, LogSink()])
    asyncio.run(run_replay(path, engine, None))
    call_frames = [f for f in hub.outbox if f["type"] == "call"]
    assert call_frames
    assert any("wing" in f["payload"]["text"].lower() for f in call_frames)


def test_state_payload_stale_after_gap() -> None:
    """Snapshot built long after the last packet is not live."""
    from pitwall.server.app import state_payload

    snap = make_state().snapshot(5.0)
    payload = state_payload(snap, settings=ConfigStore().current(), metrics=Metrics(), quiet=False)
    assert payload["live"] is False
    assert payload["packet_age_ms"] is None

    # feed a packet, then snapshot 5 s later -> stale
    from pitwall.ingest import Ingest
    from pitwall.protocol.header import PacketId

    from .synth import pack_packet

    state2 = make_state()
    ingest2 = Ingest()
    state2.register(ingest2)
    ingest2.on_datagram(pack_packet(PacketId.LAP_DATA), 0.0)
    snap2 = state2.snapshot(5.0)
    payload2 = state_payload(
        snap2, settings=ConfigStore().current(), metrics=Metrics(), quiet=False
    )
    assert payload2["live"] is False
    assert payload2["packet_age_ms"] == 5000.0


def test_state_payload_tyre_window_follows_compound() -> None:
    from pitwall.server.app import state_payload

    settings = ConfigStore().current()
    c0 = state_payload(
        make_snapshot(tyre_compound=21),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    assert c0["tyre_window_c"] == [90.0, 125.0]
    other = state_payload(
        make_snapshot(tyre_compound=0),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    assert other["tyre_window_c"] == [80.0, 110.0]


def test_hub_recent_calls_track_audio_outcome() -> None:
    hub = Hub()
    for cid in ("a", "b", "c"):
        hub.speak(_call(cid))
    hub.spoken("a", _now)
    hub.cancel("a")
    hub.spoken("b", _now)
    hub.cancel("c")
    by_id = {c["id"]: c for c in hub.recent_calls}
    assert by_id["a"]["audio"] == "interrupted"
    assert by_id["b"]["audio"] == "started"
    assert by_id["c"]["audio"] == "dropped"
    assert all(isinstance(c["t"], float) for c in hub.recent_calls)


def test_state_payload_quali_zone() -> None:
    import math

    from pitwall.config.loader import ConfigStore
    from pitwall.metrics import Metrics
    from pitwall.server.app import state_payload
    from pitwall.state.session import Snapshot

    settings = ConfigStore().current()
    race = state_payload(
        Snapshot(now=1.0, session_kind="race"), settings=settings, metrics=Metrics(), quiet=False
    )
    assert race["quali"] is None
    garage = state_payload(
        Snapshot(
            now=1.0,
            session_kind="qualifying",
            phase="garage",
            release_clean=False,
            release_wait_s=7.0,
            release_gap_ahead_s=math.inf,
            cars_on_track=3,
            red_flag=True,
        ),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
        quiet_left_s=120.0,
    )
    assert garage["red_flag"] is True
    assert garage["quiet"] is True and garage["quiet_left_s"] == 120.0
    rel = garage["quali"]["release"]
    assert rel == {
        "clean": False,
        "wait_s": 7.0,
        "gap_ahead_s": None,
        "gap_behind_s": None,
        "cars_on_track": 3,
        "time_for_out_lap": True,
    }
    flying = state_payload(
        Snapshot(
            now=1.0,
            session_kind="qualifying",
            phase="flying",
            projected_lap_ms=90_700,
            quali_cutoff_ms=90_000,
            abort_advised=True,
        ),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    assert flying["quali"]["lap"] == {"projected_ms": 90_700, "delta_ms": 700, "abort": True}
    assert "release" not in flying["quali"]


def test_state_payload_race_lap_times() -> None:
    from pitwall.server.app import state_payload
    from pitwall.state.session import Snapshot

    settings = ConfigStore().current()
    race = state_payload(
        Snapshot(
            now=1.0,
            session_kind="race",
            player_recent_laps=(
                (23, 92_304, 30_500, 31_000, 30_804),
                (24, 92_104, 30_400, 31_000, 30_704),
            ),
        ),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    default = state_payload(Snapshot(now=1.0), settings=settings, metrics=Metrics(), quiet=False)

    assert race["race"]["recent_laps"] == [
        {"lap": 23, "time_ms": 92_304, "sectors_ms": [30_500, 31_000, 30_804]},
        {"lap": 24, "time_ms": 92_104, "sectors_ms": [30_400, 31_000, 30_704]},
    ]
    assert default["race"]["recent_laps"] == []


def test_state_payload_driver_rating() -> None:
    from pitwall.server.app import state_payload
    from pitwall.state.session import Snapshot

    settings = ConfigStore().current()
    payload = state_payload(
        Snapshot(
            now=1.0,
            driver_rating=0.62,
            driver_confidence=0.5,
            driver_rating_source="global",
        ),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    default = state_payload(Snapshot(now=1.0), settings=settings, metrics=Metrics(), quiet=False)

    assert payload["driver"] == {
        "rating": 0.62,
        "confidence": 0.5,
        "source": "global",
        "neutral": 0.5,
    }
    assert default["driver"] is None


def test_setup_live_payload_filters_to_track_contexts_and_session_mode() -> None:
    from pitwall.server.app import setup_live_payload, state_payload
    from pitwall.setup.evaluate import Recommendation

    def rec(param: str, mode: str, tier: str = "primary") -> Recommendation:
        return Recommendation(
            rec_id=f"setup:{mode}:{param}",
            rule_id="traction_limited" if param != "brake_bias" else "entry_instability",
            mode=mode,
            tier=tier,
            param=param,
            from_value=50.0,
            delta=-10.0 if param == "on_throttle" else 1.0,
            to_value=40.0 if param == "on_throttle" else 51.0,
            conf="low" if tier == "experiment" else "high",
            expect="test",
            tradeoff="test",
            evidence={},
            setup_state_id=None,
            session_type=15 if mode == "race" else 1,
            parc_ferme=0,
        )

    settings = ConfigStore().current()
    race = make_snapshot(
        session_kind="race",
        session_type=15,
        phase="flying",
        setup_advice=(
            rec("brake_bias", "race"),
            rec("on_throttle", "race", "experiment"),
            rec("front_wing", "race"),
        ),
    )
    advice = setup_live_payload(race, settings.setup_rules)
    assert advice is not None
    assert [item["param"] for item in advice] == ["brake_bias", "on_throttle"]
    payload = state_payload(race, settings=settings, metrics=Metrics(), quiet=False)
    assert payload["setup_live"] == advice

    practice = make_snapshot(
        session_kind="practice",
        session_type=1,
        phase="flying",
        setup_advice=(rec("on_throttle", "garage"), rec("on_throttle", "race")),
    )
    practice_advice = setup_live_payload(practice, settings.setup_rules)
    assert practice_advice is not None
    assert [item["param"] for item in practice_advice] == ["on_throttle"]

    assert (
        setup_live_payload(
            make_snapshot(session_kind="practice", session_type=1, phase="garage"),
            settings.setup_rules,
        )
        is None
    )
    assert (
        setup_live_payload(
            make_snapshot(session_kind="race", session_type=15, phase="pitting"),
            settings.setup_rules,
        )
        is None
    )


def test_state_payload_quali_pole_available_outside_cool_lap() -> None:
    from pitwall.config.loader import ConfigStore
    from pitwall.metrics import Metrics
    from pitwall.server.app import state_payload
    from pitwall.state.session import Snapshot

    settings = ConfigStore().current()
    payload = state_payload(
        Snapshot(
            now=1.0,
            session_kind="qualifying",
            phase="flying",
            pole_gap_ms=420,
            pole_driver="NORRIS",
            pole_sector_gaps_ms=(100, 350, -30),
            best_sectors_ms=(30_100, 40_350, 20_970),
            pole_sectors_ms=(30_000, 40_000, 21_000),
            pole_worst_sector=2,
        ),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    quali = payload["quali"]
    assert quali["pole"] == {
        "driver": "NORRIS",
        "gap_ms": 420,
        "sector_gaps_ms": [100, 350, -30],
        "sectors_ms": [30_100, 40_350, 20_970],
        "pole_sectors_ms": [30_000, 40_000, 21_000],
        "worst_sector": 2,
    }
    assert "cool" not in quali

    without_pole = state_payload(
        Snapshot(now=1.0, session_kind="qualifying", pole_gap_ms=0),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    assert without_pole["quali"]["pole"] is None


def test_state_payload_quali_teammate_benchmark() -> None:
    from pitwall.config.loader import ConfigStore
    from pitwall.metrics import Metrics
    from pitwall.server.app import state_payload
    from pitwall.state.session import Snapshot

    settings = ConfigStore().current()
    payload = state_payload(
        Snapshot(
            now=1.0,
            session_kind="qualifying",
            phase="flying",
            pole_gap_ms=420,
            pole_driver="NORRIS",
            best_sectors_ms=(30_100, 40_350, 20_970),
            teammate_driver="PIASTRI",
            teammate_gap_ms=-150,
            teammate_sector_gaps_ms=(-200, 80, -30),
            teammate_sectors_ms=(30_300, 40_270, 21_000),
            teammate_worst_sector=2,
        ),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    quali = payload["quali"]
    assert quali["teammate"] == {
        "driver": "PIASTRI",
        "gap_ms": -150,
        "sector_gaps_ms": [-200, 80, -30],
        "sectors_ms": [30_100, 40_350, 20_970],
        "teammate_sectors_ms": [30_300, 40_270, 21_000],
        "worst_sector": 2,
    }
    assert quali["pole"]["driver"] == "NORRIS"

    without_mate = state_payload(
        Snapshot(now=1.0, session_kind="qualifying", pole_gap_ms=420),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    assert without_mate["quali"]["teammate"] is None
    assert without_mate["quali"]["pole"] is not None


def test_pit_board_payload() -> None:
    from pitwall.protocol.layouts import Corners
    from pitwall.server.app import pit_board_payload
    from pitwall.state.pressure import PressureCall
    from pitwall.state.session import Snapshot

    assert pit_board_payload(Snapshot(now=1.0, phase="flying")) is None
    empty = pit_board_payload(Snapshot(now=1.0, phase="garage"))
    assert empty is not None
    assert empty["tyre_window_c"] == [88.0, 102.0]
    assert empty["run_fuel_per_lap_kg"] is None and empty["run_fuel_laps"] == 0
    assert [empty["tyres"][c]["avg_c"] for c in ("fl", "fr", "rl", "rr")] == [
        None,
        None,
        None,
        None,
    ]
    assert empty["sectors"] == {
        "mine_ms": [None, None, None],
        "lap_ms": None,
        "player_leads": False,
        "leader": None,
        "teammate": None,
    }
    calls = (
        PressureCall("fl", "front left", 85.0, "small", 0.0, 0.0, True, -0.2),
        PressureCall("rr", "rear right", 107.0, "medium", 0.4, 21.4),
        PressureCall("rl", "rear left", 107.0, "medium", 0.4, 21.4),
    )
    board = pit_board_payload(
        Snapshot(
            now=1.0,
            phase="garage",
            run_flying_s=90.0,
            run_tyre_inner_avg=Corners(rl=91.26, rr=92.48, fl=86.75, fr=0.0),
            run_fuel_per_lap_kg=1.624,
            run_fuel_laps=4,
            pressure_advice=calls,
            pressure_advice_text="rears up 0.4",
            setup_tyre_pressure=Corners(rl=21.0, rr=21.4, fl=22.5, fr=23.0),
            setup={"front_wing": 12},
            fuel_remaining_laps=1.6,
            player_best_lap_ms=85_000,
            best_sectors_ms=(28_100, 28_200, 28_300),
            pole_gap_ms=450,
            pole_sectors_ms=(28_000, 28_100, 28_000),
            pole_sector_gaps_ms=(100, 100, 300),
            teammate_gap_ms=-200,
            teammate_sectors_ms=(28_200, 0, 28_250),
            teammate_sector_gaps_ms=(-100, 0, 50),
            pole_driver="VERSTAPPEN",
        ),
        {
            "fuel_push_need_laps": 0.9,
            "pressure_window_low_c": 89.0,
            "pressure_window_high_c": 101.0,
        },
    )
    assert board is not None
    t = board["tyres"]
    assert t["fl"]["limited"] and t["fl"]["edge"] == "min" and t["fl"]["target_psi"] is None
    assert t["rl"]["target_psi"] == 21.4 and not t["rl"]["applied"]
    assert t["rr"]["applied"]  # already dialled in
    assert [t[c]["avg_c"] for c in ("fl", "fr", "rl", "rr")] == [86.8, None, 91.3, 92.5]
    assert board["tyre_window_c"] == [89.0, 101.0]
    assert board["run_fuel_per_lap_kg"] == 1.62 and board["run_fuel_laps"] == 4
    assert board["sectors"] == {
        "mine_ms": [28_100, 28_200, 28_300],
        "lap_ms": 85_000,
        "player_leads": False,
        "leader": {
            "driver": "VERSTAPPEN",
            "sectors_ms": [28_000, 28_100, 28_000],
            "gaps_ms": [100, 100, 300],
            "gap_ms": 450,
        },
        "teammate": {
            "driver": None,
            "sectors_ms": [28_200, None, 28_250],
            "gaps_ms": [-100, None, 50],
            "gap_ms": -200,
        },
    }
    assert t["fr"] == {
        "psi": 23.0,
        "target_psi": None,
        "delta_psi": 0.0,
        "limited": False,
        "edge": None,
        "avg_c": None,
        "applied": False,
    }
    assert board["setup"] == {"front_wing": 12}
    assert board["fuel_need_laps"] == 0.9 and board["has_advice"]


def test_strategy_payload_race_contract() -> None:
    """Zone F contract: pit window, immediate neighbours only, stint plan,
    backend-owned fuel delta; absent outside races."""
    import dataclasses

    from pitwall.server.app import state_payload, strategy_payload
    from pitwall.state.session import Snapshot

    store = ConfigStore()
    store.poll(0.0)
    settings = store.current()
    assert strategy_payload(Snapshot(now=0.0)) is None
    snap = dataclasses.replace(
        Snapshot(now=0.0),
        session_type=15,
        session_kind="race",
        race_phase="racing",
        lap_num=20,
        laps_remaining=38,
        tyre_visual=17,
        pit_window_start=26,
        pit_window_end=28,
        pit_plan="undercut",
        pit_plan_lap=26,
        rival_ahead_idx=3,
        rival_ahead_pos=4,
        rival_ahead_name="Norris",
        rival_ahead_in_pit_lane=True,
        rival_ahead_compound=18,
        rival_ahead_pace_ms=91_200,
        predicted_lap_ms=91_000,
        gap_ahead_s=1.4,
        gap_trend_ahead_s=0.3,
        rival_behind_idx=5,
        rival_behind_pos=6,
        rival_behind_name="Leclerc",
        rival_behind_in_pit_lane=True,
        gap_behind_s=0.8,
        undercut_s=1.2,
        fuel_margin_laps=0.4,
        fuel_source="fit",
    )
    s = strategy_payload(snap, settings.thresholds)
    assert s is not None
    assert s["pit_window"] == {"start": 26, "end": 28}
    assert s["ahead"]["pos"] == 4 and s["ahead"]["compound"] == "HARD"
    assert s["ahead"]["pace_delta_s"] == 0.2 and s["ahead"]["gap_trend_s"] == 0.3
    assert s["behind"]["overtake"] is True and s["ahead"]["overtake"] is False
    assert s["ahead"]["in_pit_lane"] and s["behind"]["in_pit_lane"]
    assert s["undercut_s"] == 1.2 and s["fuel_delta_laps"] == 0.4
    assert "L26–28" in s["stint_plan"]
    body = state_payload(snap, settings=settings, metrics=Metrics(), quiet=False, page="car")
    assert body["strategy"]["ahead"]["name"] == "Norris"
    assert body["race"]["rival_ahead"]["in_pit_lane"]
    assert body["race"]["rival_behind"]["in_pit_lane"]
    assert body["page"] == "car" and "car" in body["pages"]
    assert body["track_info"]["gap_ahead_s"] == 1.4
    assert body["setup"] is None


def test_strategy_payload_overtake_2026() -> None:
    import dataclasses

    from pitwall.server.app import strategy_payload
    from pitwall.state.session import Snapshot

    snap = dataclasses.replace(
        Snapshot(now=0.0),
        session_type=15,
        session_kind="race",
        race_phase="racing",
        regulations_2026=True,
        rival_ahead_idx=3,
        gap_ahead_s=0.4,
        rival_ahead_overtake=False,
        rival_behind_idx=5,
        gap_behind_s=2.5,
        rival_behind_overtake=True,
        overtake_available=1,
        overtake_active=0,
        active_aero_mode=1,
    )
    s = strategy_payload(snap, {"drs_detection_gap_s": 1.0})
    assert s is not None
    assert s["ahead"]["overtake"] is False and s["behind"]["overtake"] is True
    assert s["overtake"] is False and s["overtake_earned"] is True and s["aero_mode"] == 1
    active = strategy_payload(dataclasses.replace(snap, overtake_active=1))
    assert active is not None and active["overtake"] is True and active["overtake_earned"] is False
    sc = strategy_payload(dataclasses.replace(snap, safety_car_status=1))
    assert sc is not None and sc["behind"]["overtake"] is False


def test_strategy_payload_named_plans() -> None:
    """Named plans A/B/C, active plan and on-plan state (docs/15 zone F)."""
    import dataclasses

    from pitwall.server.app import strategy_payload
    from pitwall.state.session import Snapshot
    from pitwall.strategy.plans import StrategyPlan

    base = dataclasses.replace(
        Snapshot(now=0.0),
        session_type=15,
        session_kind="race",
        race_phase="racing",
        lap_num=20,
        laps_remaining=38,
        tyre_visual=17,
    )
    s = strategy_payload(base)
    assert s is not None
    assert s["plans"] == [] and s["active_plan"] is None and s["on_plan"] is None
    assert s["plan_switch"] is None
    plans = (
        StrategyPlan("A", "primary", (17, 18), (27,), (26, 28), 5000.0, 0.0),
        StrategyPlan(
            "B",
            "alternative",
            (17, 18, 16),
            (18, 40),
            (17, 19),
            5004.2,
            4.2,
            delta_sd_s=1.7,
            switch_prob=0.96,
        ),
        StrategyPlan("C", "reactive", (17, 18), (20,), (20, 20), 4990.0, -10.0),
    )
    snap = dataclasses.replace(
        base,
        plans=plans,
        active_plan="B",
        on_plan=False,
        plan_off_s=4.2,
        plan_off_prob=0.97,
        plan_target_lap=18,
        plan_switch_count=1,
        plan_switched_from="A",
        plan_switch_reason="pace",
        plan_switch_lap=15,
    )
    s = strategy_payload(snap)
    assert s is not None
    assert [p["id"] for p in s["plans"]] == ["A", "B", "C"]
    a, b, c = s["plans"]
    assert a["label"] == "1-stop M-H" and a["stops"] == 1 and a["window"] == [26, 28]
    assert a["compounds"] == ["MEDIUM", "HARD"] and a["stop_laps"] == [27]
    assert b["active"] and not a["active"] and b["delta_s"] == 4.2 and b["stops"] == 2
    assert b["delta_sd_s"] == 1.7 and b["switch_prob"] == 0.96
    assert c["kind"] == "reactive" and c["delta_s"] == -10.0
    assert s["active_plan"] == "B" and s["on_plan"] is False and s["plan_off_s"] == 4.2
    assert s["plan_off_prob"] == 0.97
    assert s["plan_target_lap"] == 18
    assert s["plan_switch"] == {"from": "A", "reason": "pace", "lap": 15}
    assert s["plan_next_compound"] is None and s["fit_mismatch"] is None


def test_strategy_payload_completed_reactive_plan() -> None:
    """Plan C whose only stop is done reaches the dashboard with stops == 0
    and no stop laps, so the client can drop the BOX NOW card."""
    import dataclasses

    from pitwall.server.app import strategy_payload
    from pitwall.state.session import Snapshot
    from pitwall.strategy.plans import StrategyPlan

    snap = dataclasses.replace(
        Snapshot(now=0.0),
        session_type=15,
        session_kind="race",
        race_phase="racing",
        lap_num=48,
        laps_remaining=12,
        tyre_visual=18,
        plans=(
            StrategyPlan("A", "primary", (18,), (), (0, 0), 1087.8, 0.0),
            StrategyPlan("C", "reactive", (18,), (), (0, 0), 1080.0, -7.8),
        ),
        active_plan="C",
        on_plan=True,
    )
    s = strategy_payload(snap)
    assert s is not None
    c = next(p for p in s["plans"] if p["id"] == "C")
    assert c["kind"] == "reactive" and c["active"] is True
    assert c["stops"] == 0 and c["stop_laps"] == [] and c["window"] is None
    assert c["compounds"] == ["HARD"]


def test_strategy_payload_next_compound_and_fit_mismatch() -> None:
    """Report a fitted-tyre mismatch from the engine's stop latch."""
    import dataclasses

    from pitwall.server.app import strategy_payload
    from pitwall.state.session import Snapshot

    snap = dataclasses.replace(
        Snapshot(now=0.0),
        session_type=15,
        session_kind="race",
        race_phase="in_lap",
        lap_num=27,
        laps_remaining=30,
        tyre_visual=17,
        active_plan="A",
        plan_next_compound="hard",
    )
    s = strategy_payload(snap)
    assert s is not None
    assert s["plan_next_compound"] == "HARD" and s["fit_mismatch"] is None
    latched = dataclasses.replace(
        snap,
        race_phase="vsc",
        stop_plan="A",
        stop_expected_compound="HARD",
        tyre_visual=16,
    )
    mismatch = strategy_payload(latched)
    assert mismatch is not None
    assert mismatch["fit_mismatch"] == {"plan": "A", "expected": "HARD", "fitted": "SOFT"}
    ok = strategy_payload(dataclasses.replace(latched, tyre_visual=18))
    assert ok is not None and ok["fit_mismatch"] is None
    later = strategy_payload(dataclasses.replace(latched, race_phase="racing", tyre_visual=16))
    assert later is not None
    assert later["fit_mismatch"] == {"plan": "A", "expected": "HARD", "fitted": "SOFT"}
    cleared = strategy_payload(
        dataclasses.replace(latched, stop_expected_compound="", tyre_visual=16)
    )
    assert cleared is not None
    assert cleared["fit_mismatch"] is None


def test_strategy_payload_battle_second_cars_swaps_and_wear() -> None:
    import dataclasses
    import math

    from pitwall.server.app import strategy_payload
    from pitwall.state.session import Snapshot

    snap = dataclasses.replace(
        Snapshot(now=0.0),
        session_type=15,
        session_kind="race",
        race_phase="racing",
        regulations_2026=True,
        rival_ahead2_pos=2,
        rival_ahead2_name="PIASTRI",
        rival_ahead2_gap_s=3.2,
        rival_ahead2_overtake=True,
        rival_behind2_pos=7,
        rival_behind2_name="HADJAR",
        rival_behind2_gap_s=math.inf,
        battle_swaps=3,
        battle_catch_prob=0.64,
        battle_chase_prob=0.38,
        wear_hot_corner="front left",
        wear_hot_rate=1.8,
    )
    s = strategy_payload(snap)
    assert s is not None
    b = s["battle"]
    assert b["ahead2"] == {"pos": 2, "name": "PIASTRI", "gap_s": 3.2, "overtake": True}
    assert b["behind2"]["gap_s"] is None and b["behind2"]["overtake"] is False
    assert b["swaps"] == 3
    assert b["catch_prob"] == 0.64 and b["chase_prob"] == 0.38
    sc = strategy_payload(dataclasses.replace(snap, safety_car_status=1))
    assert sc is not None and sc["battle"]["ahead2"]["overtake"] is False
    legacy = strategy_payload(dataclasses.replace(snap, regulations_2026=False))
    assert legacy is not None and legacy["battle"]["ahead2"]["overtake"] is False
    none = strategy_payload(dataclasses.replace(snap, rival_ahead2_pos=0))
    assert none is not None and none["battle"]["ahead2"] is None
    assert s["tyres"]["wear_hot_corner"] == "front left"
    assert s["tyres"]["wear_hot_rate"] == 1.8
    cool = strategy_payload(dataclasses.replace(snap, wear_hot_corner=""))
    assert cool is not None
    assert cool["tyres"]["wear_hot_corner"] is None
    assert cool["tyres"]["wear_hot_rate"] is None


def test_track_payload_crossover_min_pct() -> None:
    from pitwall.server.app import track_payload
    from pitwall.state.session import Snapshot

    snap = Snapshot(
        now=0.0,
        weather_crossover="to_inter",
        weather_crossover_pct=70,
        weather_crossover_min=30,
    )
    t = track_payload(snap)
    assert (t["weather_crossover_min"], t["weather_crossover_pct"]) == (30, 70)
    empty = track_payload(Snapshot(now=0.0))
    assert empty["weather_crossover_min"] is None
    assert empty["weather_crossover_pct"] is None


def test_state_payload_corner_slow_ema_and_lockup() -> None:
    from pitwall.protocol.layouts import Corners
    from pitwall.server.app import state_payload
    from pitwall.state.session import Snapshot

    settings = ConfigStore().current()
    snap = Snapshot(
        now=1.0,
        session_kind="race",
        tyre_inner_ema_slow=Corners(rl=93.0, rr=94.0, fl=91.0, fr=92.0),
        lockup_wheel="front left",
    )
    body = state_payload(snap, settings=settings, metrics=Metrics(), quiet=False)
    tyres = body["tyres"]
    assert tyres["fl"]["tyre_inner_ema_slow"] == 91.0
    assert tyres["fl"]["lockup"] is True
    assert tyres["fr"]["lockup"] is False
    assert tyres["rl"]["lockup"] is False
    assert tyres["rr"]["lockup"] is False


@pytest.mark.parametrize(
    ("inner", "expected"),
    [(93.0, "OK"), (88.0, "COLD"), (106.0, "HOT"), (89.6, "OK")],
)
def test_state_payload_tyre_status_uses_widened_window_and_display_rounding(
    inner: float, expected: str
) -> None:
    from pitwall.protocol.layouts import Corners
    from pitwall.server.app import state_payload

    settings = ConfigStore().current()
    settings.thresholds["tyre_inner_cold_by_compound_c"] = {17: 95.0}
    settings.thresholds["tyre_inner_hot_by_compound_c"] = {17: 100.0}
    settings.thresholds["tyre_window_min_width_c"] = 15.0
    snap = make_snapshot(
        tyre_compound=17,
        tyre_inner_ema_fast=Corners(inner, inner, inner, inner),
    )

    body = state_payload(snap, settings=settings, metrics=Metrics(), quiet=False)

    assert {corner["status"] for corner in body["tyres"].values()} == {expected}


def test_state_payload_infringements() -> None:
    from pitwall.server.app import state_payload

    store = ConfigStore()
    store.poll(0.0)
    settings = store.current()
    snap = make_snapshot(
        session_type=15,
        session_kind="race",
        warnings=7,
        track_warning_count=2,
        cut_warning_count=1,
        limit_warning_count=1,
        penalty_s=3,
    )

    body = state_payload(snap, settings=settings, metrics=Metrics(), quiet=False)

    assert body["race"]["infringements"] == {
        "corner_cuts": 2,
        "cut_warns": 1,
        "limit_warns": 1,
        "warnings": 7,
        "penalty_s": 3,
        "warn_at": 3,
    }


def test_state_payload_session_label_and_weekend() -> None:
    from pitwall.config.loader import ConfigStore
    from pitwall.metrics import Metrics
    from pitwall.server.app import state_payload
    from pitwall.state.session import Snapshot

    settings = ConfigStore().current()
    structure = (1, 10, 11, 12, 15, 5, 6, 7, 16)
    sprint = state_payload(
        Snapshot(now=1.0, session_kind="race", session_type=15, weekend_structure=structure),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    assert sprint["session_label"] == "Sprint"
    assert sprint["weekend"] == ["FP1", "SQ1", "SQ2", "SQ3", "Sprint", "Q1", "Q2", "Q3", "Race"]
    race = state_payload(
        Snapshot(now=1.0, session_kind="race", session_type=16, weekend_structure=structure),
        settings=settings,
        metrics=Metrics(),
        quiet=False,
    )
    assert race["session_label"] == "Race"


def test_pit_board_shows_in_race_while_in_pit_lane() -> None:
    from typing import Any

    from pitwall.config.loader import ConfigStore
    from pitwall.metrics import Metrics
    from pitwall.server.app import pit_board_payload, state_payload
    from pitwall.state.session import Snapshot

    race: dict[str, Any] = {
        "now": 1.0,
        "session_type": 15,
        "session_kind": "race",
        "phase": "in_lap",
        "pole_gap_ms": 700,
    }
    assert pit_board_payload(Snapshot(**race)) is None
    board = pit_board_payload(Snapshot(**race, pit_status=1, pole_driver="NORRIS"))
    assert board is not None
    assert board["show_release"] is False
    assert board["sectors"]["leader"]["driver"] == "NORRIS"
    assert {"tyres", "tyre_window_c", "setup", "setup_advice"} <= board.keys()
    assert pit_board_payload(Snapshot(**race, pit_status=2)) is not None
    assert pit_board_payload(Snapshot(**{**race, "phase": "out_lap"})) is None
    garage = pit_board_payload(
        Snapshot(now=1.0, session_type=5, session_kind="qualifying", phase="garage")
    )
    assert garage is not None and garage["show_release"] is True
    payload = state_payload(
        Snapshot(**race, pit_status=1),
        settings=ConfigStore().current(),
        metrics=Metrics(),
        quiet=False,
    )
    assert payload["pit_board"] is not None


def test_strategy_payload_sc_ladder() -> None:
    import dataclasses

    from pitwall.server.app import strategy_payload
    from pitwall.state.session import Snapshot
    from pitwall.strategy.scverdict import ScRow, ScVerdict

    base = dataclasses.replace(
        Snapshot(now=0.0), session_kind="race", race_phase="sc", lap_num=5, laps_remaining=30
    )
    s = strategy_payload(base)
    assert s is not None and s["sc_ladder"] is None
    rows = (
        ScRow(18, False, 1, 30.0, 30, 14.0, 16.0, 0.9, True, 3000.0),
        ScRow(16, False, 0, 10.0, 10, 14.0, -4.0, 0.1, False, None),
        ScRow(17, True, 1, 8.0, 8, 14.0, float("inf"), 0.0, False, None),
    )
    verdict = ScVerdict(18, "fastest", 14.0, 1.0, 0.75, rows, (17, 18), True)
    s = strategy_payload(dataclasses.replace(base, sc_verdict=verdict))
    assert s is not None
    ladder = s["sc_ladder"]
    assert ladder["need"] == 14.0
    hard, soft, current = ladder["rows"]
    assert hard == {
        "compound": "HARD",
        "current": False,
        "no_set": False,
        "life": 30.0,
        "need": 14.0,
        "margin": 16.0,
        "survives": True,
    }
    assert soft["no_set"] is True and soft["margin"] == -4.0 and soft["survives"] is False
    assert current["current"] is True and current["no_set"] is False
    assert current["margin"] is None and current["life"] is None
    assert "pick" not in ladder and "reason" not in ladder


def test_sc_ladder_headline_follows_the_call() -> None:
    from pitwall.server.app import _sc_ladder
    from pitwall.strategy.scverdict import ScRow, ScVerdict

    rows = (ScRow(17, False, 1, 20.0, 20, 14.0, 6.0, 0.9, True, 1000.0),)
    flag = ScVerdict(17, "medium to the flag", 14.0, 10.0, 0.6, rows, (17, 17), True)
    two = ScVerdict(17, "medium, two stops", 14.0, 10.0, 0.6, rows, (17, 17, 17), False)
    stay = ScVerdict(0, "stay out, nothing reaches the flag", 14.0, 10.0, 0.6, rows, (), False)

    assert _sc_ladder(stay, "stay")["headline"] == "STAY OUT"
    assert _sc_ladder(flag, "box")["headline"] == "BOX, MED TO END"
    assert _sc_ladder(two, "box")["headline"] == "BOX, MED"
    assert _sc_ladder(flag, "")["headline"] is None


def test_dashboard_v3_ux_markup_styles_and_logic() -> None:
    client, _ = _app()
    html = client.get("/").text
    for token in (
        'id="ico-vol-max"',
        'id="dm-clean"',
        'id="battle-you"',
        'id="col-left"',
        '<button id="mindset"',
    ):
        assert token in html

    js = client.get("/static/app.js").text
    assert 'p.volume.label === "low" ? "ico-vol"' in js
    assert 'p.volume.label === "max" ? "ico-vol-max"' in js
    assert "function fitLeft()" in js

    css = client.get("/static/style.css").text
    assert "@media (max-width: 1100px) and (orientation: landscape)" in css
    assert "@media (max-height: 760px) and (orientation: landscape)" in css
    assert "c-flash" not in css
