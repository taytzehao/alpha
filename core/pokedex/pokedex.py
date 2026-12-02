"""The Pokédex: every Pokémon plus the rules and words used to search them."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from core.pokedex.filters import Filters, matches
from core.pokedex.parser import Vocabulary
from core.pokedex.pokemon import Pokemon
from core.pokedex.settings import PokedexSettings
from core.pokedex.similarity import most_similar, similarity
from core.pokedex.typechart import TypeChart
from core.pokeleague.season import Season

STAT_SORTS = ("hp", "atk", "def", "spa", "spd", "spe", "bst")


@dataclass(frozen=True)
class Results:
    pokemon: list[Pokemon]
    sort: str  # how they were ordered: similar | relevance | dex | name | a stat key
    similarity: dict[str, int] = field(default_factory=dict)


class Pokedex:
    def __init__(
        self,
        pokemon: Sequence[Pokemon],
        *,
        chart: TypeChart,
        settings: PokedexSettings,
        season: Season,
    ):
        self.pokemon = sorted(pokemon, key=lambda p: p.dex)
        self.by_name = {p.name: p for p in self.pokemon}
        self.chart = chart
        self.settings = settings
        self.season = season
        self.vocabulary = Vocabulary(
            types=chart.types,
            names=[p.name for p in self.pokemon],
            settings=settings,
            season=season,
        )

    def get(self, name: str) -> Pokemon | None:
        return self.by_name.get(name)

    def similar(self, p: Pokemon, n: int = 3) -> list[tuple[Pokemon, int]]:
        return most_similar(p, self.pokemon, self.settings, n)

    def search(self, f: Filters) -> Results:
        found = [
            p for p in self.pokemon
            if matches(p, f, chart=self.chart, settings=self.settings, season=self.season)
        ]
        like = self.get(f.like) if f.like else None
        sort = f.sort
        if sort == "auto":
            sort = "similar" if like else "relevance" if f.text.strip() else "dex"
        if sort == "similar" and like:
            scores = {p.name: similarity(like, p, self.settings) for p in found}
            found.sort(key=lambda p: -scores[p.name])  # stable: ties stay in dex order
            return Results(found, "similar", scores)
        if sort == "relevance":
            text = f.text.strip().lower().replace(" ", "-")
            found.sort(key=lambda p: not p.name.startswith(text))
        elif sort == "name":
            found.sort(key=lambda p: p.name)
        elif sort in STAT_SORTS:
            found.sort(key=lambda p: -p.stats[sort])
        else:
            sort = "dex"
        return Results(found, sort)
