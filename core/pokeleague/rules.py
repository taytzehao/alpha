"""League rules as data: a new season is a new ruleset, not new code.

The JSON shape (only ``season`` and ``name`` are required; anything left out
has no restriction)::

    {
      "season": "S1",
      "name": "Season 1",
      "team_size": 6,
      "max_moves": 4,
      "level": 50, "iv": 31, "ev": 0,
      "banned_categories": ["legendary", "mythical", "paradox", "ultra-beast"],
      "banned_pokemon": [],
      "banned_moves": [],
      "tier_caps": [{"bst_over": 550, "max": 1}, {"bst_over": 500, "max": 2}]
    }

Season files live in ``config/seasons/<name>.json``; ``load_rules`` picks one
by name, or from ``POKELEAGUE_SEASON``.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

SEASONS_DIR = Path(__file__).resolve().parents[2] / "config" / "seasons"

BAN_CATEGORIES = ("legendary", "mythical", "paradox", "ultra-beast")
"""Groups a league can ban as a whole. PokeAPI has no paradox or Ultra Beast flag,
so the catalog has to derive those (see the README)."""


class RulesError(ValueError):
    """A ruleset can't be used. ``errors`` lists every problem, worded for the player."""

    def __init__(self, errors: Iterable[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


@dataclass(frozen=True)
class TierCap:
    """At most ``max`` team members may have a base-stat total above ``bst_over``."""

    bst_over: int
    max: int


@dataclass(frozen=True)
class LeagueRules:
    season: str
    """Short ID, e.g. ``"S1"``. Written into exported teams and their file name."""
    name: str
    team_size: int = 6
    max_moves: int = 4
    level: int = 50
    """Every Pokémon battles at this level, with these IVs and EVs in every stat
    and a neutral nature."""
    iv: int = 31
    ev: int = 0
    banned_categories: tuple[str, ...] = ()
    """Any of ``BAN_CATEGORIES``."""
    banned_pokemon: tuple[str, ...] = ()
    """PokeAPI names, e.g. ``"garchomp"``."""
    banned_moves: tuple[str, ...] = ()
    """PokeAPI names, e.g. ``"u-turn"``."""
    tier_caps: tuple[TierCap, ...] = ()


_NUMBERS = (
    # field, label, lowest, highest
    ("team_size", "Team size", 1, 6),
    ("max_moves", "Moves per Pokémon", 1, 4),
    ("level", "Level", 1, 100),
    ("iv", "IVs", 0, 31),
    ("ev", "EVs", 0, 252),
)
_NAME_LISTS = (
    ("banned_categories", "Ban categories"),
    ("banned_pokemon", "Banned Pokémon"),
    ("banned_moves", "Banned moves"),
)
_FIELDS = tuple(f.name for f in fields(LeagueRules))
_CAP_FIELDS = ("bst_over", "max")


def _is_whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_list(value: Any) -> bool:
    return isinstance(value, (list, tuple))


def _text(value: Any, label: str, errors: list[str]) -> str:
    if value is not None and not isinstance(value, str):
        errors.append(f"{label} must be text.")
        return ""
    if not (value or "").strip():
        errors.append(f"{label} is required.")
        return ""
    return value.strip()


def _names(value: Any, label: str, errors: list[str]) -> tuple[str, ...]:
    if not _is_list(value) or not all(isinstance(v, str) and v.strip() for v in value):
        errors.append(f"{label} must be a list of names.")
        return ()
    return tuple(dict.fromkeys(v.strip().lower() for v in value))


def _tier_caps(value: Any, errors: list[str]) -> tuple[TierCap, ...]:
    if not _is_list(value):
        errors.append("Tier caps must be a list.")
        return ()
    caps = []
    for i, cap in enumerate(value, start=1):
        if not isinstance(cap, Mapping) or not all(_is_whole(cap.get(k)) for k in _CAP_FIELDS):
            errors.append(f"Tier cap {i} needs a whole-number bst_over and max.")
            continue
        errors.extend(f"Tier cap {i}: unknown field '{k}'." for k in cap if k not in _CAP_FIELDS)
        if cap["bst_over"] < 0:
            errors.append(f"Tier cap {i}: BST must be 0 or more.")
        if cap["max"] < 0:
            errors.append(f"Tier cap {i}: the most allowed must be 0 or more.")
        caps.append(TierCap(cap["bst_over"], cap["max"]))
    return tuple(caps)


def parse_rules(data: Mapping[str, Any]) -> LeagueRules:
    """Check a ruleset (from the new-league form, or a decoded JSON file) and build it.

    Unknown fields, wrong types, out-of-range numbers (team size 1–6, moves 1–4,
    level 1–100, IVs 0–31, EVs 0–252), unknown ban categories and malformed tier
    caps are all errors. Names are trimmed and lower-cased.

    Raises ``RulesError`` listing every problem at once, so the player can fix
    them in one go.
    """
    errors = [f"Unknown field '{key}'." for key in data if key not in _FIELDS]
    values: dict[str, Any] = {
        "season": _text(data.get("season"), "Season ID", errors),
        "name": _text(data.get("name"), "Name", errors),
    }
    for field, label, low, high in _NUMBERS:
        if field in data:
            value = data[field]
            if not _is_whole(value) or not low <= value <= high:
                errors.append(f"{label} must be a whole number from {low} to {high}.")
            values[field] = value
    for field, label in _NAME_LISTS:
        if field in data:
            values[field] = _names(data[field], label, errors)
    unknown = [c for c in values.get("banned_categories", ()) if c not in BAN_CATEGORIES]
    errors.extend(
        f"Unknown ban category '{c}'. Use {', '.join(BAN_CATEGORIES[:-1])} or {BAN_CATEGORIES[-1]}."
        for c in unknown
    )
    if "tier_caps" in data:
        values["tier_caps"] = _tier_caps(data["tier_caps"], errors)
    if errors:
        raise RulesError(errors)
    return LeagueRules(**values)


def parse_rules_json(text: str | bytes) -> LeagueRules:
    """``parse_rules`` for an uploaded or pasted rules file.

    Raises ``RulesError`` if the text is not valid JSON or the ruleset is invalid.
    """
    try:
        data = json.loads(text)
    except ValueError as error:
        raise RulesError([f"This is not valid JSON: {error}."]) from None
    if not isinstance(data, dict):
        raise RulesError(['The rules must be a JSON object, like {"season": "S2", "name": "Season 2"}.'])
    return parse_rules(data)


def load_rules(name: str | None = None) -> LeagueRules:
    """The ruleset in ``config/seasons/<name>.json``.

    ``name`` defaults to ``POKELEAGUE_SEASON``, then ``season1``.
    """
    name = name or os.environ.get("POKELEAGUE_SEASON", "season1")
    path = SEASONS_DIR / f"{name}.json"
    if not path.is_file():
        raise RulesError([f"No rules file for '{name}': expected {path}."])
    return parse_rules_json(path.read_bytes())
