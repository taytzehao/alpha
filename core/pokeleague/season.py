"""Season rules, read from config/seasons/<name>.toml."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from core.pokedex.pokemon import Pokemon

SEASONS_DIR = Path(__file__).resolve().parents[2] / "config" / "seasons"
SPECIES_FLAGS = ("legendary", "mythical", "baby")


@dataclass(frozen=True)
class Ban:
    label: str
    species_flag: str | None = None
    pokemon: frozenset[str] = frozenset()

    def matches(self, p: Pokemon) -> bool:
        return p.name in self.pokemon or (
            self.species_flag is not None and getattr(p, self.species_flag)
        )


@dataclass(frozen=True)
class TierCap:
    over: int
    max: int


@dataclass(frozen=True)
class Season:
    id: str
    name: str
    level: int
    iv: int
    ev: int
    bans: tuple[Ban, ...]
    tier_caps: tuple[TierCap, ...]  # highest `over` first

    @classmethod
    def from_dict(cls, raw: dict) -> Season:
        bans = []
        for ban in raw.get("bans", []):
            flag = ban.get("species_flag")
            if flag is not None and flag not in SPECIES_FLAGS:
                raise ValueError(
                    f"Unknown species_flag {flag!r} in ban {ban['label']!r}; "
                    f"use one of {', '.join(SPECIES_FLAGS)}"
                )
            bans.append(Ban(ban["label"], flag, frozenset(ban.get("pokemon", []))))
        caps = sorted(
            (TierCap(c["over"], c["max"]) for c in raw.get("tier_caps", [])),
            key=lambda c: -c.over,
        )
        battle = raw["battle"]
        return cls(
            id=raw["id"],
            name=raw["name"],
            level=battle["level"],
            iv=battle["iv"],
            ev=battle["ev"],
            bans=tuple(bans),
            tier_caps=tuple(caps),
        )

    def ban_reason(self, p: Pokemon) -> str | None:
        return next((b.label for b in self.bans if b.matches(p)), None)

    def is_legal(self, p: Pokemon) -> bool:
        return self.ban_reason(p) is None

    def caps_for(self, bst: int) -> list[TierCap]:
        return [c for c in self.tier_caps if bst > c.over]


def load_season(name: str | None = None) -> Season:
    name = name or os.environ.get("POKELEAGUE_SEASON", "season1")
    with open(SEASONS_DIR / f"{name}.toml", "rb") as f:
        return Season.from_dict(tomllib.load(f))
