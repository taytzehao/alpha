"""One battle-ready set (ability and moves) per Pokémon, for the recommender and the practice pool.

A set is built in two steps:

1. **Ability:** the highest-scoring of the Pokémon's own abilities in
   ``ABILITY_SCORES`` (ties go to the regular ability over the hidden one).
2. **Moves:** start empty and keep adding the damaging move that most raises
   the set's weighted coverage against the threats, until a move adds nothing
   or the league's move limit is reached. A move's strength is its power times
   accuracy, hits, STAB and the attacking stat it uses, so a physical attacker
   prefers physical moves.

Status moves are left out: neither battle AI uses them well. So are moves that
need a turn to charge or recover, knock out the user, or have no fixed power
(``SKIP_MOVES``).
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from core.pokedex.pokemon import Pokemon
from core.pokedex.typechart import TypeChart
from core.pokeleague.rules import LeagueRules
from core.pokeleague.team import TeamMember
from data.pokedex_store import LearnedMove

Threats = Sequence[tuple[tuple[str, ...], float]]
"""Defending types and how much each matters, e.g. ``[(("water", "flying"), 2.0)]``."""

ABILITY_SCORES = {
    # Damage
    "huge-power": 10, "pure-power": 10, "adaptability": 6, "tinted-lens": 3,
    "technician": 3, "tough-claws": 3, "sheer-force": 3, "skill-link": 3,
    "iron-fist": 2, "strong-jaw": 2, "protean": 3, "libero": 3,
    "moxie": 3, "beast-boost": 3, "speed-boost": 3, "guts": 1, "hustle": 1,
    # Defence
    "levitate": 4, "intimidate": 4, "multiscale": 4, "fur-coat": 4, "ice-scales": 3,
    "thick-fat": 3, "purifying-salt": 3, "good-as-gold": 3, "filter": 2, "solid-rock": 2,
    "sturdy": 2, "magic-guard": 2, "unaware": 2, "rough-skin": 2, "iron-barbs": 2,
    "flash-fire": 2, "well-baked-body": 2, "water-absorb": 2, "volt-absorb": 2,
    "storm-drain": 2, "lightning-rod": 2, "motor-drive": 2, "sap-sipper": 2, "earth-eater": 2,
    # Drawbacks
    "truant": -10, "slow-start": -10, "defeatist": -3, "stall": -2, "klutz": -1,
}

SKIP_MOVES = frozenset({
    # Knock out the user
    "explosion", "self-destruct", "misty-explosion", "memento", "final-gambit", "healing-wish",
    # Must recharge
    "hyper-beam", "giga-impact", "blast-burn", "hydro-cannon", "frenzy-plant", "rock-wrecker",
    "roar-of-time", "prismatic-laser", "eternabeam", "meteor-assault",
    # Charge first, or vanish for a turn
    "solar-beam", "solar-blade", "sky-attack", "skull-bash", "razor-wind", "freeze-shock",
    "ice-burn", "meteor-beam", "electro-shot", "geomancy", "fly", "dig", "dive", "bounce",
    "phantom-force", "shadow-force", "sky-drop",
    # Only work in narrow cases
    "focus-punch", "dream-eater", "belch", "last-resort", "fake-out", "first-impression",
    "snore", "synchronoise", "shell-trap", "beak-blast", "burn-up", "steel-roller",
    # Cost the user half its HP
    "steel-beam", "mind-blown", "chloroblast",
})

DOUBLE_ATTACK = frozenset({"huge-power", "pure-power"})


def average_hits(move: LearnedMove) -> float:
    if move.min_hits is None or move.max_hits is None:
        return 1.0
    if (move.min_hits, move.max_hits) == (2, 5):
        return 3.1  # 2 and 3 hits 35% each, 4 and 5 hits 15% each
    return (move.min_hits + move.max_hits) / 2


def choose_ability(pokemon: Pokemon) -> str:
    """The best-scoring own ability; the first regular one if none scores."""
    abilities = sorted(pokemon.abilities, key=lambda a: a.hidden)
    return max(abilities, key=lambda a: ABILITY_SCORES.get(a.name, 0)).name


def move_strength(pokemon: Pokemon, ability: str, move: LearnedMove) -> float:
    """Power × accuracy × hits × STAB × the attacking stat it uses, relative to the better one."""
    attack = pokemon.stats["atk"] * (2 if ability in DOUBLE_ATTACK else 1)
    special = pokemon.stats["spa"]
    stat = attack if move.damage_class == "physical" else special
    stab = (2.0 if ability == "adaptability" else 1.5) if move.type in pokemon.types else 1.0
    technician = 1.5 if ability == "technician" and move.power <= 60 else 1.0
    accuracy = (move.accuracy or 100) / 100
    return move.power * accuracy * average_hits(move) * stab * technician * stat / max(attack, special)


def usable_moves(learnset: Sequence[LearnedMove], chart: TypeChart, banned: frozenset[str]) -> list[LearnedMove]:
    return sorted(
        (
            m for m in learnset
            if m.power and m.damage_class in ("physical", "special")
            and m.type in chart.types and m.name not in SKIP_MOVES and m.name not in banned
        ),
        key=lambda m: m.name,
    )


def build_set(
    pokemon: Pokemon,
    learnset: Sequence[LearnedMove],
    rules: LeagueRules | None,
    chart: TypeChart,
    threats: Threats | None = None,
) -> TeamMember:
    """A set for ``pokemon``: its best ability and up to ``rules.max_moves`` damaging moves.

    ``threats`` defaults to every single type, equally weighted.
    """
    threats = threats or [((t,), 1.0) for t in chart.types]
    max_moves = rules.max_moves if rules else 4
    ability = choose_ability(pokemon)
    moves = usable_moves(learnset, chart, frozenset(rules.banned_moves) if rules else frozenset())

    # Threats that share types share a column.
    weights_by_types: dict[tuple[str, ...], float] = {}
    for types, weight in threats:
        weights_by_types[tuple(types)] = weights_by_types.get(tuple(types), 0.0) + weight
    columns = list(weights_by_types)
    weights = np.array([weights_by_types[c] for c in columns])
    effect = {t: np.array([chart.multiplier(t, c) for c in columns]) for t in {m.type for m in moves}}
    # damage[i, j]: move i's strength against threat column j.
    damage = np.zeros((len(moves), len(columns)))
    for i, m in enumerate(moves):
        damage[i] = move_strength(pokemon, ability, m) * effect[m.type]

    best = np.zeros(len(columns))
    chosen: list[int] = []
    while len(chosen) < max_moves and len(moves):
        gains = np.maximum(damage - best, 0) @ weights
        gains[chosen] = 0
        pick = int(gains.argmax())
        if gains[pick] <= 0:
            break
        chosen.append(pick)
        best = np.maximum(best, damage[pick])

    return TeamMember(pokemon.name, ability, tuple(moves[i].name for i in chosen))
