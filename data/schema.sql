-- PokéLeague Pokédex snapshot, built from PokeAPI by `python -m data.fetch_pokeapi`.
-- Ids are PokeAPI ids. Booleans are 0/1. Free text is the latest English entry.

CREATE TABLE meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE type (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE,
    generation INTEGER NOT NULL
);

-- Attacking multipliers that are not neutral (2.0, 0.5 or 0.0).
-- A pair with no row here means 1.0.
CREATE TABLE type_efficacy (
    attacking_type_id INTEGER NOT NULL REFERENCES type (id),
    defending_type_id INTEGER NOT NULL REFERENCES type (id),
    multiplier        REAL NOT NULL,
    PRIMARY KEY (attacking_type_id, defending_type_id)
) WITHOUT ROWID;

CREATE TABLE ability (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL UNIQUE,
    generation     INTEGER NOT NULL,
    is_main_series INTEGER NOT NULL,
    short_effect   TEXT,
    effect         TEXT
);

CREATE TABLE move (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL UNIQUE,
    type_id        INTEGER NOT NULL REFERENCES type (id),
    damage_class   TEXT,             -- physical | special | status
    power          INTEGER,
    accuracy       INTEGER,
    pp             INTEGER,
    priority       INTEGER NOT NULL,
    target         TEXT,
    effect_chance  INTEGER,
    generation     INTEGER NOT NULL,
    short_effect   TEXT,
    effect         TEXT,
    -- Battle metadata; all NULL for moves PokeAPI has no meta for.
    meta_category  TEXT,
    ailment        TEXT,
    ailment_chance INTEGER,
    crit_rate      INTEGER,
    drain          INTEGER,          -- % of damage dealt; negative is recoil
    healing        INTEGER,          -- % of max HP
    flinch_chance  INTEGER,
    stat_chance    INTEGER,
    min_hits       INTEGER,
    max_hits       INTEGER,
    min_turns      INTEGER,
    max_turns      INTEGER
);

CREATE TABLE move_stat_change (
    move_id INTEGER NOT NULL REFERENCES move (id),
    stat    TEXT NOT NULL,
    change  INTEGER NOT NULL
);

CREATE TABLE species (
    id                      INTEGER PRIMARY KEY,
    name                    TEXT NOT NULL UNIQUE,
    generation              INTEGER NOT NULL,
    is_legendary            INTEGER NOT NULL,
    is_mythical             INTEGER NOT NULL,
    is_baby                 INTEGER NOT NULL,
    evolves_from_species_id INTEGER REFERENCES species (id),
    evolution_chain_id      INTEGER,
    color                   TEXT,
    shape                   TEXT,
    habitat                 TEXT,
    genus                   TEXT,
    flavor_text             TEXT,
    capture_rate            INTEGER,
    growth_rate             TEXT
);
CREATE INDEX species_evolution_chain ON species (evolution_chain_id);

CREATE TABLE species_egg_group (
    species_id INTEGER NOT NULL REFERENCES species (id),
    egg_group  TEXT NOT NULL,
    PRIMARY KEY (species_id, egg_group)
) WITHOUT ROWID;

-- Every PokeAPI Pokémon, including alternate forms (megas, regional forms...).
-- League teams use is_default = 1; opponents may use any of them.
CREATE TABLE pokemon (
    id              INTEGER PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE,
    species_id      INTEGER NOT NULL REFERENCES species (id),
    is_default      INTEGER NOT NULL,
    height_dm       INTEGER,
    weight_hg       INTEGER,
    base_experience INTEGER,
    hp              INTEGER NOT NULL,
    attack          INTEGER NOT NULL,
    defense         INTEGER NOT NULL,
    special_attack  INTEGER NOT NULL,
    special_defense INTEGER NOT NULL,
    speed           INTEGER NOT NULL,
    bst             INTEGER NOT NULL,  -- base-stat total, used by tier caps
    sprite_url      TEXT,
    artwork_url     TEXT
);
CREATE INDEX pokemon_species ON pokemon (species_id);

CREATE TABLE pokemon_type (
    pokemon_id INTEGER NOT NULL REFERENCES pokemon (id),
    slot       INTEGER NOT NULL,
    type_id    INTEGER NOT NULL REFERENCES type (id),
    PRIMARY KEY (pokemon_id, slot)
) WITHOUT ROWID;
CREATE INDEX pokemon_type_type ON pokemon_type (type_id);

CREATE TABLE pokemon_ability (
    pokemon_id INTEGER NOT NULL REFERENCES pokemon (id),
    slot       INTEGER NOT NULL,
    ability_id INTEGER NOT NULL REFERENCES ability (id),
    is_hidden  INTEGER NOT NULL,
    PRIMARY KEY (pokemon_id, slot)
) WITHOUT ROWID;
CREATE INDEX pokemon_ability_ability ON pokemon_ability (ability_id);

-- Learnset merged across every game: one row per (Pokémon, move, method).
-- level is the lowest level-up level (0 = on evolution); NULL for other methods.
CREATE TABLE pokemon_move (
    pokemon_id   INTEGER NOT NULL REFERENCES pokemon (id),
    move_id      INTEGER NOT NULL REFERENCES move (id),
    learn_method TEXT NOT NULL,
    level        INTEGER,
    PRIMARY KEY (pokemon_id, move_id, learn_method)
) WITHOUT ROWID;
CREATE INDEX pokemon_move_move ON pokemon_move (move_id);

-- One edge per evolution, described by its first listed trigger.
CREATE TABLE evolution (
    chain_id        INTEGER NOT NULL,
    from_species_id INTEGER NOT NULL REFERENCES species (id),
    to_species_id   INTEGER NOT NULL REFERENCES species (id),
    trigger         TEXT,
    min_level       INTEGER,
    item            TEXT,
    PRIMARY KEY (from_species_id, to_species_id)
) WITHOUT ROWID;

-- Neutral natures have NULL increased/decreased stats.
CREATE TABLE nature (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL UNIQUE,
    increased_stat TEXT,
    decreased_stat TEXT
);
