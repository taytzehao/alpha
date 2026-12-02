"""Search filters: the one state that the search bar's tags and the filter sheet both edit."""

from __future__ import annotations

import copy
from collections.abc import Iterable
from dataclasses import dataclass, field

from core.pokedex.pokemon import STAT_KEYS, Pokemon
from core.pokedex.settings import PokedexSettings, Role
from core.pokedex.typechart import TypeChart
from core.pokeleague.season import Season

BOUND_KEYS = (*STAT_KEYS, "bst")
LIST_KINDS = {"type": "types", "role": "roles", "not_weak": "not_weak"}


@dataclass(frozen=True)
class Clause:
    """One search tag, e.g. ``Clause("min", 100, stat="spe")`` for Speed >= 100."""

    kind: str  # type | role | not_weak | min | max | legal | like
    value: str | int | bool
    stat: str | None = None

    @property
    def id(self) -> str:
        if self.kind in LIST_KINDS:
            return f"{self.kind}:{self.value}"
        if self.kind in ("min", "max"):
            return f"{self.kind}:{self.stat}"
        return self.kind


@dataclass
class Filters:
    text: str = ""  # name contains
    types: list[str] = field(default_factory=list)
    roles: list[str] = field(default_factory=list)
    not_weak: list[str] = field(default_factory=list)
    min: dict[str, int] = field(default_factory=dict)
    max: dict[str, int] = field(default_factory=dict)
    legal: bool = False
    like: str | None = None
    sort: str = "auto"

    def copy(self) -> Filters:
        return copy.deepcopy(self)


def apply(filters: Filters, clauses: Iterable[Clause]) -> Filters:
    out = filters.copy()
    for c in clauses:
        if c.kind in LIST_KINDS:
            values = getattr(out, LIST_KINDS[c.kind])
            if c.value not in values:
                values.append(c.value)
        elif c.kind in ("min", "max"):
            getattr(out, c.kind)[c.stat] = c.value
        elif c.kind == "legal":
            out.legal = bool(c.value)
        elif c.kind == "like":
            out.like = c.value
    return out


def clauses_of(filters: Filters) -> list[Clause]:
    """The filters as tags, in the order the search bar shows them."""
    out = [Clause("type", t) for t in filters.types]
    out += [Clause("role", r) for r in filters.roles]
    for key in BOUND_KEYS:
        if key in filters.min:
            out.append(Clause("min", filters.min[key], stat=key))
        if key in filters.max:
            out.append(Clause("max", filters.max[key], stat=key))
    out += [Clause("not_weak", t) for t in filters.not_weak]
    if filters.legal:
        out.append(Clause("legal", True))
    if filters.like:
        out.append(Clause("like", filters.like))
    return out


def remove(filters: Filters, clause_id: str) -> Filters:
    return apply(
        Filters(text=filters.text, sort=filters.sort),
        [c for c in clauses_of(filters) if c.id != clause_id],
    )


def _normalise(name: str) -> str:
    return name.lower().replace("-", " ").strip()


def has_role(p: Pokemon, role: Role) -> bool:
    s = p.stats
    if role.key == "bulky":
        return s["hp"] + s["def"] + s["spd"] >= role.threshold
    mine, other = ("spa", "atk") if role.key == "special" else ("atk", "spa")
    return s[mine] >= role.threshold and s[mine] > s[other]


def matches(
    p: Pokemon,
    f: Filters,
    *,
    chart: TypeChart,
    settings: PokedexSettings,
    season: Season,
) -> bool:
    if f.text and _normalise(f.text) not in _normalise(p.name):
        return False
    if any(t not in p.types for t in f.types):
        return False
    if any(p.stats[k] < v for k, v in f.min.items()):
        return False
    if any(p.stats[k] > v for k, v in f.max.items()):
        return False
    if any(not has_role(p, settings.roles[r]) for r in f.roles):
        return False
    if any(chart.multiplier(t, p.types) >= 2 for t in f.not_weak):
        return False
    if f.legal and not season.is_legal(p):
        return False
    if f.like and p.name == f.like:
        return False
    return True


def parse_bounds(
    mins: dict[str, str], maxes: dict[str, str]
) -> tuple[dict[str, int], dict[str, int], dict[str, str]]:
    """Read the filter sheet's min/max text boxes. Returns (min, max, errors by stat)."""

    def number(text: str | None) -> int | None:
        text = (text or "").strip()
        if not text:
            return None
        if not text.isdigit() or int(text) > 999:
            raise ValueError
        return int(text)

    out_min, out_max, errors = {}, {}, {}
    for key in BOUND_KEYS:
        try:
            lo, hi = number(mins.get(key)), number(maxes.get(key))
        except ValueError:
            errors[key] = "Enter a number from 0 to 999"
            continue
        if lo is not None and hi is not None and lo > hi:
            errors[key] = "Min is above max"
            continue
        if lo is not None:
            out_min[key] = lo
        if hi is not None:
            out_max[key] = hi
    return out_min, out_max, errors
