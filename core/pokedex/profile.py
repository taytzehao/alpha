"""Plain-English descriptions for the Pokémon page, from stat thresholds (no LLM)."""

from __future__ import annotations

from dataclasses import dataclass

from core.pokedex.pokemon import Pokemon
from core.pokedex.settings import PokedexSettings
from core.pokedex.typechart import TypeChart
from core.pokeleague.season import Season


@dataclass(frozen=True)
class Glance:
    label: str
    word: str
    value: float  # the stat the word was read from, for the bar


@dataclass(frozen=True)
class Profile:
    summary: str
    glance: list[Glance]


def attack_style(p: Pokemon, margin: int) -> str:
    atk, spa = p.stats["atk"], p.stats["spa"]
    if spa >= atk + margin:
        return "special"
    if atk >= spa + margin:
        return "physical"
    return "mixed"


def describe(p: Pokemon, settings: PokedexSettings) -> Profile:
    s = p.stats
    power_value = max(s["atk"], s["spa"])
    bulk = round((s["hp"] + s["def"] + s["spd"]) / 3)
    speed = settings.rate("speed", s["spe"])
    power = settings.rate("power", power_value)
    tough = settings.rate("toughness", bulk)
    style = attack_style(p, settings.style_margin)

    moves = "both kinds of moves" if style == "mixed" else f"{style} moves"
    summary = f"{speed.word} and {power.phrase} with {moves}."
    if tough.phrase:
        summary += f" {tough.phrase}"
    return Profile(
        summary=summary,
        glance=[
            Glance("Speed", speed.word, s["spe"]),
            Glance("Power", f"{power.word} ({style})", power_value),
            Glance("Toughness", tough.word, bulk),
        ],
    )


def weak_to(p: Pokemon, chart: TypeChart) -> list[tuple[str, float]]:
    """Types that hit it for 2× or more, 4× first."""
    taken = chart.damage_taken(p.types)
    return [(t, m) for m in sorted(taken, reverse=True) if m >= 2 for t in taken[m]]


def legality(p: Pokemon, season: Season) -> tuple[bool, str]:
    reason = season.ban_reason(p)
    if reason:
        return False, f"Can’t be used in {season.name}: {reason} Pokémon are banned."
    caps = season.caps_for(p.stats.bst)
    if not caps:
        return True, "Under every BST cap, so it fits any team."
    if len(caps) == 1:
        return True, f"Counts toward the over-{caps[0].over} cap (max {caps[0].max})."
    parts = [f"over-{c.over} (max {c.max})" for c in caps]
    return True, f"Counts toward the {', '.join(parts[:-1])} and {parts[-1]} caps."
