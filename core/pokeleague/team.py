"""Teams: what a trainer builds, whether it is legal, and the file they submit.

STUB: validation and export are not built yet.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from core.pokeleague.rules import LeagueRules, TierCap


class TeamError(ValueError):
    """A team can't be saved. ``errors`` lists every problem, worded for the player."""

    def __init__(self, errors: Iterable[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


@dataclass(frozen=True)
class TeamMember:
    pokemon: str
    """PokeAPI name of a default-form Pokémon, e.g. ``"garchomp"``."""
    ability: str
    """One of the Pokémon's own abilities, e.g. ``"rough-skin"``."""
    moves: tuple[str, ...]
    """Moves from its own learnset, at most the league's ``max_moves``."""


@dataclass(frozen=True)
class Team:
    name: str
    """Unique within its league."""
    members: tuple[TeamMember, ...]
    """In slot order. Slot 1 leads."""


@dataclass(frozen=True)
class TierUsage:
    """How many members a team has above one tier cap's BST line."""

    cap: TierCap
    used: int


def validate_team(team: Team, rules: LeagueRules) -> list[str]:
    """Every reason ``team`` is illegal under ``rules``, worded for the player.

    An empty list means the team is legal. Covers team size, duplicate Pokémon,
    bans (category, Pokémon, move), abilities and moves outside the Pokémon's
    own, too many moves, and every tier cap. A partly built team is checked as
    it stands, so the builder can show what is left to do.
    """
    raise NotImplementedError


def tier_usage(team: Team, rules: LeagueRules) -> list[TierUsage]:
    """One entry per tier cap in ``rules``, in order, counting ``team``'s members above it."""
    raise NotImplementedError


def export_team(team: Team, rules: LeagueRules) -> dict[str, Any]:
    """The submission file from the brief: one entry per slot, slot 1 leads::

        {"season": "S1",
         "team": [{"slot": 1, "pokemon": "garchomp", "ability": "rough-skin",
                   "moves": ["earthquake", "outrage", "fire-fang", "stone-edge"]}]}
    """
    raise NotImplementedError


def export_filename(rules: LeagueRules) -> str:
    """File name for ``export_team``'s output, e.g. ``"season1-team.json"`` for season ``S1``."""
    raise NotImplementedError
