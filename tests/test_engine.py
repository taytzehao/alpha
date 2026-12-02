import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from core.pokeleague.engine import MAX_BATCH, BattleEngine, BattleResult, BattleSummary, EngineError

GARCHOMP = {"species": "garchomp", "ability": "rough-skin", "moves": ["earthquake"], "level": 50}
MAGIKARP = {"species": "magikarp", "ability": "swift-swim", "moves": ["splash"], "level": 50}


@pytest.fixture
def fake_engine():
    """A stand-in engine that records each request and sends back ``reply`` (or ``reply(body)``)."""
    fake = SimpleNamespace(
        received=[],
        reply={"status": 200, "body": {"winner": "p1", "turns": 2, "seed": 3, "log": ["|win|p1"]}},
    )

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b'{"status": "ok"}'
            self.send_response(200 if self.path == "/health" else 404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            length = int(self.headers["Content-Length"])
            request = json.loads(self.rfile.read(length))
            fake.received.append((self.path, request))
            reply = fake.reply(request) if callable(fake.reply) else fake.reply
            body = json.dumps(reply["body"]).encode()
            self.send_response(reply["status"])
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fake.url = f"http://127.0.0.1:{server.server_port}"
    yield fake
    server.shutdown()
    server.server_close()


def test_battle_sends_both_teams_and_the_seed(fake_engine):
    BattleEngine(fake_engine.url).battle([GARCHOMP], [MAGIKARP], seed=3)

    assert fake_engine.received == [("/battle", {"p1": [GARCHOMP], "p2": [MAGIKARP], "seed": 3})]


def test_battle_without_a_seed_lets_the_engine_pick_one(fake_engine):
    BattleEngine(fake_engine.url).battle([GARCHOMP], [MAGIKARP])

    assert fake_engine.received == [("/battle", {"p1": [GARCHOMP], "p2": [MAGIKARP]})]


def test_battle_returns_the_engine_result(fake_engine):
    result = BattleEngine(fake_engine.url).battle([GARCHOMP], [MAGIKARP], seed=3)

    assert result == BattleResult(winner="p1", turns=2, seed=3, log=["|win|p1"])


def test_battle_can_ask_for_the_strongest_move_ai(fake_engine):
    BattleEngine(fake_engine.url).battle([GARCHOMP], [MAGIKARP], seed=3, ai="strongest")

    assert fake_engine.received[0][1]["ai"] == "strongest"


def echo_batch(request):
    """Reply to /battles with p1 winning every battle, keeping HP to half."""
    return {"status": 200, "body": {"results": [
        {"opponent": i, "seed": seed, "winner": "p1", "turns": 4, "hp": {"p1": 0.5, "p2": 0}}
        for i in range(len(request["opponents"]))
        for seed in request["seeds"]
    ]}}


def test_battles_sends_the_team_opponents_seeds_and_ai(fake_engine):
    fake_engine.reply = echo_batch

    results = BattleEngine(fake_engine.url).battles([GARCHOMP], [[MAGIKARP]], seeds=[1, 2], ai="strongest")

    assert fake_engine.received == [
        ("/battles", {"p1": [GARCHOMP], "opponents": [[MAGIKARP]], "seeds": [1, 2], "ai": "strongest"})
    ]
    assert results == [
        BattleSummary(opponent=0, seed=1, winner="p1", turns=4, hp=0.5, foe_hp=0.0),
        BattleSummary(opponent=0, seed=2, winner="p1", turns=4, hp=0.5, foe_hp=0.0),
    ]
    assert results[0].won and results[0].margin == 0.5


def test_big_batches_are_split_into_requests_the_engine_accepts(fake_engine):
    fake_engine.reply = echo_batch
    opponents = [[MAGIKARP]] * 5
    seeds = list(range(200))

    results = BattleEngine(fake_engine.url).battles([GARCHOMP], opponents, seeds)

    assert [len(body["opponents"]) * len(body["seeds"]) for _, body in fake_engine.received] == [400, 400, 200]
    assert all(len(body["opponents"]) * len(body["seeds"]) <= MAX_BATCH for _, body in fake_engine.received)
    assert [r.opponent for r in results[::200]] == [0, 1, 2, 3, 4]


def test_no_opponents_means_no_battles(fake_engine):
    assert BattleEngine(fake_engine.url).battles([GARCHOMP], [], seeds=[1]) == []
    assert fake_engine.received == []


def test_rejected_battle_raises_with_the_engine_message(fake_engine):
    fake_engine.reply = {"status": 400, "body": {"error": "p1[0]: unknown species 'notamon'"}}

    with pytest.raises(EngineError, match="unknown species 'notamon'"):
        BattleEngine(fake_engine.url).battle([GARCHOMP], [MAGIKARP])


def test_unreachable_engine_raises():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        closed_port = sock.getsockname()[1]

    with pytest.raises(EngineError, match="unreachable"):
        BattleEngine(f"http://127.0.0.1:{closed_port}").battle([GARCHOMP], [MAGIKARP])


def test_a_dropped_connection_raises_an_engine_error():
    """An engine worker that dies mid-request closes the connection without a reply."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen()

    def accept_and_hang_up():
        conn, _ = server.accept()
        conn.recv(65536)
        conn.close()

    threading.Thread(target=accept_and_hang_up, daemon=True).start()
    try:
        with pytest.raises(EngineError, match="closed the connection"):
            BattleEngine(f"http://127.0.0.1:{server.getsockname()[1]}").battles([GARCHOMP], [[MAGIKARP]], [1])
    finally:
        server.close()


def test_healthy_engine_says_so(fake_engine):
    assert BattleEngine(fake_engine.url).healthy()


def test_unreachable_engine_is_not_healthy():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        closed_port = sock.getsockname()[1]

    assert not BattleEngine(f"http://127.0.0.1:{closed_port}").healthy()


def test_from_env_uses_engine_url(monkeypatch):
    monkeypatch.setenv("ENGINE_URL", "http://engine:3000")

    assert BattleEngine.from_env().base_url == "http://engine:3000"


def test_from_env_defaults_to_localhost(monkeypatch):
    monkeypatch.delenv("ENGINE_URL", raising=False)

    assert BattleEngine.from_env().base_url == "http://localhost:3000"
