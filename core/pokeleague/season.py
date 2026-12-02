"""A league's rules as the Pokédex sees them: who is banned, and which BST caps a Pokémon counts toward.

Built from the same ``config/seasons/<name>.json`` rules the team builder uses.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.pokedex.pokemon import Pokemon
from core.pokeleague.catalog import category_members
from core.pokeleague.rules import LeagueRules, load_rules

_SPECIES_FLAGS = {"legendary": "legendary", "mythical": "mythical"}
_LABELS = {"ultra-beast": "Ultra Beast"}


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
    team_size: int
    bans: tuple[Ban, ...]
    tier_caps: tuple[TierCap, ...]  # highest `over` first

    @classmethod
    def from_rules(cls, rules: LeagueRules) -> Season:
        bans = [
            Ban(_LABELS.get(c, c), _SPECIES_FLAGS.get(c), frozenset() if c in _SPECIES_FLAGS else category_members(c))
            for c in rules.banned_categories
        ]
        if rules.banned_pokemon:
            bans.append(Ban("hand-picked", pokemon=frozenset(rules.banned_pokemon)))
        caps = sorted((TierCap(c.bst_over, c.max) for c in rules.tier_caps), key=lambda c: -c.over)
        return cls(
            id=rules.season,
            name=rules.name,
            level=rules.level,
            iv=rules.iv,
            ev=rules.ev,
            team_size=rules.team_size,
            bans=tuple(bans),
            tier_caps=tuple(caps),
        )

    def ban_reason(self, p: Pokemon) -> str | None:
        return next((b.label for b in self.bans if b.matches(p)), None)

    def is_legal(self, p: Pokemon) -> bool:
        return self.ban_reason(p) is None

    def caps_for(self, bst: int) -> list[TierCap]:
        return [c for c in self.tier_caps if bst > c.over]

    def bst_tiers(self) -> list[tuple[str, int | None, int | None]]:
        """BST bands between the caps, as (label, min, max) for the filter sheet."""
        edges = sorted(c.over for c in self.tier_caps)
        if not edges:
            return []
        tiers = [(f"≤ {edges[0]}", None, edges[0])]
        tiers += [(f"{lo + 1}–{hi}", lo + 1, hi) for lo, hi in zip(edges, edges[1:])]
        tiers.append((f"> {edges[-1]}", edges[-1] + 1, None))
        return tiers


def load_season(name: str | None = None) -> Season:
    """The season in ``config/seasons/<name>.json`` (default: ``POKELEAGUE_SEASON``, then ``season1``)."""
    return Season.from_rules(load_rules(name))
