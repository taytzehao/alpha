"""SAMPLE DATA for the PokéLeague page, used only while the core seams are stubs.

None of this is real. It is one Season 1 league with three teams and one battle,
written by hand so every screen has something to show. The battle is abridged:
each fight keeps its two opening turns and its last turn. Delete each piece
once the seam it stands in for (named in ``ui/components/league_data.py``) is built.
"""

from __future__ import annotations

from typing import NamedTuple

from core.pokeleague.battle import Battle, Event, Fight, PokemonTotals, SideState, Turn
from core.pokeleague.catalog import MoveOption, PokemonOption
from core.pokeleague.league import League
from core.pokeleague.rules import BAN_CATEGORIES, LeagueRules, TierCap
from core.pokeleague.team import Team, TeamMember

SAMPLE_RULES = LeagueRules(
    season="S1",
    name="Season 1",
    team_size=6,
    max_moves=4,
    banned_categories=BAN_CATEGORIES,
    tier_caps=(TierCap(bst_over=550, max=1), TierCap(bst_over=500, max=2), TierCap(bst_over=450, max=4)),
)

# --- Catalog: only the Pokémon on the sample teams ----------------------------------

# name: (types, BST, abilities, learnset)
_POKEMON = {
    "garchomp": ("dragon ground", 600, "rough-skin sand-veil", "earthquake outrage fire-fang stone-edge dragon-claw"),
    "volcarona": ("bug fire", 550, "flame-body swarm", "fire-blast bug-buzz giga-drain hurricane flamethrower"),
    "gengar": ("ghost poison", 500, "cursed-body", "shadow-ball sludge-bomb focus-blast thunderbolt dazzling-gleam"),
    "scizor": ("bug steel", 500, "technician swarm", "bullet-punch x-scissor superpower iron-head u-turn"),
    "rotom": ("electric ghost", 440, "levitate", "thunderbolt shadow-ball dark-pulse"),
    "dugtrio": ("ground", 425, "arena-trap sand-veil", "earthquake stone-edge sucker-punch rock-slide"),
    "weavile": ("dark ice", 510, "pressure pickpocket", "knock-off ice-punch low-kick ice-shard"),
    "greninja": ("water dark", 530, "torrent protean", "hydro-pump dark-pulse ice-beam gunk-shot u-turn"),
    "jolteon": ("electric", 525, "volt-absorb quick-feet", "thunderbolt shadow-ball quick-attack"),
    "infernape": ("fire fighting", 534, "blaze iron-fist", "close-combat flare-blitz mach-punch u-turn stone-edge"),
    "excadrill": ("ground steel", 508, "sand-rush mold-breaker", "earthquake iron-head rock-slide x-scissor"),
    "pikachu": ("electric", 320, "static lightning-rod", "volt-tackle thunderbolt iron-tail quick-attack surf"),
    "charizard": ("fire flying", 534, "blaze solar-power", "flamethrower air-slash dragon-pulse earthquake fire-blast"),
    "azumarill": ("water fairy", 420, "huge-power thick-fat", "play-rough aqua-tail ice-punch superpower waterfall"),
    "ferrothorn": ("grass steel", 489, "iron-barbs", "power-whip gyro-ball knock-off iron-head"),
    "toxapex": ("poison water", 495, "regenerator merciless", "scald sludge-bomb ice-beam surf"),
}

# name: (type, power)
_MOVES = {
    "air-slash": ("flying", 75), "aqua-tail": ("water", 90), "bug-buzz": ("bug", 90),
    "bullet-punch": ("steel", 40), "close-combat": ("fighting", 120), "dark-pulse": ("dark", 80),
    "dazzling-gleam": ("fairy", 80), "dragon-claw": ("dragon", 80), "dragon-pulse": ("dragon", 85),
    "earthquake": ("ground", 100), "fire-blast": ("fire", 110), "fire-fang": ("fire", 65),
    "flamethrower": ("fire", 90), "flare-blitz": ("fire", 120), "focus-blast": ("fighting", 120),
    "giga-drain": ("grass", 75), "gunk-shot": ("poison", 120), "gyro-ball": ("steel", None),
    "hurricane": ("flying", 110), "hydro-pump": ("water", 110), "ice-beam": ("ice", 90),
    "ice-punch": ("ice", 75), "ice-shard": ("ice", 40), "iron-head": ("steel", 80),
    "iron-tail": ("steel", 100), "knock-off": ("dark", 65), "low-kick": ("fighting", None),
    "mach-punch": ("fighting", 40), "outrage": ("dragon", 120), "play-rough": ("fairy", 90),
    "power-whip": ("grass", 120), "quick-attack": ("normal", 40), "rock-slide": ("rock", 75),
    "scald": ("water", 80), "shadow-ball": ("ghost", 80), "sludge-bomb": ("poison", 90),
    "stone-edge": ("rock", 100), "sucker-punch": ("dark", 70), "superpower": ("fighting", 120),
    "surf": ("water", 90), "thunderbolt": ("electric", 90), "u-turn": ("bug", 70),
    "volt-tackle": ("electric", 120), "waterfall": ("water", 80), "x-scissor": ("bug", 80),
}

SAMPLE_POKEMON = tuple(
    PokemonOption(name, tuple(types.split()), bst, tuple(abilities.split()))
    for name, (types, bst, abilities, _) in sorted(_POKEMON.items())
)
SAMPLE_MOVES = tuple(MoveOption(name, type_, power) for name, (type_, power) in sorted(_MOVES.items()))
SAMPLE_LEARNSETS = {name: tuple(sorted(moves.split())) for name, (_, _, _, moves) in _POKEMON.items()}

# --- Teams ----------------------------------------------------------------------------


def _team(name: str, rows: list[tuple[str, str, str]]) -> Team:
    return Team(name, tuple(TeamMember(p, ability, tuple(moves.split())) for p, ability, moves in rows))


HEAVY_HITTERS = _team(
    "Heavy hitters",
    [
        ("garchomp", "rough-skin", "earthquake outrage fire-fang stone-edge"),
        ("volcarona", "flame-body", "fire-blast bug-buzz giga-drain hurricane"),
        ("gengar", "cursed-body", "shadow-ball sludge-bomb focus-blast thunderbolt"),
        ("scizor", "technician", "bullet-punch x-scissor superpower u-turn"),
        ("rotom", "levitate", "thunderbolt shadow-ball dark-pulse"),
        ("dugtrio", "arena-trap", "earthquake stone-edge sucker-punch"),
    ],
)
SPEEDSTERS = _team(
    "Speedsters",
    [
        ("weavile", "pressure", "knock-off ice-punch low-kick ice-shard"),
        ("greninja", "protean", "hydro-pump dark-pulse ice-beam gunk-shot"),
        ("jolteon", "volt-absorb", "thunderbolt shadow-ball quick-attack"),
        ("infernape", "blaze", "close-combat flare-blitz mach-punch u-turn"),
        ("dugtrio", "arena-trap", "earthquake stone-edge sucker-punch rock-slide"),
        ("excadrill", "sand-rush", "earthquake iron-head rock-slide x-scissor"),
    ],
)
FAN_FAVOURITES = _team(
    "Fan favourites",
    [
        ("pikachu", "static", "volt-tackle thunderbolt iron-tail quick-attack"),
        ("charizard", "blaze", "flamethrower air-slash dragon-pulse earthquake"),
        ("gengar", "cursed-body", "shadow-ball sludge-bomb thunderbolt dazzling-gleam"),
        ("azumarill", "huge-power", "play-rough aqua-tail ice-punch superpower"),
        ("ferrothorn", "iron-barbs", "power-whip gyro-ball knock-off"),
        ("toxapex", "regenerator", "scald sludge-bomb ice-beam"),
    ],
)

# --- Battle: Heavy hitters (a) vs Speedsters (b), abridged ----------------------------

_NAMES = {"a": HEAVY_HITTERS.name, "b": SPEEDSTERS.name}


class _FightRow(NamedTuple):
    number: int
    winner: str
    last_turn: int
    left: int
    """Winner's Pokémon still standing."""
    mvp: str
    kos: int
    super_effective: tuple[int, int]
    """Super-effective hits landed by the winner, then the loser."""
    opening: tuple[int, int, int]
    """HP lost by Weavile on turn 1, then by Garchomp on turns 1 and 2."""
    finisher: str
    finisher_hp: int
    move: str
    victim: str
    victim_hp: int


# Leads never change (slot 1 leads), so every fight opens Garchomp vs Weavile.
_FIGHTS = [
    _FightRow(1, "a", 14, 3, "garchomp", 3, (4, 2), (58, 34, 41), "dugtrio", 47, "Earthquake", "excadrill", 61),
    _FightRow(2, "b", 17, 2, "infernape", 3, (5, 3), (55, 38, 48), "infernape", 52, "Close Combat", "dugtrio", 74),
    _FightRow(3, "a", 12, 4, "garchomp", 4, (5, 2), (61, 31, 39), "rotom", 80, "Thunderbolt", "greninja", 52),
    _FightRow(4, "a", 15, 2, "volcarona", 3, (3, 3), (57, 36, 44), "volcarona", 33, "Fire Blast", "excadrill", 88),
    _FightRow(5, "b", 19, 1, "weavile", 2, (4, 4), (52, 40, 50), "excadrill", 18, "Earthquake", "rotom", 43),
    _FightRow(6, "a", 11, 3, "garchomp", 3, (6, 1), (63, 33, 37), "garchomp", 25, "Earthquake", "jolteon", 67),
    _FightRow(7, "b", 16, 3, "greninja", 3, (4, 3), (54, 37, 52), "greninja", 61, "Ice Beam", "garchomp", 39),
    _FightRow(8, "a", 13, 2, "gengar", 2, (3, 2), (60, 35, 42), "gengar", 44, "Focus Blast", "weavile", 58),
    _FightRow(9, "a", 18, 1, "scizor", 2, (4, 4), (56, 39, 46), "scizor", 12, "Bullet Punch", "jolteon", 21),
    _FightRow(10, "b", 14, 2, "jolteon", 3, (5, 3), (53, 41, 49), "jolteon", 70, "Thunderbolt", "volcarona", 64),
]


def _name(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-"))


def _sample_fight(row: _FightRow) -> Fight:
    winner, loser = (row.winner, "b" if row.winner == "a" else "a")
    weavile_lost, garchomp_lost_1, garchomp_lost_2 = row.opening
    standing = SideState(row.finisher, row.finisher_hp, row.left)
    wiped_out = SideState(None, 0, 0)
    turns = (
        Turn(
            1,
            (
                Event("a", "send", "Heavy hitters sends out Garchomp."),
                Event("b", "send", "Speedsters sends out Weavile."),
                Event("b", "hit", f"Weavile used Ice Shard. It's super effective! Garchomp lost {garchomp_lost_1}% HP."),
                Event("a", "hit", f"Garchomp used Earthquake. Weavile lost {weavile_lost}% HP."),
            ),
            SideState("garchomp", 100 - garchomp_lost_1, 6),
            SideState("weavile", 100 - weavile_lost, 6),
        ),
        Turn(
            2,
            (
                Event("b", "hit", f"Weavile used Ice Punch. It's super effective! Garchomp lost {garchomp_lost_2}% HP."),
                Event("a", "hit", f"Garchomp used Earthquake. Weavile lost {100 - weavile_lost}% HP."),
                Event("b", "faint", "Weavile fainted!"),
                Event("b", "send", "Speedsters sends out Greninja."),
            ),
            SideState("garchomp", 100 - garchomp_lost_1 - garchomp_lost_2, 6),
            SideState("greninja", 100, 5),
        ),
        Turn(
            row.last_turn,
            (
                Event(winner, "hit", f"{_name(row.finisher)} used {row.move}. {_name(row.victim)} lost {row.victim_hp}% HP."),
                Event(loser, "faint", f"{_name(row.victim)} fainted! {_NAMES[loser]} has no Pokémon left."),
            ),
            standing if winner == "a" else wiped_out,
            standing if winner == "b" else wiped_out,
        ),
    )
    summary = (
        f"{_NAMES[winner]} won with {row.left} of 6 Pokémon left after {row.last_turn} turns.",
        f"MVP: {_NAMES[winner]}' {_name(row.mvp)} with {row.kos} KOs.",
        f"Type matchups: {_NAMES[winner]} landed {row.super_effective[0]} super-effective hits, "
        f"{_NAMES[loser]} {row.super_effective[1]}.",
    )
    return Fight(row.number, winner, turns, summary)


def _totals(side: str, team: Team, rows: list[tuple[int, int, float]]) -> list[PokemonTotals]:
    return [PokemonTotals(side, m.pokemon, kos, faints, dmg) for m, (kos, faints, dmg) in zip(team.members, rows)]


SAMPLE_BATTLE = Battle(
    team_a=HEAVY_HITTERS,
    team_b=SPEEDSTERS,
    seed=5,
    fights=tuple(_sample_fight(row) for row in _FIGHTS),
    winner="a",
    summary=(
        "Heavy hitters won the battle 6–4.",
        "Top scorer: Heavy hitters' Garchomp with 17 KOs across 10 fights.",
        "Type matchups: Heavy hitters landed 41 super-effective hits to Speedsters' 33.",
        "Speed: Speedsters moved first in 68% of turns, but their frail leads fell fast.",
        "Weak link: Speedsters' Jolteon fainted in 9 of 10 fights, averaging 23% damage per fight.",
    ),
    totals=tuple(
        _totals("a", HEAVY_HITTERS, [(17, 6, 88), (9, 7, 61), (8, 8, 54), (6, 7, 47), (5, 8, 39), (4, 9, 31)])
        + _totals("b", SPEEDSTERS, [(8, 10, 52), (11, 9, 66), (3, 9, 23), (10, 8, 63), (5, 7, 41), (7, 6, 48)])
    ),
    played_at=None,
)


def sample_leagues() -> list[League]:
    """A fresh copy of the sample Season 1 league for one browser session."""
    return [League(SAMPLE_RULES, teams=[HEAVY_HITTERS, SPEEDSTERS, FAN_FAVOURITES], battles=[SAMPLE_BATTLE])]
