"""Read the Pokédex from the committed SQLite snapshot (never from PokeAPI)."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from core.pokedex.pokedex import Pokedex
from core.pokedex.pokemon import Ability, BaseStats, Pokemon
from core.pokedex.settings import load_settings
from core.pokedex.typechart import TypeChart
from core.pokeleague.season import load_season

DEFAULT_DB = Path(__file__).resolve().parent / "pokeleague.sqlite"


@dataclass(frozen=True)
class LearnedMove:
    name: str
    type: str
    damage_class: str  # physical | special | status
    power: int | None
    accuracy: int | None
    pp: int | None
    methods: tuple[str, ...]  # level-up, machine, tutor, egg, ...
    level: int | None  # lowest level-up level, if learned by level-up
    priority: int = 0
    min_hits: int | None = None  # multi-hit moves only
    max_hits: int | None = None


def _connect(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def load_pokemon(db_path: str | Path = DEFAULT_DB) -> list[Pokemon]:
    """Every species in its default form, which is the one league teams use."""
    with closing(_connect(db_path)) as conn:
        types: dict[int, list[str]] = {}
        for row in conn.execute(
            "SELECT pt.pokemon_id, t.name FROM pokemon_type pt "
            "JOIN type t ON t.id = pt.type_id ORDER BY pt.pokemon_id, pt.slot"
        ):
            types.setdefault(row[0], []).append(row[1])

        abilities: dict[int, list[Ability]] = {}
        for row in conn.execute(
            "SELECT pa.pokemon_id, a.name, pa.is_hidden, a.short_effect "
            "FROM pokemon_ability pa JOIN ability a ON a.id = pa.ability_id "
            "ORDER BY pa.pokemon_id, pa.slot"
        ):
            abilities.setdefault(row[0], []).append(
                Ability(row[1], hidden=bool(row[2]), effect=row[3] or "")
            )

        rows = conn.execute(
            "SELECT p.*, s.name AS species_name, s.is_legendary, s.is_mythical, "
            "s.is_baby, s.genus, s.flavor_text "
            "FROM pokemon p JOIN species s ON s.id = p.species_id "
            "WHERE p.is_default = 1 ORDER BY p.species_id"
        ).fetchall()

    return [
        Pokemon(
            name=r["species_name"],
            dex=r["species_id"],
            types=tuple(types.get(r["id"], ())),
            stats=BaseStats(
                (
                    r["hp"], r["attack"], r["defense"],
                    r["special_attack"], r["special_defense"], r["speed"],
                )
            ),
            abilities=tuple(abilities.get(r["id"], ())),
            legendary=bool(r["is_legendary"]),
            mythical=bool(r["is_mythical"]),
            baby=bool(r["is_baby"]),
            form=r["name"],
            genus=r["genus"] or "",
            flavor_text=r["flavor_text"] or "",
            sprite_url=r["sprite_url"] or "",
            artwork_url=r["artwork_url"] or "",
        )
        for r in rows
    ]


def load_type_chart(db_path: str | Path = DEFAULT_DB) -> TypeChart:
    """The types Pokémon actually have (PokeAPI also lists stellar, shadow, unknown)."""
    with closing(_connect(db_path)) as conn:
        types = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM type WHERE id IN "
                "(SELECT DISTINCT type_id FROM pokemon_type) ORDER BY id"
            )
        ]
        efficacy = {
            (row[0], row[1]): row[2]
            for row in conn.execute(
                "SELECT a.name, d.name, e.multiplier FROM type_efficacy e "
                "JOIN type a ON a.id = e.attacking_type_id "
                "JOIN type d ON d.id = e.defending_type_id"
            )
        }
    return TypeChart(efficacy, types)


_LEARNSET_SQL = (
    "SELECT s.name AS species, m.name, t.name AS type, m.damage_class, m.power, m.accuracy, m.pp, "
    "m.priority, m.min_hits, m.max_hits, "
    "group_concat(DISTINCT pm.learn_method) AS methods, "
    "min(CASE WHEN pm.learn_method = 'level-up' THEN pm.level END) AS level "
    "FROM pokemon p "
    "JOIN species s ON s.id = p.species_id "
    "JOIN pokemon_move pm ON pm.pokemon_id = p.id "
    "JOIN move m ON m.id = pm.move_id "
    "JOIN type t ON t.id = m.type_id "
    "WHERE p.is_default = 1 {where}"
    "GROUP BY p.id, m.id ORDER BY s.name, m.name"
)


def _learned_move(r: sqlite3.Row) -> LearnedMove:
    return LearnedMove(
        name=r["name"],
        type=r["type"],
        damage_class=r["damage_class"] or "status",
        power=r["power"],
        accuracy=r["accuracy"],
        pp=r["pp"],
        methods=tuple(sorted(r["methods"].split(","))),
        level=r["level"],
        priority=r["priority"],
        min_hits=r["min_hits"],
        max_hits=r["max_hits"],
    )


def load_learnset(species: str, db_path: str | Path = DEFAULT_DB) -> list[LearnedMove]:
    """Moves the species' default form can learn in any game, one row per move."""
    with closing(_connect(db_path)) as conn:
        rows = conn.execute(_LEARNSET_SQL.format(where="AND s.name = ? "), (species,)).fetchall()
    return [_learned_move(r) for r in rows]


def load_learnsets(db_path: str | Path = DEFAULT_DB) -> dict[str, list[LearnedMove]]:
    """``load_learnset`` for every species at once, keyed by species name."""
    learnsets: dict[str, list[LearnedMove]] = {}
    with closing(_connect(db_path)) as conn:
        for r in conn.execute(_LEARNSET_SQL.format(where="")):
            learnsets.setdefault(r["species"], []).append(_learned_move(r))
    return learnsets


def load_final_evolutions(db_path: str | Path = DEFAULT_DB) -> frozenset[str]:
    """Species that evolve into nothing: fully evolved, or never evolving."""
    with closing(_connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT name FROM species s WHERE NOT EXISTS "
            "(SELECT 1 FROM species e WHERE e.evolves_from_species_id = s.id)"
        )
        return frozenset(r[0] for r in rows)


def load_pokedex(db_path: str | Path = DEFAULT_DB) -> Pokedex:
    """The snapshot plus config/pokedex.toml and the current season's rules."""
    return Pokedex(
        load_pokemon(db_path),
        chart=load_type_chart(db_path),
        settings=load_settings(),
        season=load_season(),
    )
