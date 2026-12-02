"""League storage: each ruleset, the teams built for it, and its battle history.

Leagues are keyed by season ID. Season 1 is the default league and always exists.

STUB: storage is not built yet.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from core.pokeleague.battle import Battle
from core.pokeleague.rules import LeagueRules
from core.pokeleague.team import Team


@dataclass
class League:
    rules: LeagueRules
    teams: list[Team] = field(default_factory=list)
    battles: list[Battle] = field(default_factory=list)
    """Oldest first."""


DEFAULT_SEASON = "S1"


def load_leagues() -> list[League]:
    """Every league, the default Season 1 league first."""
    raise NotImplementedError


def create_league(rules: LeagueRules) -> League:
    """Store a new, empty league.

    Raises ``RulesError`` if a league with the same season ID exists.
    """
    raise NotImplementedError


def save_team(season: str, team: Team, replacing: str | None = None) -> None:
    """Add ``team`` to the league, or swap it in for the team called ``replacing``.

    Raises ``TeamError`` if the team is not legal under the league's rules or
    another team in the league already has its name.
    """
    raise NotImplementedError


def delete_team(season: str, team_name: str) -> None:
    """Remove a team. Its past battles stay in the league's history."""
    raise NotImplementedError


def record_battle(season: str, battle: Battle) -> int:
    """Add ``battle`` to the league's history and return its index there."""
    raise NotImplementedError
