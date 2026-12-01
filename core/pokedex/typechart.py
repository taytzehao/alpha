"""Type effectiveness, built from PokeAPI's damage relations."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import prod


class TypeChart:
    def __init__(self, efficacy: Mapping[tuple[str, str], float], types: Sequence[str]):
        """``efficacy`` maps (attacking, defending) to a multiplier; missing pairs are 1."""
        self._efficacy = dict(efficacy)
        self.types = tuple(types)

    def multiplier(self, attacking: str, defending: Sequence[str]) -> float:
        return prod(self._efficacy.get((attacking, d), 1.0) for d in defending)

    def damage_taken(self, defending: Sequence[str]) -> dict[float, list[str]]:
        """Non-neutral attacking types, grouped by the multiplier they deal."""
        groups: dict[float, list[str]] = {}
        for attacking in self.types:
            m = self.multiplier(attacking, defending)
            if m != 1.0:
                groups.setdefault(m, []).append(attacking)
        return groups

    def weaknesses(self, defending: Sequence[str]) -> list[str]:
        return [t for t in self.types if self.multiplier(t, defending) >= 2]

    def strong_against(self, own_types: Sequence[str]) -> list[str]:
        return [
            t for t in self.types
            if any(self._efficacy.get((own, t), 1.0) >= 2 for own in own_types)
        ]
