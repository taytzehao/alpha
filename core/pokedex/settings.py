"""Pokédex word thresholds, read from config/pokedex.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[2] / "config" / "pokedex.toml"

# Each role's test is code; its threshold and words are config.
ROLE_THRESHOLD_KEYS = {"bulky": "min_bulk", "special": "min_attack", "physical": "min_attack"}


@dataclass(frozen=True)
class StatWord:
    words: tuple[str, ...]
    stat: str
    min: int | None = None
    max: int | None = None


@dataclass(frozen=True)
class Role:
    key: str
    label: str
    words: tuple[str, ...]
    threshold: int


@dataclass(frozen=True)
class Rating:
    min: int
    word: str
    phrase: str = ""


@dataclass(frozen=True)
class PokedexSettings:
    stat_words: tuple[StatWord, ...] = ()
    roles: dict[str, Role] = field(default_factory=dict)
    stat_weight: float = 0.65
    type_weight: float = 0.35
    max_distance: float = 150
    style_margin: int = 10
    ratings: dict[str, tuple[Rating, ...]] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: dict) -> PokedexSettings:
        roles = {}
        for key, r in raw.get("roles", {}).items():
            if key not in ROLE_THRESHOLD_KEYS:
                raise ValueError(
                    f"Unknown role {key!r}; roles are {', '.join(ROLE_THRESHOLD_KEYS)}"
                )
            roles[key] = Role(
                key, r["label"], tuple(r["words"]), r.get(ROLE_THRESHOLD_KEYS[key], 0)
            )
        sim = raw.get("similarity", {})
        ratings = raw.get("ratings", {})
        return cls(
            stat_words=tuple(
                StatWord(tuple(w["words"]), w["stat"], w.get("min"), w.get("max"))
                for w in raw.get("stat_words", [])
            ),
            roles=roles,
            stat_weight=sim.get("stat_weight", 0.65),
            type_weight=sim.get("type_weight", 0.35),
            max_distance=sim.get("max_distance", 150),
            style_margin=ratings.get("style_margin", 10),
            ratings={
                name: tuple(Rating(**row) for row in rows)
                for name, rows in ratings.items()
                if isinstance(rows, list)
            },
        )

    def rate(self, scale: str, value: float) -> Rating:
        return next(r for r in self.ratings[scale] if value >= r.min)


def load_settings(path: Path = CONFIG) -> PokedexSettings:
    with open(path, "rb") as f:
        return PokedexSettings.from_dict(tomllib.load(f))
