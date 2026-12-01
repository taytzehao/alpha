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

## Pokédex

Built for fans browsing on a phone, who want "a Pokémon like this one, but…",
and for trainers checking what is legal this season. Both use the same two
screens.

**Smart search bar.** Typed words become removable tags. The parser matches
the longest phrase first, and leftover words search names. Suggestions and an
"Enter adds …" preview show while you type. Enter commits the tags, and
Backspace in an empty box removes the last one. Tap (i) to see examples of
what you can search.

| Type this | Tag |
|---|---|
| `fire`, `ghost` | Type. Picking two types finds Pokémon with both |
| `fast`, `very fast`, `slow` | Speed ≥ 100, Speed ≥ 120, Speed ≤ 60 |
| `bulky` | HP + Def + SpD ≥ 270 |
| `special attacker`, `physical attacker` | That attack stat ≥ 110 and higher than the other one |
| `legal` | Legal in this season |
| `not weak to ground` | Takes at most neutral damage from Ground |
| `like gengar` | Sorts by similarity to Gengar |
| `spe>100`, `bst<=500` | Exact stat bounds |

**Filter sheet.** The filter button opens every filter in one sheet. The sheet
and the bar edit the same state. The sheet works on a draft and shows a live
"Show N Pokémon" count. Invalid stat input gets an inline error. X discards
the draft.

**Similarity.** `like X` and "Similar Pokémon" use one score:
0.65 × stat closeness + 0.35 × shared types. Stat closeness is the Euclidean
distance over the six base stats, falling to 0 at a distance of 150. Shared
types is the Jaccard overlap.

**Pokémon page.** Casual information comes first: artwork, a plain-English
summary, Speed/Power/Toughness word ratings, strong against / watch out for,
and the three most similar Pokémon. Competitive details come below the
divider: legality and BST caps, base and level-50 stats, abilities, the
damage-taken table and the learnset. The words come from stat thresholds,
not an LLM.

**Rules are configuration.**
[config/seasons/season1.toml](config/seasons/season1.toml) holds the bans,
BST tier caps, level, IVs, EVs and team size.
[config/pokedex.toml](config/pokedex.toml) holds the search-word thresholds,
the similarity weights and the word ratings. Set `POKELEAGUE_SEASON=season2`
to load `config/seasons/season2.toml`. The tier chips, help examples and
legality text all follow the loaded season.

**How it is built.** `core/pokedex` is plain Python with unit tests: the
parser, filters, similarity, search, descriptions and the search session.
`ui/` is Streamlit. No stock Streamlit widget mixes tags with free text, so
the bar is a small Streamlit v2 component that renders in the page (no
iframe). Python does all the parsing; the JavaScript only draws what Python
sends and reports what the user did. The filter sheet is an `st.dialog`.

Assumptions and cuts:

- **Default forms only.** League teams use default forms, so megas and
  regional forms are not listed.
- **Names are title-cased slugs**, with a short list of exceptions
  (Mr. Mime, Ho-Oh, Type: Null…). The snapshot has no localised names.
- **Typing goes to the server.** Each keystroke is sent after a 150 ms pause,
  so parsing lives in one tested place. This is fine for one user. Under load,
  the vocabulary could move to the browser.
- **Sprites and artwork** load from PokeAPI's sprite repository on GitHub, not
  the API. Without internet the pictures are blank and everything else works.
- **"Add to my team"** only keeps the team in the browser session for now.
- Results show 30 at a time, with a "Show more" button.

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
