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
