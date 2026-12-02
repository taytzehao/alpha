"""Where the PokéLeague screens get their data: the core seams, or sample data while a seam is a stub.

Each function here tries the real seam first and falls back to ``ui.fixtures``
only on ``NotImplementedError``, so the sample data drops out by itself as each
seam is built.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from core.pokeleague import catalog
from core.pokeleague import league as league_store
from core.pokeleague.catalog import MoveOption, PokemonOption
from core.pokeleague.league import League
from core.pokeleague.rules import LeagueRules
from ui import fixtures

NOT_BUILT = object()
"""Returned by ``check`` when the seam it called is still a stub."""


def check(seam: Callable[..., Any], *args: Any) -> Any:
    """Call a core seam while drawing a screen; ``NOT_BUILT`` if it is still a stub."""
    try:
        return seam(*args)
    except NotImplementedError:
        return NOT_BUILT


def load_leagues() -> tuple[list[League], bool]:
    """Every league, and whether they are sample data (``core.pokeleague.league.load_leagues``)."""
    try:
        return league_store.load_leagues(), False
    except NotImplementedError:
        return fixtures.sample_leagues(), True


def pokemon_options(rules: LeagueRules | None = None) -> tuple[list[PokemonOption], bool]:
    """Pokémon the builder can offer, and whether they are sample data (``catalog.pokemon_options``)."""
    try:
        return catalog.pokemon_options(rules), False
    except NotImplementedError:
        return list(fixtures.SAMPLE_POKEMON), True


def move_options(pokemon: str | None = None, rules: LeagueRules | None = None) -> tuple[list[MoveOption], bool]:
    """Moves the builder can offer, and whether they are sample data (``catalog.move_options``)."""
    try:
        return catalog.move_options(pokemon, rules), False
    except NotImplementedError:
        if pokemon is None:
            return list(fixtures.SAMPLE_MOVES), True
        learnset = fixtures.SAMPLE_LEARNSETS.get(pokemon, ())
        return [m for m in fixtures.SAMPLE_MOVES if m.name in learnset], True


def pokemon_info(name: str | None) -> PokemonOption | None:
    """Types, BST and abilities for one Pokémon, if the catalog (or the sample) knows it."""
    if name is None:
        return None
    options, _ = pokemon_options()
    return next((p for p in options if p.name == name), None)
