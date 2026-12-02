"""The "AI: build the strongest team" button.

Hard constraint from the brief: for an unseen ruleset it must return a legal
team within 2 minutes on 2 vCPU / 4 GB.

STUB: not built yet.
"""

from __future__ import annotations

from core.pokeleague.rules import LeagueRules
from core.pokeleague.team import Team


class RecommenderError(RuntimeError):
    """No legal team exists under the rules (for example, the bans leave too few Pokémon)."""


def recommend_team(rules: LeagueRules, name: str = "AI team") -> Team:
    """The strongest legal team the recommender can find under ``rules``.

    The result must pass ``validate_team`` with no errors. Raises
    ``RecommenderError``, worded for the player, if no legal team exists.
    """
    raise NotImplementedError
