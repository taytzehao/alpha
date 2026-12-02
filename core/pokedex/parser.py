"""Turn search-bar text into filter tags.

Known phrases ("fast", "not weak to ground", "like gengar", "spe>100") become
clauses, matching the longest phrase first. Words left over search names.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from core.pokedex.filters import Clause
from core.pokedex.pokemon import STAT_LABELS, display_name
from core.pokedex.settings import PokedexSettings
from core.pokeleague.season import Season

STAT_ALIASES = {
    "hp": "hp",
    "atk": "atk", "attack": "atk",
    "def": "def", "defense": "def",
    "spa": "spa", "spatk": "spa",
    "spd": "spd", "spdef": "spd",
    "spe": "spe", "speed": "spe",
    "bst": "bst", "total": "bst",
}
STAT_SYNTAX = re.compile(r"^([a-z]+)\s*(>=|<=|>|<)\s*(\d{1,3})$")
MIN_SUGGEST_CHARS = 2


def stat_clause(phrase: str) -> Clause | None:
    """``spe>100`` -> Speed >= 101; bounds are stored inclusive."""
    m = STAT_SYNTAX.match(phrase)
    if not m or m[1] not in STAT_ALIASES:
        return None
    stat, op, value = STAT_ALIASES[m[1]], m[2], int(m[3])
    if op.startswith(">"):
        return Clause("min", value + (op == ">"), stat=stat)
    return Clause("max", value - (op == "<"), stat=stat)


def replace_tail(query: str, n_words: int, phrase: str) -> str:
    words = query.split()
    return " ".join(words[: len(words) - n_words] + [phrase])


@dataclass(frozen=True)
class Parsed:
    clauses: list[Clause]
    text: str  # leftover words: a name search


@dataclass(frozen=True)
class Suggestion:
    key: str  # the phrase to type, e.g. "not weak to ground"
    clause: Clause
    label: str


@dataclass(frozen=True)
class Suggestions:
    items: list[Suggestion]
    replace: int  # how many trailing words a picked suggestion replaces


class Vocabulary:
    def __init__(
        self,
        *,
        types: Sequence[str],
        names: Sequence[str],
        settings: PokedexSettings,
        season: Season,
    ):
        self._settings = settings
        self._season = season
        self.phrases: dict[str, Clause] = {}

        def add(words, clause):
            for w in words:
                self.phrases.setdefault(w, clause)

        for t in types:
            add([t], Clause("type", t))
        for sw in settings.stat_words:
            kind, value = ("min", sw.min) if sw.min is not None else ("max", sw.max)
            add(sw.words, Clause(kind, value, stat=sw.stat))
        for role in settings.roles.values():
            add(role.words, Clause("role", role.key))
        sid = season.id.lower()
        add(["legal", f"legal in {sid}", sid], Clause("legal", True))
        for t in types:
            add([f"not weak to {t}"], Clause("not_weak", t))
        for name in names:
            spelled = {name, name.replace("-", " ")}
            add([f"{lead} {n}" for lead in ("like", "similar to") for n in spelled],
                Clause("like", name))

        # "spe > 100" is three words, so look at least that far ahead.
        self._longest = max([3, *(len(p.split()) for p in self.phrases)])

    def label(self, c: Clause) -> str:
        if c.kind == "type":
            return f"Type: {c.value.capitalize()}"
        if c.kind == "role":
            return self._settings.roles[c.value].label
        if c.kind == "min":
            return f"{STAT_LABELS[c.stat]} ≥ {c.value}"
        if c.kind == "max":
            return f"{STAT_LABELS[c.stat]} ≤ {c.value}"
        if c.kind == "not_weak":
            return f"Not weak to {c.value.capitalize()}"
        if c.kind == "legal":
            return f"Legal in {self._season.id}"
        if c.kind == "like":
            return f"Like {display_name(c.value)}"
        raise ValueError(f"Unknown clause kind {c.kind!r}")

    def _lookup(self, phrase: str) -> Clause | None:
        return self.phrases.get(phrase) or stat_clause(phrase)

    def parse(self, query: str) -> Parsed:
        words = query.lower().split()
        clauses, leftover, i = [], [], 0
        while i < len(words):
            for n in range(min(self._longest, len(words) - i), 0, -1):
                clause = self._lookup(" ".join(words[i : i + n]))
                if clause:
                    clauses.append(clause)
                    i += n
                    break
            else:
                leftover.append(words[i])
                i += 1
        return Parsed(clauses, " ".join(leftover))

    def suggest(self, query: str, limit: int = 5) -> Suggestions:
        """Tags the last few words could be the start of."""
        words = query.lower().split()
        typed = set(self.parse(query).clauses)
        for n in range(min(self._longest, len(words)), 0, -1):
            fragment = " ".join(words[-n:])
            if len(fragment) < MIN_SUGGEST_CHARS:
                continue
            items: list[Suggestion] = []
            seen = set(typed)
            exact = stat_clause(fragment)
            candidates = ([(fragment, exact)] if exact else []) + [
                (p, c) for p, c in self.phrases.items() if p.startswith(fragment)
            ]
            for phrase, clause in candidates:
                if clause in seen:
                    continue
                seen.add(clause)
                items.append(Suggestion(phrase, clause, self.label(clause)))
                if len(items) == limit:
                    break
            if items:
                return Suggestions(items, n)
        return Suggestions([], 0)
