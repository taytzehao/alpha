import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from core.pokeleague.engine import BattleEngine, BattleResult, EngineError

GARCHOMP = {"species": "garchomp", "ability": "rough-skin", "moves": ["earthquake"], "level": 50}
MAGIKARP = {"species": "magikarp", "ability": "swift-swim", "moves": ["splash"], "level": 50}


@pytest.fixture
def fake_engine():
    """A stand-in engine that records each request and sends back ``reply``."""
    fake = SimpleNamespace(
        received=[],
        reply={"status": 200, "body": {"winner": "p1", "turns": 2, "seed": 3, "log": ["|win|p1"]}},
    )

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers["Content-Length"])
            fake.received.append((self.path, json.loads(self.rfile.read(length))))
            body = json.dumps(fake.reply["body"]).encode()
            self.send_response(fake.reply["status"])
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


def test_from_env_uses_engine_url(monkeypatch):
    monkeypatch.setenv("ENGINE_URL", "http://engine:3000")

    assert BattleEngine.from_env().base_url == "http://engine:3000"


def test_from_env_defaults_to_localhost(monkeypatch):
    monkeypatch.delenv("ENGINE_URL", raising=False)

    assert BattleEngine.from_env().base_url == "http://localhost:3000"
