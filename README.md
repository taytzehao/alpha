# PokéLeague

## Running

```bash
docker compose up
```

Then open http://localhost:8501.

## Development

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
.venv/bin/pytest
.venv/bin/streamlit run app.py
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
