"""League rules as data: a new season is a new ruleset, not new code.

The JSON shape (only ``season`` and ``name`` are required; anything left out
has no restriction)::

    {
      "season": "S1",
      "name": "Season 1",
      "team_size": 6,
      "max_moves": 4,
      "banned_categories": ["legendary", "mythical", "paradox", "ultra-beast"],
      "banned_pokemon": [],
      "banned_moves": [],
      "tier_caps": [{"bst_over": 550, "max": 1}, {"bst_over": 500, "max": 2}]
    }

STUB: the parsing and validation below are not built yet.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

BAN_CATEGORIES = ("legendary", "mythical", "paradox", "ultra-beast")
"""Groups a league can ban as a whole. PokeAPI has no paradox or Ultra Beast flag,
so the catalog has to derive those (see the README)."""


class RulesError(ValueError):
    """A ruleset can't be used. ``errors`` lists every problem, worded for the player."""

    def __init__(self, errors: Iterable[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


@dataclass(frozen=True)
class TierCap:
    """At most ``max`` team members may have a base-stat total above ``bst_over``."""

    bst_over: int
    max: int


@dataclass(frozen=True)
class LeagueRules:
    season: str
    """Short ID, e.g. ``"S1"``. Written into exported teams and their file name."""
    name: str
    team_size: int = 6
    max_moves: int = 4
    banned_categories: tuple[str, ...] = ()
    """Any of ``BAN_CATEGORIES``."""
    banned_pokemon: tuple[str, ...] = ()
    """PokeAPI names, e.g. ``"garchomp"``."""
    banned_moves: tuple[str, ...] = ()
    """PokeAPI names, e.g. ``"u-turn"``."""
    tier_caps: tuple[TierCap, ...] = ()


def parse_rules(data: Mapping[str, Any]) -> LeagueRules:
    """Check a ruleset (from the new-league form, or a decoded JSON file) and build it.

    Unknown fields, wrong types, out-of-range numbers (team size 1–6, moves 1–4),
    unknown ban categories and malformed tier caps are all errors. Names are
    trimmed and lower-cased.

    Raises ``RulesError`` listing every problem at once, so the player can fix
    them in one go.
    """
    raise NotImplementedError


def parse_rules_json(text: str | bytes) -> LeagueRules:
    """``parse_rules`` for an uploaded or pasted rules file.

    Raises ``RulesError`` if the text is not valid JSON or the ruleset is invalid.
    """
    raise NotImplementedError
