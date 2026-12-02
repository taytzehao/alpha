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

## Architecture and production plan

The take-home runs as two containers on one machine. This section is how we
would run PokéLeague for launch day: about 20,000 trainers in the first hour,
many of them running battles at once, a two-person ops team and a tight
budget. None of it is built yet, and the AI features are mocked in the UI.
The reasoning, the numbers and their sources are in
[docs/production.md](docs/production.md).

How this reads the brief:

- **The league runs the ladder.** Submissions, scoring and the season ladder
  happen in the league's own engine. That is why the brief asks for an
  exported `season1-team.json`. This app is the trainer's preparation tool:
  find Pokémon, build teams, test them, export one. There are no accounts and
  no multiplayer.
- **Opponents are the trainer's own teams.** A trainer pits two of their
  teams against each other.

### The phone does the work

Anything that needs no model API key and little CPU runs on the phone. The
backend only does AI work and the team recommender, and it keeps no user data.

| On the phone | On the backend |
|---|---|
| Pokédex search, filters and Pokémon pages | AI search: free text in, search tags out |
| Team building, legality checks, custom leagues | AI autobattles: a model picks the trainer's moves |
| Fast autobattles: Showdown runs on the phone | Lessons summaries written by a model |
| All data: Pokédex snapshot, teams, leagues, results | Team recommender: up to 2 minutes on 2 vCPU |

Fast battles run on the phone, so last season's failure (everyone simulating
at once) cannot take the backend down.

```mermaid
flowchart LR
  subgraph phone["Phone (Expo app)"]
    db[("SQLite: Pokédex, teams,<br/>leagues, results")]
    sim["Showdown: fast battles"]
  end
  cdn["CDN: Pokédex snapshot, manifest,<br/>Season 1 recommendation"]
  api["API servers<br/>(Cloud Run)"]
  redis[("Redis:<br/>job events, quotas")]
  temporal["Temporal Cloud"]
  aiw["AI battle workers<br/>(Showdown inside)"]
  rec["Recommender workers"]
  llm["DeepSeek Flash<br/>(fallback GLM-5.3-Flash)"]
  push["Expo push"]

  phone -->|data updates| cdn
  phone -->|AI search, jobs, live events| api
  api --> redis
  api -->|start jobs| temporal
  api -->|AI search| llm
  temporal --> aiw
  temporal --> rec
  aiw --> llm
  aiw -->|turn events| redis
  aiw -->|job done| push
  push --> phone
```

What changes from the take-home:

| Take-home | Launch |
|---|---|
| Streamlit keeps a server session per user and sends each keystroke to the server | An Expo (React Native) app. Search, filters and legality run on the phone |
| Python is the only implementation | Python stays the backend's source of truth. Filters, the search parser and legality are ported to TypeScript, and both pass the same JSON test cases |
| The battle engine is an HTTP service | Showdown runs on the phone for fast mode and inside the workers for AI mode, at the same pinned version |
| AI features are mocked | AI search, AI autobattles and lessons summaries run on the backend |

### Two battle modes

| | Fast mode | AI mode |
|---|---|---|
| For | Everyone, the default | Advanced users, opt-in |
| Moves picked by | A rule-based player | A model, for the trainer's side. The opponent uses the rule-based player |
| Fights | 200 (50 in Low Power Mode) | 3 |
| Runs | On the phone: free, offline, about 10 seconds | On the backend, as a Temporal workflow |
| Limit | None | 3 runs per install per day |
| You get | A win rate, plus an AI explanation on tap | Each turn's reasoning as it happens, then a lessons summary |

The app tells trainers that fast battles run on their phone and use some
battery.

### Launch-day plan

- **The limit is the model provider, not our servers.** 4,000 AI autobattles
  in the first hour is about 100 model calls a second. DeepSeek Flash, the
  main model, publishes a limit of 2,500 requests at once. GLM-5.3-Flash is
  the fallback.
- **Before launch:** the Season 1 recommendation is computed and put on the
  CDN, common AI searches are cached, provider limits are raised and checked
  with a small paid run, and a load test hits staging at 4× expected traffic
  with a fake model.
- **Under load, features step down on their own**, in this order: AI
  autobattles queue and show an ETA, AI mode drops to 1 fight, AI mode pauses
  and offers fast mode, AI search falls back to the built-in parser, and
  custom-rule recommendations queue. Each step is a remote-config switch, so
  no app release is needed.
- **No accounts.** Each install proves it is a real app with App Attest or
  Play Integrity and gets daily quotas. A global daily spend cap turns AI
  features off when it is reached.
- **Live updates.** A job streams its progress over server-sent events, sends
  a push notification when it is done, and can be fetched with
  `GET /jobs/{id}` when the app reopens.

### How data stays fresh

- The Pokédex snapshot ships inside the app, so the first launch works
  offline.
- A manifest on the CDN names the current data version and its hash. The app
  downloads a new snapshot (1.9 MB gzipped) when the version changes, and
  keeps the old one if the new one fails its checks.
- A scheduled job (monthly, or when a new game ships) runs
  `data.fetch_pokeapi` against its cache, checks the result and publishes it.
  Phones never call PokeAPI.
- The recommender workers get the same snapshot in their container image.
  Each request names its data version, and the backend accepts the last two.

### What fails first and how we'd know

| # | What fails | How we'd know | What happens on its own | What a person does |
|---|---|---|---|---|
| 1 | The model provider throttles or slows down | AI queue wait over 5 minutes for the slowest 5% of jobs, or over 10% of model calls failing for 5 minutes | The step-down order above, and a switch to GLM | Ask the provider for a higher limit |
| 2 | The daily spend cap is reached | Spend per hour, counted from our own token logs. Alerts at 50%, 80% and 100% | AI features use their fallbacks at 100% | Decide whether to raise the cap |
| 3 | The recommender queue backs up (custom rules only) | Queue wait over 10 minutes | Trainers see an ETA. Season 1 comes from the CDN | Add recommender workers by hand |
| 4 | A bad Pokémon data release | Crash-free sessions drop in Sentry after a manifest change | Phones keep the old snapshot if the new one fails its checksum | Point the manifest back to the old version |
| 5 | A bad app update | Crash-free sessions below 99.5% | — | Roll back with EAS Update |
| 6 | Push notifications stop (expired Apple key or Android credentials) | Errors on push delivery receipts | Results still load when the app opens | Renew the credentials |
| 7 | Redis or Temporal Cloud goes down | Health checks and the vendor status page | AI features stop taking new jobs, so nothing is spent untracked. AI search falls back to the parser | Wait for the vendor |

### Rough monthly cost

For 4,000 trainers a day after launch, with 20% of them using AI mode about
twice a day. Prices were checked on 3 December 2026.

| Item | Per month |
|---|---|
| Model calls (DeepSeek Flash): AI autobattles, explanations, AI search | $1,560–2,580 |
| Cloud Run: API, AI battle workers, recommender workers | ~$345 |
| Expo: builds and live updates | $199 |
| Temporal Cloud | ~$60 |
| Memorystore (Redis) | ~$47 |
| Sentry, app stores, storage, CDN, logging | ~$57 |
| **Total** | **about $2,300–3,300** |

Model calls are 70–80% of the bill, so the AI quota is the control: 1 AI run
a day instead of 3 saves about $700–1,100 a month. Launch day adds about
$200 of model calls. Salaries are not included.

### Questions for Mina

- Should the app run the season ladder itself, or does the league's engine
  keep doing it?
- What is the monthly budget ceiling? The AI quota keeps cost under it.
- Should AI mode have a paid tier?
