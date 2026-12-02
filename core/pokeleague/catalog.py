"""What the team builder can offer: Pokémon, abilities and moves, filtered by a league's rules.

Reads the PokeAPI snapshot in ``data/pokeleague.sqlite``; never PokeAPI itself.
Each table is read once per process.

PokeAPI flags legendary and mythical species but has no paradox or Ultra Beast
flag, so those groups are found by the abilities only they have: Protosynthesis
or Quark Drive (paradox) and Beast Boost (Ultra Beasts).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

from core.pokedex.pokemon import Pokemon
from core.pokeleague.rules import BAN_CATEGORIES, LeagueRules

_SIGNATURE_ABILITIES = {
    "paradox": frozenset({"protosynthesis", "quark-drive"}),
    "ultra-beast": frozenset({"beast-boost"}),
}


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


@cache
def _pokemon() -> tuple[Pokemon, ...]:
    # Imported here: the store imports the season rules, which use this module.
    from data.pokedex_store import load_pokemon

    return tuple(sorted(load_pokemon(), key=lambda p: p.name))


@cache
def _learnsets() -> dict[str, tuple[MoveOption, ...]]:
    from data.pokedex_store import load_learnsets

    return {
        species: tuple(MoveOption(m.name, m.type, m.power) for m in moves)
        for species, moves in load_learnsets().items()
    }


@cache
def _every_move() -> tuple[MoveOption, ...]:
    moves = {m.name: m for learnset in _learnsets().values() for m in learnset}
    return tuple(sorted(moves.values(), key=lambda m: m.name))


def _option(pokemon: Pokemon) -> PokemonOption:
    abilities = sorted(pokemon.abilities, key=lambda a: a.hidden)
    return PokemonOption(pokemon.name, pokemon.types, pokemon.stats.bst, tuple(a.name for a in abilities))


def _in_category(pokemon: Pokemon, category: str) -> bool:
    if category == "legendary":
        return pokemon.legendary
    if category == "mythical":
        return pokemon.mythical
    return any(a.name in _SIGNATURE_ABILITIES[category] for a in pokemon.abilities)


@cache
def category_members(category: str) -> frozenset[str]:
    """Names of the Pokémon in a ban category (one of ``BAN_CATEGORIES``)."""
    if category not in BAN_CATEGORIES:
        raise ValueError(f"Unknown ban category '{category}'.")
    return frozenset(p.name for p in _pokemon() if _in_category(p, category))


def banned_pokemon(rules: LeagueRules) -> frozenset[str]:
    """Every Pokémon ``rules`` ban, by name or by category."""
    return frozenset(rules.banned_pokemon).union(*(category_members(c) for c in rules.banned_categories))


def pokemon_options(rules: LeagueRules | None = None) -> list[PokemonOption]:
    """Default-form Pokémon a team may use under ``rules``, A–Z.

    With no rules, every default-form Pokémon (for the new-league ban list).
    """
    banned = banned_pokemon(rules) if rules else frozenset()
    return [_option(p) for p in _pokemon() if p.name not in banned]


def move_options(pokemon: str | None = None, rules: LeagueRules | None = None) -> list[MoveOption]:
    """Moves ``pokemon`` can learn, minus the moves ``rules`` ban, A–Z.

    With no Pokémon, every move (for the new-league ban list).
    """
    moves = _learnsets().get(pokemon, ()) if pokemon else _every_move()
    banned = set(rules.banned_moves) if rules else set()
    return [m for m in moves if m.name not in banned]
