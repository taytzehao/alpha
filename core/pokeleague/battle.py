"""Autobattle: two teams fight ``FIGHTS_PER_BATTLE`` times, and the result is explained.

A battle is simulated in full before anything is shown. The live screen only
replays the saved turns, so leaving it early loses nothing.

STUB: the simulation is not built yet. It should run each fight on
``core.pokeleague.engine.BattleEngine`` and turn Showdown's log into the
events and summaries below.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from core.pokeleague.rules import LeagueRules
from core.pokeleague.team import Team

FIGHTS_PER_BATTLE = 10

Side = Literal["a", "b"]
"""``"a"`` is the first team picked, ``"b"`` the second."""


@dataclass(frozen=True)
class Event:
    """One line of the battle log."""

    side: Side
    """The side that acted, or whose Pokémon this happened to."""
    kind: str
    """``"send"``, ``"hit"``, ``"miss"``, ``"immune"`` or ``"faint"``."""
    text: str
    """Worded for the player: ``"Garchomp used Earthquake. It's super effective!"``."""


@dataclass(frozen=True)
class SideState:
    """One side at the end of a turn."""

    active: str | None
    """PokeAPI name of the Pokémon on the field, ``None`` once all have fainted."""
    hp: int
    """The active Pokémon's HP as a percentage, 0–100."""
    left: int
    """Pokémon that haven't fainted."""


@dataclass(frozen=True)
class Turn:
    number: int
    events: tuple[Event, ...]
    a: SideState
    b: SideState

    def side(self, side: Side) -> SideState:
        return self.a if side == "a" else self.b


@dataclass(frozen=True)
class Fight:
    number: int
    """1 to ``FIGHTS_PER_BATTLE``."""
    winner: Side
    turns: tuple[Turn, ...]
    summary: tuple[str, ...]
    """Why the winner won, one point per line: margin, MVP, type matchups, speed, luck."""


@dataclass(frozen=True)
class PokemonTotals:
    """One team member's record across every fight in a battle."""

    side: Side
    pokemon: str
    kos: int
    faints: int
    damage_per_fight: float
    """Average damage dealt per fight, in percent of a Pokémon's HP."""


@dataclass(frozen=True)
class Battle:
    team_a: Team
    team_b: Team
    seed: int
    """Simulating the same teams with this seed replays the same battle."""
    fights: tuple[Fight, ...]
    winner: Side | None
    """The side that won more fights; ``None`` for a draw."""
    summary: tuple[str, ...]
    """Why the battle went the way it did. The first line is the verdict,
    e.g. ``"Heavy hitters won the battle 6–4."``."""
    totals: tuple[PokemonTotals, ...]
    """Team A's members in slot order, then team B's."""
    played_at: datetime | None = None


def simulate_battle(
    team_a: Team, team_b: Team, rules: LeagueRules, seed: int | None = None
) -> Battle:
    """Fight ``team_a`` against ``team_b`` ``FIGHTS_PER_BATTLE`` times under ``rules``'s format.

    Picks a random seed when ``seed`` is ``None``.
    """
    raise NotImplementedError
