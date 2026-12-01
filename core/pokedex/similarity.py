"""How alike two Pokémon are: close base stats and shared types."""

from __future__ import annotations

from collections.abc import Iterable
from math import dist

from core.pokedex.pokemon import Pokemon
from core.pokedex.settings import PokedexSettings


def similarity(a: Pokemon, b: Pokemon, settings: PokedexSettings) -> int:
    """0–100. Stat closeness falls linearly to 0 at ``max_distance``; type overlap is
    shared types over all types between them (Jaccard)."""
    closeness = max(0.0, 1 - dist(a.stats.values, b.stats.values) / settings.max_distance)
    ta, tb = set(a.types), set(b.types)
    overlap = len(ta & tb) / len(ta | tb)
    return round(100 * (settings.stat_weight * closeness + settings.type_weight * overlap))


def most_similar(
    target: Pokemon, pool: Iterable[Pokemon], settings: PokedexSettings, n: int
) -> list[tuple[Pokemon, int]]:
    scored = [(p, similarity(target, p, settings)) for p in pool if p.name != target.name]
    scored.sort(key=lambda ps: (-ps[1], ps[0].dex))
    return scored[:n]
