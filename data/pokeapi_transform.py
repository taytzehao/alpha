"""Turn PokeAPI JSON responses into SQLite rows.

Each ``*_rows`` function takes one API response and returns
``{table_name: [row, ...]}``, with rows keyed by column name (see schema.sql).
Everything here is pure, so it can be tested without a network or database.
"""

from __future__ import annotations

Rows = dict[str, list[dict]]

STAT_COLUMNS = {
    "hp": "hp",
    "attack": "attack",
    "defense": "defense",
    "special-attack": "special_attack",
    "special-defense": "special_defense",
    "speed": "speed",
}

EFFICACY = {"double_damage_to": 2.0, "half_damage_to": 0.5, "no_damage_to": 0.0}


def url_id(url: str) -> int:
    return int(url.rstrip("/").rsplit("/", 1)[-1])


def english(entries: list[dict], field: str) -> str | None:
    """Latest English ``field`` in a list of localised entries, on one line."""
    texts = [e[field] for e in entries if e["language"]["name"] == "en"]
    return " ".join(texts[-1].split()) if texts else None


def _name(resource: dict | None) -> str | None:
    return resource["name"] if resource else None


def pokemon_rows(p: dict) -> Rows:
    pokemon_id = p["id"]
    stats = {STAT_COLUMNS[s["stat"]["name"]]: s["base_stat"] for s in p["stats"]}
    pokemon = {
        "id": pokemon_id,
        "name": p["name"],
        "species_id": url_id(p["species"]["url"]),
        "is_default": int(p["is_default"]),
        "height_dm": p["height"],
        "weight_hg": p["weight"],
        "base_experience": p["base_experience"],
        **stats,
        "bst": sum(stats.values()),
        "sprite_url": p["sprites"]["front_default"],
        "artwork_url": p["sprites"]["other"]["official-artwork"]["front_default"],
    }
    types = [
        {"pokemon_id": pokemon_id, "slot": t["slot"], "type_id": url_id(t["type"]["url"])}
        for t in p["types"]
    ]
    abilities = [
        {
            "pokemon_id": pokemon_id,
            "slot": a["slot"],
            "ability_id": url_id(a["ability"]["url"]),
            "is_hidden": int(a["is_hidden"]),
        }
        for a in p["abilities"]
    ]
    return {
        "pokemon": [pokemon],
        "pokemon_type": types,
        "pokemon_ability": abilities,
        "pokemon_move": _learnset(pokemon_id, p["moves"]),
    }


def _learnset(pokemon_id: int, moves: list[dict]) -> list[dict]:
    """One row per (move, learn method), merged across every game.

    ``level`` is the lowest level the move is learned at by level-up, and
    None for other methods.
    """
    learned: dict[tuple[int, str], int | None] = {}
    for entry in moves:
        move_id = url_id(entry["move"]["url"])
        for detail in entry["version_group_details"]:
            method = detail["move_learn_method"]["name"]
            level = detail["level_learned_at"] if method == "level-up" else None
            key = (move_id, method)
            if key not in learned or (level is not None and level < learned[key]):
                learned[key] = level
    return [
        {"pokemon_id": pokemon_id, "move_id": move_id, "learn_method": method, "level": level}
        for (move_id, method), level in learned.items()
    ]


def species_rows(s: dict) -> Rows:
    species_id = s["id"]
    species = {
        "id": species_id,
        "name": s["name"],
        "generation": url_id(s["generation"]["url"]),
        "is_legendary": int(s["is_legendary"]),
        "is_mythical": int(s["is_mythical"]),
        "is_baby": int(s["is_baby"]),
        "evolves_from_species_id": (
            url_id(s["evolves_from_species"]["url"]) if s["evolves_from_species"] else None
        ),
        "evolution_chain_id": (
            url_id(s["evolution_chain"]["url"]) if s["evolution_chain"] else None
        ),
        "color": _name(s["color"]),
        "shape": _name(s["shape"]),
        "habitat": _name(s["habitat"]),
        "genus": english(s["genera"], "genus"),
        "flavor_text": english(s["flavor_text_entries"], "flavor_text"),
        "capture_rate": s["capture_rate"],
        "growth_rate": _name(s["growth_rate"]),
    }
    egg_groups = [{"species_id": species_id, "egg_group": g["name"]} for g in s["egg_groups"]]
    return {"species": [species], "species_egg_group": egg_groups}


def move_rows(m: dict) -> Rows:
    meta = m["meta"] or {}
    move = {
        "id": m["id"],
        "name": m["name"],
        "type_id": url_id(m["type"]["url"]),
        "damage_class": _name(m["damage_class"]),
        "power": m["power"],
        "accuracy": m["accuracy"],
        "pp": m["pp"],
        "priority": m["priority"],
        "target": _name(m["target"]),
        "effect_chance": m["effect_chance"],
        "generation": url_id(m["generation"]["url"]),
        "short_effect": english(m["effect_entries"], "short_effect"),
        "effect": english(m["effect_entries"], "effect"),
        "meta_category": _name(meta.get("category")),
        "ailment": _name(meta.get("ailment")),
        **{
            key: meta.get(key)
            for key in (
                "ailment_chance", "crit_rate", "drain", "healing", "flinch_chance",
                "stat_chance", "min_hits", "max_hits", "min_turns", "max_turns",
            )
        },
    }
    stat_changes = [
        {"move_id": m["id"], "stat": c["stat"]["name"], "change": c["change"]}
        for c in m["stat_changes"]
    ]
    return {"move": [move], "move_stat_change": stat_changes}


def ability_rows(a: dict) -> Rows:
    return {
        "ability": [
            {
                "id": a["id"],
                "name": a["name"],
                "generation": url_id(a["generation"]["url"]),
                "is_main_series": int(a["is_main_series"]),
                "short_effect": english(a["effect_entries"], "short_effect"),
                "effect": english(a["effect_entries"], "effect"),
            }
        ]
    }


def type_rows(t: dict) -> Rows:
    """The type, plus its non-neutral attacking multipliers (missing pair = 1.0)."""
    efficacy = [
        {"attacking_type_id": t["id"], "defending_type_id": url_id(d["url"]), "multiplier": multiplier}
        for relation, multiplier in EFFICACY.items()
        for d in t["damage_relations"][relation]
    ]
    return {
        "type": [{"id": t["id"], "name": t["name"], "generation": url_id(t["generation"]["url"])}],
        "type_efficacy": efficacy,
    }


def evolution_rows(chain: dict) -> Rows:
    """One edge per evolution, using the first listed way to trigger it."""
    edges: list[dict] = []

    def walk(link: dict) -> None:
        from_id = url_id(link["species"]["url"])
        for child in link["evolves_to"]:
            detail = child["evolution_details"][0] if child["evolution_details"] else {}
            edges.append(
                {
                    "chain_id": chain["id"],
                    "from_species_id": from_id,
                    "to_species_id": url_id(child["species"]["url"]),
                    "trigger": _name(detail.get("trigger")),
                    "min_level": detail.get("min_level"),
                    "item": _name(detail.get("item")),
                }
            )
            walk(child)

    walk(chain["chain"])
    return {"evolution": edges}


def nature_rows(n: dict) -> Rows:
    return {
        "nature": [
            {
                "id": n["id"],
                "name": n["name"],
                "increased_stat": _name(n["increased_stat"]),
                "decreased_stat": _name(n["decreased_stat"]),
            }
        ]
    }
