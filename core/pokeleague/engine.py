"""Client for the battle engine: Pokémon Showdown's simulator running as a sidecar (``engine/``).

A team is a list of Showdown sets, for example::

    {"species": "garchomp", "ability": "rough-skin", "moves": ["earthquake"],
     "level": 50, "nature": "serious", "ivs": {"hp": 31, ...}, "evs": {"hp": 0, ...}}

PokeAPI names work as they are. The season's rules decide level, IVs, EVs and
nature; the engine only simulates.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

DEFAULT_URL = "http://localhost:3000"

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


class BattleEngine:
    def __init__(self, base_url: str, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    @classmethod
    def from_env(cls) -> BattleEngine:
        return cls(os.environ.get("ENGINE_URL", DEFAULT_URL))

    def battle(self, p1: Team, p2: Team, seed: int | None = None) -> BattleResult:
        payload: dict[str, Any] = {"p1": [dict(s) for s in p1], "p2": [dict(s) for s in p2]}
        if seed is not None:
            payload["seed"] = seed
        body = self._post("/battle", payload)
        return BattleResult(winner=body["winner"], turns=body["turns"], seed=body["seed"], log=body["log"])

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            raise EngineError(_error_message(error)) from error
        except (urllib.error.URLError, TimeoutError) as error:
            reason = getattr(error, "reason", error)
            raise EngineError(f"battle engine unreachable at {self.base_url}: {reason}") from error


def _error_message(error: urllib.error.HTTPError) -> str:
    try:
        return json.load(error)["error"]
    except (ValueError, KeyError, TypeError):
        return f"battle engine returned HTTP {error.code}"
