"""A fast 1-v-1 matchup model: how likely each of our sets is to beat each threat.

For every pair it estimates, in both directions, the share of the foe's HP one
attack takes: the mainline damage formula at the season's level, IVs and EVs,
with STAB, type effectiveness, the average damage roll and critical hits,
accuracy, multi-hit moves, and a handful of abilities. Each side's damage is a
blend of its best move and its average move, since we don't know whether the
league's engine picks moves well or at random.

From that come the turns each side needs to knock the other out. Whoever needs
fewer turns usually wins; moving first (speed, or a priority move) is worth half
a turn. A logistic curve turns the difference into a win chance, so
``win[a, b] + win[b, a] == 1``.

It ignores status moves, stat changes, items, weather and switching. It only has
to rank candidates well enough for the battle simulator to settle the rest.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cache

import numpy as np

from core.pokedex.pokemon import Pokemon, stats_at_level
from core.pokedex.typechart import TypeChart
from core.pokeleague.movesets import average_hits
from core.pokeleague.rules import LeagueRules
from core.pokeleague.team import TeamMember
from data.pokedex_store import LearnedMove

BEST_MOVE_SHARE = 0.5
"""How much of each side's damage comes from its best move; the rest is its average move."""
STEEPNESS = 2.5
"""How sharply a lead in turns-to-KO turns into a win."""
FIRST_MOVE_BONUS = 0.5
"""Moving first is worth half a turn."""
MAX_TURNS = 20.0
"""Turns-to-KO for a side that can't hurt the other at all."""
AVERAGE_ROLL = 0.925
AVERAGE_CRIT = 1 + 0.5 / 24

IMMUNITY_ABILITIES = {
    "levitate": "ground", "earth-eater": "ground", "flash-fire": "fire", "well-baked-body": "fire",
    "volt-absorb": "electric", "lightning-rod": "electric", "motor-drive": "electric",
    "water-absorb": "water", "storm-drain": "water", "dry-skin": "water", "sap-sipper": "grass",
}
HALVED_TYPES = {
    "thick-fat": ("fire", "ice"), "heatproof": ("fire",), "water-bubble": ("fire",), "purifying-salt": ("ghost",),
}
ATTACK_DOUBLERS = {"huge-power", "pure-power"}
HALF_TIME_ATTACKERS = {"truant", "slow-start"}
"""Abilities that leave the holder attacking about half as often."""
SUPER_EFFECTIVE_FILTERS = {"filter", "solid-rock", "prism-armor"}


class MatchupModel:
    def __init__(
        self,
        pokemon: Mapping[str, Pokemon],
        moves: Mapping[str, LearnedMove],
        chart: TypeChart,
        rules: LeagueRules,
    ):
        self.pokemon = pokemon
        self.moves = moves
        self.rules = rules
        self.type_index = {t: i for i, t in enumerate(chart.types)}
        n = len(chart.types)
        # One extra "no type" row and column, for single-typed Pokémon and empty move slots.
        self.chart = np.ones((n + 1, n + 1))
        for a, attacking in enumerate(chart.types):
            for d, defending in enumerate(chart.types):
                self.chart[a, d] = chart.multiplier(attacking, [defending])
        self.no_type = n

    @classmethod
    def from_snapshot(cls, rules: LeagueRules) -> MatchupModel:
        data = snapshot()
        return cls(data.pokemon, data.moves, data.chart, rules)

    def win_chance(self, ours: Sequence[TeamMember], theirs: Sequence[TeamMember]) -> np.ndarray:
        """``win[i, j]``: the chance ``ours[i]`` beats ``theirs[j]`` one on one."""
        a, b = self._arrays(ours), self._arrays(theirs)
        damage_ab, priority_ab = self._damage(a, b)
        damage_ba, priority_ba = self._damage(b, a)
        turns_ab = np.minimum(1 / np.maximum(damage_ab, 1e-9), MAX_TURNS)
        turns_ba = np.minimum(1 / np.maximum(damage_ba, 1e-9), MAX_TURNS)

        speed = np.sign(a["spe"][:, None] - b["spe"][None, :])
        first = np.where(priority_ab != priority_ba.T, np.sign(priority_ab - priority_ba.T), speed)
        lead = turns_ba.T - turns_ab + FIRST_MOVE_BONUS * first
        return 1 / (1 + np.exp(-STEEPNESS * lead))

    # --- internals -----------------------------------------------------------------

    def _arrays(self, members: Sequence[TeamMember]) -> dict[str, np.ndarray]:
        r = self.rules
        n, slots = len(members), max([len(m.moves) for m in members] + [1])
        out = {k: np.zeros(n) for k in ("hp", "atk", "def", "spa", "spd", "spe")}
        out["types"] = np.full((n, 2), self.no_type)
        for key in ("power", "accuracy", "hits", "priority", "physical"):
            out[key] = np.zeros((n, slots))
        out["move_type"] = np.full((n, slots), self.no_type)
        out["stab"] = np.ones((n, slots))
        abilities = []
        for i, member in enumerate(members):
            p = self.pokemon[member.pokemon]
            for key, value in stats_at_level(p, level=r.level, iv=r.iv, ev=r.ev).items():
                out[key][i] = value
            for t, name in enumerate(p.types[:2]):
                out["types"][i, t] = self.type_index[name]
            for k, name in enumerate(member.moves):
                move = self.moves.get(name)
                if not move or not move.power or move.damage_class == "status" or move.type not in self.type_index:
                    continue
                out["power"][i, k] = move.power * (1.5 if member.ability == "technician" and move.power <= 60 else 1)
                out["accuracy"][i, k] = (move.accuracy or 100) / 100
                out["hits"][i, k] = average_hits(move)
                out["priority"][i, k] = move.priority
                out["physical"][i, k] = move.damage_class == "physical"
                out["move_type"][i, k] = self.type_index[move.type]
                if move.type in p.types:
                    out["stab"][i, k] = 2.0 if member.ability == "adaptability" else 1.5
            abilities.append(member.ability)
        out["abilities"] = np.array(abilities, dtype=object)
        out["atk"] = out["atk"] * np.where(np.isin(out["abilities"], list(ATTACK_DOUBLERS)), 2, 1)
        return out

    def _damage(self, a: dict, d: dict) -> tuple[np.ndarray, np.ndarray]:
        """Share of each defender's HP one attack takes ([attacker, defender]), and the best move's priority."""
        level = self.rules.level
        physical = a["physical"][:, :, None].astype(bool)  # [A, K, 1]
        attack = np.where(physical, a["atk"][:, None, None], a["spa"][:, None, None])
        defence = np.where(physical, d["def"][None, None, :], d["spd"][None, None, :])
        intimidated = np.isin(d["abilities"], ["intimidate"])[None, None, :] & physical
        attack = attack * np.where(intimidated, 2 / 3, 1)

        power = a["power"][:, :, None]
        base = np.where(power > 0, (2 * level / 5 + 2) * power * attack / defence / 50 + 2, 0)

        move_type = a["move_type"]  # [A, K]
        effect = self.chart[move_type[:, :, None], d["types"][None, None, :, 0]]
        effect = effect * self.chart[move_type[:, :, None], d["types"][None, None, :, 1]]
        effect = effect * self._defender_ability(move_type, physical, effect, d)

        damage = base * effect * a["stab"][:, :, None] * a["hits"][:, :, None] * a["accuracy"][:, :, None]
        damage = damage * np.where(np.isin(a["abilities"], list(HALF_TIME_ATTACKERS)), 0.5, 1)[:, None, None]
        damage = damage * AVERAGE_ROLL * AVERAGE_CRIT / d["hp"][None, None, :]  # [A, K, D]

        has_moves = np.maximum((a["power"] > 0).sum(axis=1), 1)[:, None]
        best_slot = damage.argmax(axis=1)  # [A, D]
        best = damage.max(axis=1)
        average = damage.sum(axis=1) / has_moves
        priority = np.take_along_axis(a["priority"], best_slot, axis=1)
        return BEST_MOVE_SHARE * best + (1 - BEST_MOVE_SHARE) * average, priority

    def _defender_ability(self, move_type: np.ndarray, physical: np.ndarray, effect: np.ndarray, d: dict) -> np.ndarray:
        """Multiplier from each defender's ability, [A, K, D]."""
        out = np.ones(effect.shape)
        names = self.type_index
        for j, ability in enumerate(d["abilities"]):
            column = out[:, :, j]
            if ability in IMMUNITY_ABILITIES:
                column[move_type == names[IMMUNITY_ABILITIES[ability]]] = 0
            for halved in HALVED_TYPES.get(ability, ()):
                column[move_type == names[halved]] *= 0.5
            if ability in SUPER_EFFECTIVE_FILTERS:
                column[effect[:, :, j] > 1] *= 0.75
            if ability == "multiscale":
                column *= 0.75
            if ability == "fur-coat":
                column[physical[:, :, 0]] *= 0.5
            if ability == "ice-scales":
                column[~physical[:, :, 0]] *= 0.5
        return out


@dataclass(frozen=True)
class Snapshot:
    """The parts of the PokeAPI snapshot the recommender needs, read once per process."""

    pokemon: dict[str, Pokemon]
    learnsets: dict[str, list[LearnedMove]]
    moves: dict[str, LearnedMove]
    chart: TypeChart


@cache
def snapshot() -> Snapshot:
    from data.pokedex_store import load_learnsets, load_pokemon, load_type_chart

    learnsets = load_learnsets()
    moves = {m.name: m for learnset in learnsets.values() for m in learnset}
    return Snapshot({p.name: p for p in load_pokemon()}, learnsets, moves, load_type_chart())
