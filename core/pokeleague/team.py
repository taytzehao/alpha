"""Teams: what a trainer builds, whether it is legal, and the file they submit.

Legality is checked against the catalog (the committed PokeAPI snapshot), so a
team's abilities, moves and base-stat totals are the real ones.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from core.pokedex.pokemon import display_name
from core.pokeleague import catalog
from core.pokeleague.catalog import PokemonOption
from core.pokeleague.rules import BAN_CATEGORIES, LeagueRules, TierCap


class TeamError(ValueError):
    """A team can't be saved. ``errors`` lists every problem, worded for the player."""

    def __init__(self, errors: Iterable[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


@dataclass(frozen=True)
class TeamMember:
    pokemon: str
    """PokeAPI name of a default-form Pokémon, e.g. ``"garchomp"``."""
    ability: str
    """One of the Pokémon's own abilities, e.g. ``"rough-skin"``."""
    moves: tuple[str, ...]
    """Moves from its own learnset, at most the league's ``max_moves``."""


@dataclass(frozen=True)
class Team:
    name: str
    """Unique within its league."""
    members: tuple[TeamMember, ...]
    """In slot order. Slot 1 leads."""


@dataclass(frozen=True)
class TierUsage:
    """How many members a team has above one tier cap's BST line."""

    cap: TierCap
    used: int


def _known(team: Team) -> dict[str, PokemonOption]:
    names = {m.pokemon for m in team.members}
    return {p.name: p for p in catalog.pokemon_options() if p.name in names}


def _size_problems(team: Team, rules: LeagueRules) -> list[str]:
    missing = rules.team_size - len(team.members)
    if missing > 0:
        return [f"Add {missing} more Pokémon: a team has {rules.team_size}."]
    if missing < 0:
        return [f"Remove {-missing} Pokémon: a team has {rules.team_size}."]
    return []


def _ban_reason(name: str, rules: LeagueRules) -> str | None:
    if name in rules.banned_pokemon:
        return f"in {rules.name}"
    category = next((c for c in rules.banned_categories if name in catalog.category_members(c)), None)
    return f"({category})" if category else None


def _member_problems(member: TeamMember, info: PokemonOption | None, rules: LeagueRules) -> list[str]:
    if info is None:
        return [f"Unknown Pokémon '{member.pokemon}'."]
    who = display_name(member.pokemon)
    problems = []
    if reason := _ban_reason(member.pokemon, rules):
        problems.append(f"{who} is banned {reason}.")
    if not member.ability:
        problems.append(f"Choose an ability for {who}.")
    elif member.ability not in info.abilities:
        problems.append(f"{who} can't have {display_name(member.ability)}.")
    if not member.moves:
        problems.append(f"Choose at least one move for {who}.")
    if len(member.moves) > rules.max_moves:
        problems.append(f"{who} has {len(member.moves)} moves; the most is {rules.max_moves}.")
    learnable = {m.name for m in catalog.move_options(member.pokemon)}
    for move, times in Counter(member.moves).items():
        if move not in learnable:
            problems.append(f"{who} can't learn {display_name(move)}.")
        elif move in rules.banned_moves:
            problems.append(f"{display_name(move)} is banned in {rules.name}.")
        if times > 1:
            problems.append(f"{who} knows {display_name(move)} twice.")
    return problems


def _over(cap: TierCap, team: Team, known: dict[str, PokemonOption]) -> list[str]:
    return [m.pokemon for m in team.members if m.pokemon in known and known[m.pokemon].bst > cap.bst_over]


def validate_team(team: Team, rules: LeagueRules) -> list[str]:
    """Every reason ``team`` is illegal under ``rules``, worded for the player.

    An empty list means the team is legal. Covers team size, duplicate Pokémon,
    bans (category, Pokémon, move), abilities and moves outside the Pokémon's
    own, too many moves, and every tier cap. A partly built team is checked as
    it stands, so the builder can show what is left to do.
    """
    known = _known(team)
    problems = _size_problems(team, rules)
    counts = Counter(m.pokemon for m in team.members)
    problems += [f"{display_name(name)} is on the team twice." for name, n in counts.items() if n > 1]
    seen = set()
    for member in team.members:
        if member.pokemon not in seen:
            seen.add(member.pokemon)
            problems += _member_problems(member, known.get(member.pokemon), rules)
    for cap in rules.tier_caps:
        over = _over(cap, team, known)
        if len(over) > cap.max:
            names = ", ".join(map(display_name, over))
            problems.append(
                f"At most {cap.max} Pokémon over BST {cap.bst_over}: this team has {len(over)} ({names})."
            )
    return problems


def tier_usage(team: Team, rules: LeagueRules) -> list[TierUsage]:
    """One entry per tier cap in ``rules``, in order, counting ``team``'s members above it."""
    known = _known(team)
    return [TierUsage(cap, len(_over(cap, team, known))) for cap in rules.tier_caps]


def export_team(team: Team, rules: LeagueRules) -> dict[str, Any]:
    """The submission file from the brief: one entry per slot, slot 1 leads::

        {"season": "S1",
         "team": [{"slot": 1, "pokemon": "garchomp", "ability": "rough-skin",
                   "moves": ["earthquake", "outrage", "fire-fang", "stone-edge"]}]}

    Raises ``TeamError`` if the team is not legal under ``rules``: an illegal
    submission is worth nothing.
    """
    if problems := validate_team(team, rules):
        raise TeamError(problems)
    return {
        "season": rules.season,
        "team": [
            {"slot": slot, "pokemon": m.pokemon, "ability": m.ability, "moves": list(m.moves)}
            for slot, m in enumerate(team.members, start=1)
        ],
    }


def export_filename(rules: LeagueRules) -> str:
    """File name for ``export_team``'s output, e.g. ``"season1-team.json"`` for season ``S1``."""
    if number := re.fullmatch(r"[Ss](\d+)", rules.season):
        return f"season{number[1]}-team.json"
    slug = re.sub(r"[^a-z0-9]+", "-", rules.season.lower()).strip("-")
    return f"{slug}-team.json"
