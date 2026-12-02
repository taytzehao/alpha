"""A Pokémon as the Pokédex sees it: types, base stats and abilities."""

from __future__ import annotations

from dataclasses import dataclass

STAT_KEYS = ("hp", "atk", "def", "spa", "spd", "spe")
STAT_LABELS = {
    "hp": "HP",
    "atk": "Atk",
    "def": "Def",
    "spa": "SpA",
    "spd": "SpD",
    "spe": "Speed",
    "bst": "BST",
}

# Slugs whose official names are not just the slug in title case.
_NAME_EXCEPTIONS = {
    "mr-mime": "Mr. Mime",
    "mime-jr": "Mime Jr.",
    "mr-rime": "Mr. Rime",
    "type-null": "Type: Null",
    "ho-oh": "Ho-Oh",
    "porygon-z": "Porygon-Z",
    "jangmo-o": "Jangmo-o",
    "hakamo-o": "Hakamo-o",
    "kommo-o": "Kommo-o",
    "nidoran-f": "Nidoran♀",
    "nidoran-m": "Nidoran♂",
    "farfetchd": "Farfetch’d",
    "sirfetchd": "Sirfetch’d",
    "flabebe": "Flabébé",
    "wo-chien": "Wo-Chien",
    "chien-pao": "Chien-Pao",
    "ting-lu": "Ting-Lu",
    "chi-yu": "Chi-Yu",
}


def display_name(slug: str) -> str:
    return _NAME_EXCEPTIONS.get(slug) or " ".join(w.capitalize() for w in slug.split("-"))


@dataclass(frozen=True)
class BaseStats:
    """Six base stats in STAT_KEYS order; ``stats["bst"]`` is their total."""

    values: tuple[int, int, int, int, int, int]

    def __getitem__(self, key: str) -> int:
        if key == "bst":
            return self.bst
        return self.values[STAT_KEYS.index(key)]

    @property
    def bst(self) -> int:
        return sum(self.values)


@dataclass(frozen=True)
class Ability:
    name: str
    hidden: bool = False
    effect: str = ""


@dataclass(frozen=True)
class Pokemon:
    name: str  # species slug, e.g. "giratina"
    dex: int
    types: tuple[str, ...]
    stats: BaseStats
    abilities: tuple[Ability, ...] = ()
    legendary: bool = False
    mythical: bool = False
    baby: bool = False
    form: str = ""  # PokeAPI name of the default form, e.g. "giratina-altered"
    genus: str = ""
    flavor_text: str = ""
    sprite_url: str = ""
    artwork_url: str = ""

    @property
    def display_name(self) -> str:
        return display_name(self.name)


def stats_at_level(pokemon: Pokemon, *, level: int, iv: int, ev: int) -> dict[str, int]:
    """Mainline stat formula with a neutral nature."""
    out = {}
    for key in STAT_KEYS:
        core = (2 * pokemon.stats[key] + iv + ev // 4) * level // 100
        out[key] = core + level + 10 if key == "hp" else core + 5
    if pokemon.name == "shedinja":
        out["hp"] = 1
    return out
