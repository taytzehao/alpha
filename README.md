# PokéLeague

## Running

```bash
docker compose up
```

Then open http://localhost:8501.

This starts two services:

| Service  | What it is                                                   | Port                     |
|----------|--------------------------------------------------------------|--------------------------|
| `app`    | Streamlit UI and the Python core (`ui/`, `core/`, `data/`)   | 8501                     |
| `engine` | Battle engine: Pokémon Showdown's simulator behind HTTP      | 3000 (localhost only)    |

## Battle engine

Battles run in [Pokémon Showdown](https://github.com/smogon/pokemon-showdown)'s
open-source simulator (npm `pokemon-showdown`, pinned), wrapped in a small Node
service in `engine/`. The Python side calls it through
`core.pokeleague.engine.BattleEngine`.

Why Showdown rather than our own engine: it implements the full Gen 9 mechanics
(abilities, items, status, weather, crits, speed ties), so a win rate we measure
should sit close to the league's own engine. Writing that ourselves would take
the whole time budget and still be less faithful.

- **API:** `POST /battle` with `{"p1": [set...], "p2": [set...], "seed": 42}`
  returns `{"winner": "p1" | "p2" | null, "turns", "seed", "log"}`. `log` is
  Showdown's battle protocol, which the Battle page can turn into an explanation.
  The same teams and seed always replay the same battle.
- **Sets** use Showdown's shape (`species`, `ability`, `moves`, `level`,
  `nature`, `ivs`, `evs`). PokeAPI names (`mr-mime`, `rough-skin`, `u-turn`) work
  as they are. The season's rules set level, IVs, EVs and nature, so the engine
  knows nothing about seasons.
- **Format:** `[Gen 9] Custom Game`, with no legality checks because opponents may
  use any Pokémon. League legality is checked in Python.
- **Player AI:** for now both sides use Showdown's `RandomPlayerAI`, which picks a
  random move each turn and only switches when forced. Slot 1 leads.
- **Speed:** about 90 full 6v6 battles per second on one engine process, including
  the HTTP round trip (measured locally in Docker, one request at a time).

Assumption: Pokémon data shown to users and used for legality comes from
PokeAPI. Battle mechanics, meaning move effects and damage, come from
Showdown's own data.

## Development

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
.venv/bin/pytest
.venv/bin/streamlit run app.py
```

Battle engine (Node 24):

```bash
cd engine
npm ci --omit=optional --ignore-scripts
npm test
```

To run the Python app on your machine against a real engine, start only the
engine in Docker:

```bash
docker compose up engine
ENGINE_URL=http://localhost:3000 .venv/bin/pytest tests/test_engine_integration.py
```

## Data

All Pokémon data comes from [PokeAPI](https://pokeapi.co). The app never calls
PokeAPI at runtime. It reads `data/pokeleague.sqlite`, a snapshot committed to
the repo, so a fresh clone works offline and launch-day traffic never reaches
PokeAPI.

To refresh the snapshot:

```bash
.venv/bin/python -m data.fetch_pokeapi
```

Each raw response is cached as gzipped JSON under `data/cache/pokeapi/`
(gitignored). Re-runs only fetch what is missing; pass `--refresh` to refetch
everything. A full fetch is about 4,300 requests. The DB is built in a temp
file, checked for dangling foreign keys, and only then swapped in.

The tables are listed in [data/schema.sql](data/schema.sql):

| Table | What |
|---|---|
| `pokemon` | Every Pokémon, including forms (`is_default` marks the league-legal one), with base stats and BST |
| `species` | Legendary, mythical and baby flags, generation, evolution chain, genus and Pokédex text |
| `pokemon_type`, `pokemon_ability` | Types by slot, and abilities with `is_hidden` |
| `pokemon_move` | The learnset: one row per (Pokémon, move, learn method) |
| `move`, `move_stat_change` | Type, class, power, accuracy, PP, priority, and battle meta (ailments, drain, crits, multi-hit) |
| `ability`, `type`, `type_efficacy`, `nature`, `evolution` | The rest. `type_efficacy` only stores non-neutral pairs, so a missing pair means 1.0 |

Assumptions and cuts:

- **Learnsets are merged across all games.** A move counts as "in its own
  learnset" if any game teaches it. This keeps the snapshot small enough to
  commit. A per-game rule such as "Gen 9 moves only" would need per-version
  rows, which can be rebuilt from the raw cache.
- **PokeAPI has no paradox or Ultra Beast flag.** Season rules have to name
  them (or derive them: every Ultra Beast has Beast Boost, every paradox
  Pokémon has Protosynthesis or Quark Drive).
- Not fetched: items, encounter locations, contest data and per-generation
  stat or type history. Season 1 doesn't need them.
