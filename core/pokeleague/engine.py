"""Client for the battle engine: Pokémon Showdown's simulator running as a sidecar (``engine/``).

A team is a list of Showdown sets, for example::

    {"species": "garchomp", "ability": "rough-skin", "moves": ["earthquake"],
     "level": 50, "nature": "serious", "ivs": {"hp": 31, ...}, "evs": {"hp": 0, ...}}

PokeAPI names work as they are. The season's rules decide level, IVs, EVs and
nature; the engine only simulates.
"""

from __future__ import annotations

import http.client
import json
import os
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

DEFAULT_URL = "http://localhost:3000"
MAX_BATCH = 500
"""The most battles the engine runs in one ``/battles`` request."""

Team = Sequence[Mapping[str, Any]]


class EngineError(RuntimeError):
    """The engine rejected the battle or could not be reached."""


@dataclass(frozen=True)
class BattleResult:
    winner: str | None
    """``"p1"``, ``"p2"``, or ``None`` for a tie."""
    turns: int
    seed: int
    """Battling the same teams with this seed replays the same battle."""
    log: list[str]
    """Showdown protocol lines (``|move|p1a: Garchomp|Earthquake|...``)."""


@dataclass(frozen=True)
class BattleSummary:
    """One battle from a batch: our team (p1) against ``opponents[opponent]``."""

    opponent: int
    seed: int
    winner: str | None
    turns: int
    hp: float
    """Our team's average share of HP left, 0 to 1."""
    foe_hp: float

    @property
    def won(self) -> bool:
        return self.winner == "p1"

    @property
    def margin(self) -> float:
        """HP left minus the foe's: how close the battle was, -1 to 1."""
        return self.hp - self.foe_hp


class BattleEngine:
    def __init__(self, base_url: str, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    @classmethod
    def from_env(cls) -> BattleEngine:
        return cls(os.environ.get("ENGINE_URL", DEFAULT_URL))

    def healthy(self, timeout: float = 2.0) -> bool:
        """True if the engine answers its health check."""
        try:
            with urllib.request.urlopen(self.base_url + "/health", timeout=timeout) as response:
                return json.load(response).get("status") == "ok"
        except (OSError, ValueError):
            return False

    def battle(self, p1: Team, p2: Team, seed: int | None = None, ai: str | None = None) -> BattleResult:
        payload: dict[str, Any] = {"p1": [dict(s) for s in p1], "p2": [dict(s) for s in p2]}
        if seed is not None:
            payload["seed"] = seed
        if ai is not None:
            payload["ai"] = ai
        body = self._post("/battle", payload)
        return BattleResult(winner=body["winner"], turns=body["turns"], seed=body["seed"], log=body["log"])

    def battles(
        self,
        p1: Team,
        opponents: Sequence[Team],
        seeds: Sequence[int],
        ai: str = "random",
        timeout: float | None = None,
    ) -> list[BattleSummary]:
        """``p1`` against every opponent with every seed, opponent by opponent.

        Splits the work into requests of at most ``MAX_BATCH`` battles.
        """
        if len(seeds) > MAX_BATCH:
            raise ValueError(f"at most {MAX_BATCH} seeds per call")
        team = [dict(s) for s in p1]
        per_request = max(1, MAX_BATCH // max(1, len(seeds)))
        results = []
        for start in range(0, len(opponents), per_request):
            group = [[dict(s) for s in o] for o in opponents[start : start + per_request]]
            payload = {"p1": team, "opponents": group, "seeds": list(seeds), "ai": ai}
            for r in self._post("/battles", payload, timeout)["results"]:
                results.append(
                    BattleSummary(
                        opponent=start + r["opponent"],
                        seed=r["seed"],
                        winner=r["winner"],
                        turns=r["turns"],
                        hp=float(r["hp"]["p1"]),
                        foe_hp=float(r["hp"]["p2"]),
                    )
                )
        return results

    def _post(self, path: str, payload: dict[str, Any], timeout: float | None = None) -> dict[str, Any]:
        request = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            raise EngineError(_error_message(error)) from error
        except (urllib.error.URLError, TimeoutError) as error:
            reason = getattr(error, "reason", error)
            raise EngineError(f"battle engine unreachable at {self.base_url}: {reason}") from error
        except (http.client.HTTPException, ConnectionError) as error:
            # A worker that dies mid-battle drops the connection; the cluster starts another.
            raise EngineError(f"battle engine closed the connection: {error}") from error


def _error_message(error: urllib.error.HTTPError) -> str:
    try:
        return json.load(error)["error"]
    except (ValueError, KeyError, TypeError):
        return f"battle engine returned HTTP {error.code}"
