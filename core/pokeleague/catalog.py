"""What the team builder can offer: Pokémon, abilities and moves, filtered by a league's rules.

Reads the PokeAPI snapshot in ``data/pokeleague.sqlite``; never PokeAPI itself.

STUB: not built yet.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.pokeleague.rules import LeagueRules


@dataclass(frozen=True)
class PokemonOption:
    name: str
    """PokeAPI name, e.g. ``"garchomp"``."""
    types: tuple[str, ...]
    bst: int
    """Base-stat total, which tier caps count."""
    abilities: tuple[str, ...]
    """Its own abilities, hidden ability last."""


@dataclass(frozen=True)
class MoveOption:
    name: str
    """PokeAPI name, e.g. ``"u-turn"``."""
    type: str
    power: int | None
    """``None`` for status moves."""


def pokemon_options(rules: LeagueRules | None = None) -> list[PokemonOption]:
    """Default-form Pokémon a team may use under ``rules``, A–Z.

    With no rules, every default-form Pokémon (for the new-league ban list).
    """
    raise NotImplementedError


def move_options(pokemon: str | None = None, rules: LeagueRules | None = None) -> list[MoveOption]:
    """Moves ``pokemon`` can learn, minus the moves ``rules`` ban, A–Z.

    With no Pokémon, every move (for the new-league ban list).
    """
    raise NotImplementedError
