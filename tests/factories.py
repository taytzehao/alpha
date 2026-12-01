"""Small builders for hand-made Pokémon, so tests read like the data they use."""

from core.pokedex.pokemon import Ability, BaseStats, Pokemon


def mon(name, types, hp, atk, df, spa, spd, spe, *, dex=0, abilities=(), **flags):
    return Pokemon(
        name=name,
        dex=dex,
        types=tuple(types.split()),
        stats=BaseStats((hp, atk, df, spa, spd, spe)),
        abilities=tuple(abilities),
        **flags,
    )


GENGAR = mon(
    "gengar", "ghost poison", 60, 65, 60, 130, 75, 110, dex=94,
    abilities=[Ability("cursed-body", hidden=False)],
)
HAUNTER = mon("haunter", "ghost poison", 45, 50, 45, 115, 55, 95, dex=93)
MISMAGIUS = mon("mismagius", "ghost", 60, 60, 60, 105, 105, 105, dex=429)
ALAKAZAM = mon("alakazam", "psychic", 55, 50, 45, 135, 95, 120, dex=65)
GARCHOMP = mon("garchomp", "dragon ground", 108, 130, 95, 80, 85, 102, dex=445)
BLISSEY = mon("blissey", "normal", 255, 10, 10, 75, 135, 55, dex=242)
SPIRITOMB = mon("spiritomb", "ghost dark", 50, 92, 108, 92, 108, 35, dex=442)
MEWTWO = mon("mewtwo", "psychic", 106, 110, 90, 154, 90, 130, dex=150, legendary=True)
SHEDINJA = mon("shedinja", "bug ghost", 1, 90, 45, 30, 30, 40, dex=292)


def chart():
    """The real type chart, from the snapshot."""
    from data.pokedex_store import load_type_chart

    return load_type_chart()


def season():
    from core.pokeleague.season import load_season

    return load_season("season1")


def settings():
    from core.pokedex.settings import load_settings

    return load_settings()
