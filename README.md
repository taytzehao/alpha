# PokéLeague

**Demo:** [docs/demo.mov](docs/demo.mov), a 3½-minute screen recording of the app on a phone-sized screen.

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
  returns `{"winner": "p1" | "p2" | null, "turns", "hp", "seed", "log"}`. `log` is
  Showdown's battle protocol, which the Battle page can turn into an explanation.
  `hp` is each side's average share of HP left, so a loss can still be a close
  one. The same teams and seed always replay the same battle.
- **Batches:** `POST /battles` with `{"p1": team, "opponents": [team...],
  "seeds": [...]}` plays `p1` against every opponent with every seed (at most
  500 battles) and returns one compact result per battle, without logs. The
  recommender uses this to score a team against a practice pool.
- **Sets** use Showdown's shape (`species`, `ability`, `moves`, `level`,
  `nature`, `ivs`, `evs`). PokeAPI names (`mr-mime`, `rough-skin`, `u-turn`) work
  as they are. The season's rules set level, IVs, EVs and nature, so the engine
  knows nothing about seasons.
- **Format:** `[Gen 9] Custom Game`, with no legality checks because opponents may
  use any Pokémon. League legality is checked in Python. A battle still going at
  turn 200 is a tie, so two walls can't stall a batch.
- **Player AI:** `"ai": "random"` (default) is Showdown's `RandomPlayerAI`, which
  picks a random move. `"ai": "strongest"` attacks with the move expected to do
  the most damage (power, STAB, type and ability immunities, stats, accuracy)
  and, when its Pokémon faints, sends in the one that hits the foe hardest. We
  don't know how the league's engine plays, so the recommender checks teams
  under both. Neither AI switches by choice, and slot 1 leads.
- **Speed:** about 90 full 6v6 battles per second on one engine process, including
  the HTTP round trip (measured locally in Docker, one request at a time). Battles
  are CPU-bound, so `ENGINE_WORKERS` (2 in compose, one per vCPU) runs that many
  processes on one port. With 500-battle batches, two workers and two requests in
  flight, a laptop runs about 350 battles per second with the random AI and 530
  with the strongest-move AI, whose battles are shorter (12 turns against 19).
  We plan the 2-vCPU review machine at about half that.
- **Memory:** a worker idles at about 160 MB, but left alone it lets garbage
  grow to about 550 MB before collecting. In a 1 GB rehearsal that got a
  worker killed mid-race. The image caps each worker's heap at 256 MB
  (`NODE_OPTIONS`), and the engine then peaked at about 720 MB under level-100
  battles. If a worker still dies, the cluster starts another and the
  recommender resends the request once.

Assumption: Pokémon data shown to users and used for legality comes from
PokeAPI. Battle mechanics, meaning move effects and damage, come from
Showdown's own data.

## Team recommender (optimisation)

"AI: build the strongest team" in the builder, and the command-line builder
behind `season1-team.json`, run the same pipeline against one shared deadline:

| Phase | What happens | Season 1, 100 s on 2 cores: done at |
|---|---|---|
| Sets and matchup table | One set per allowed Pokémon (best own ability, then the damaging moves that most raise coverage of the practice pool's types). A numpy model then scores every set 1-v-1 against every practice-pool member. | 0.9 s: 895 sets |
| Greedy team | Adds the member that raises the team score most, while the tier caps allow it. Legal from the first second. | 1.6 s |
| Shortlist | OR-Tools CP-SAT maximises the same score exactly, with team size and every tier cap as constraints, then re-solves with "share at most size − 2 members" (4 of 6) to get 16 different strong teams. | 9.9 s: 16 teams |
| Race | The battle engine plays the shortlist against the practice pool by successive halving. All teams in a round meet the same opponents and seeds under both AIs, and the better half goes through. | 89.0 s: 21,748 battles in 4 rounds at 253/s |
| Lead | A short race between the winner's six possible leads. | 99.0 s |

**The team score** counts, for each threat, how many members counter it (win
the 1-v-1 at least 60% of the time), at most two, weighted by how often the
threat appears. Half of the members' average win chance is added so all-round
strength breaks ties. Two answers to a threat beat one because the first may
already have fainted; a third adds nothing.

**The 1-v-1 model** uses the mainline damage formula at the season's level,
IVs and EVs. It includes STAB, type effectiveness, the average roll and crit,
accuracy, multi-hit moves, and a few abilities (Huge Power, Adaptability,
Technician, Intimidate, Multiscale, Thick Fat, Levitate and other immunities,
Truant). From those it estimates turns to KO each way and gives half a turn to
whoever moves first (speed or priority). It blends each side's best and average
move, because we don't know how the league's engine chooses. It ignores status
moves, stat changes, items, weather and switching, which is why the battle
simulator has the last word.

**Ranking in the race:** win rate first. Win rates within noise of each other
(1/√battles) count as tied, and ties go to the larger average HP margin, so a
team that loses narrowly ranks above one that is wiped out.

**Why this approach.** The search space is about 900 Pokémon choose 6 under
caps. The cheap model can score all of it, but only the simulator knows what
actually wins. So the model and the exact solver narrow the field to 16
different teams in seconds, and the simulator spends the remaining time
choosing among them. Every phase leaves a legal team behind (greedy, then
solver, then race). If the engine is down or fails mid-race, the latest team
stands. Rules are data: bans filter the candidates, tier caps and team size
become solver constraints, and level, IVs, EVs and the move limit feed the sets
and the damage model. A new season needs a JSON file, not code.

**The practice pool.** The league's opponent pool is secret but described as
"evolved, competitive Pokémon". `data/practice_pool.json` stands in for it:
200 seeded teams of six fully evolved Pokémon with BST 470+, legendaries
included because opponents ignore the rules. A quarter of the teams are held
out and never seen by the recommender, so the win rate against them is an
honest estimate for our pool. Its distance from the league's pool is the
biggest uncertainty we can't measure. In a season of smaller teams, each
practice team fields its first members up to the season's team size.

**Evidence.**

*Two-minute rehearsal.* Each ruleset ran with the app and the engine pinned
to the same 2 CPU cores, the engine limited to 1 GB, and a 100 s budget
(`--rules config/seasons/examples/<name>.json --budget 100`):

| Ruleset | Wall time | Battles | Win rate in the race | Team |
|---|---|---|---|---|
| Season 1 | 99.96 s | 21,748 at 253/s | 61% | Ursaluna, Garchomp, Staraptor, Escavalier, Azumarill, Clodsire |
| `level-100-open` | 99.20 s | 20,890 at 227/s | 91% | Garchomp, Lugia, Gouging Fire, Salamence, Flutter Mane, Landorus |
| `tight-caps-banned-moves` | 101.82 s | 21,938 at 251/s | 42% | Ursaluna, Staraptor, Escavalier, Granbull, Diggersby, Rotom |
| `little-trio` | 99.91 s | 47,852 at 524/s | 64% | Garchomp, Medicham, Granbull |

Peak memory was about 740 MB for the engine and 200 MB for the app. Wall
time includes starting the container. The lead race can finish a request or
two past the budget, so a 100 s budget ends by about 102 s, well inside the
brief's 2 minutes.

*Does the cheap model rank teams like the simulator?* We played 12 random
legal Season 1 teams, the greedy team, and the 16 shortlisted teams against
every held-out practice team, 10 seeds under each AI:

- Random legal teams win about 1% (the best 9%). Every shortlisted team wins
  50–62%. Across all of them, model score and held-out win rate have a
  Spearman rank correlation of 0.82.
- Inside the shortlist, where model scores differ by under 2%, the
  correlation is 0.13. The model finds the right neighbourhood but can't
  pick within it. The solver's own top team wins 52%; the race's pick in the
  rehearsal above wins 61.5%, second best of the 17.
- The two AIs disagree about which shortlisted teams are best (rank
  correlation −0.26 between them), which is why the race plays under both.

*Season 1 submission.* `season1-team.json` came from a 30-minute budget
(`--budget 1800 --estimate`). The race had its winner after 759 s and
298,200 battles, and the lead race ended at 1,241 s, so the run stopped early.
It picked the same team as the 100 s rehearsal: Garchomp (lead), Ursaluna,
Staraptor, Escavalier, Azumarill and Clodsire. Against the 50 held-out
practice teams it never saw, 10 seeds under each AI:

| AI | Win rate | 95% range (over opponents) |
|---|---|---|
| Random moves | 63% | 57–68% |
| Strongest move | 60% | 50–71% |
| Both | **62%** | **54–69%** |

That is our expected win rate against a pool like the practice pool. The
league's pool and AI are unknown, so treat it as an estimate, not a promise.
`season1-team-report.json` holds the run's phase timings and these figures.

**What didn't work, and what changed.**

- Reading the foe from the AI's own protocol stream: a request can arrive
  before the log lines for its turn, so the strongest-move AI reads the live
  `Battle` object instead.
- Building sets in pure Python took 8 s for Season 1. With numpy it takes 0.4 s.
- Slaking topped the first matchup table, because Truant wasn't modelled. It is now.
- With a short budget, the solver sometimes found no team in its time slice. It
  now starts from the greedy team as a hint, and the first solve gets half the
  time.

**Assumptions and limits.** Sets have no items and no status moves. Moves come
from the Pokémon's learnset in any game, so a set may use a move that the
latest games dropped (for example Magnet Bomb); a league engine that checks
Gen 9 learnsets would reject it. Opponents are default forms. The battle AIs
never switch by choice.

**Running it.**

```bash
# Season 1 submission, plus a held-out win-rate estimate (engine running)
docker compose up -d engine
ENGINE_URL=http://localhost:3000 .venv/bin/python -m core.pokeleague.recommend --rules season1 --budget 1800 --estimate

# An unseen ruleset, within the brief's 2 minutes (season2.json in the current folder;
# the team file and its run report are written next to it)
docker compose run --rm -v "$PWD":/work app python -m core.pokeleague.recommend --rules /work/season2.json --budget 100 --out /work/season2-team.json
```

The builder's AI button uses a 30-second budget (`POKELEAGUE_AI_BUDGET`) and
remembers its answer per ruleset. `config/seasons/examples/` holds three
rulesets to rehearse with: level 100 with full EVs; tight caps with the usual
favourites and their moves banned; and a team of three with two moves each.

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
[config/seasons/season1.json](config/seasons/season1.json) holds the banned
categories, Pokémon and moves, the BST tier caps, level, IVs, EVs, team size
and moves per Pokémon, in the same JSON shape the new-league form produces.
[config/pokedex.toml](config/pokedex.toml) holds the search-word thresholds,
the similarity weights and the word ratings. Set `POKELEAGUE_SEASON=season2`
to load `config/seasons/season2.json`. The tier chips, help examples and
legality text all follow the loaded season. PokeAPI has no paradox or Ultra
Beast flag, so those bans match their signature abilities (Protosynthesis or
Quark Drive; Beast Boost), which picks out exactly 20 and 11 Pokémon.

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
