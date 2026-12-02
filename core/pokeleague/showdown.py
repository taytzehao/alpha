"""A team as the battle engine wants it: Showdown sets with the season's level, IVs and EVs.

Members keep their PokeAPI species names (``"mr-mime"``, ``"maushold"``), which
Showdown resolves for every species. Some default *form* names, such as
``"maushold-family-of-four"``, it does not, which is why teams store species.
"""

from __future__ import annotations

from typing import Any

from core.pokeleague.rules import LeagueRules
from core.pokeleague.team import Team, TeamMember

STATS = ("hp", "atk", "def", "spa", "spd", "spe")
NEUTRAL_NATURE = "serious"


def to_showdown_set(member: TeamMember, rules: LeagueRules) -> dict[str, Any]:
    return {
        "species": member.pokemon,
        "ability": member.ability,
        "moves": list(member.moves),
        "level": rules.level,
        "nature": NEUTRAL_NATURE,
        "ivs": dict.fromkeys(STATS, rules.iv),
        "evs": dict.fromkeys(STATS, rules.ev),
    }


def to_showdown_team(team: Team, rules: LeagueRules) -> list[dict[str, Any]]:
    """One set per member, in slot order, so slot 1 leads."""
    return [to_showdown_set(member, rules) for member in team.members]
