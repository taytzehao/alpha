# Production plan: the detail

The README has the summary. This file has the reasoning, the numbers and the
sources behind it. Nothing here is built yet. Prices were checked on the
providers' own pages on 3 December 2026.

## Principles

- **The phone does everything that needs no model API key and little CPU.**
  The Pokédex, team building, custom leagues and fast battles never reach the
  backend.
- **The backend keeps no user data.** There are no accounts, no database to
  back up or migrate, and no data-deletion requests. Job results are deleted
  after 7 days.
- **Managed services only, and at most six vendors.** Two people cannot also
  run Kubernetes, databases or their own Temporal cluster. Each vendor is a
  bill, a login, a status page and something to watch.
- **Automation handles the night.** Fallbacks and the spend cap act on their
  own. A person is paged only for breakage that users can see and automation
  cannot fix.

## Vendors

| What it's for | Choice | Why |
|---|---|---|
| App builds, live code updates, push | Expo (EAS Build, EAS Update, push service) | JavaScript fixes ship through EAS Update without App Store review |
| API servers and load balancer | Cloud Run service, instance-based billing, 2 instances always on | Scales with requests, load balancer included, supports server-sent events |
| AI battle workers | Cloud Run worker pool, 3 instances (1 vCPU, 2 GiB) | These workers mostly wait on model calls. One Node process runs hundreds of fights at once, so the provider's limit sets throughput, not CPU |
| Recommender workers | Cloud Run worker pool, 2 instances (2 vCPU, 4 GiB) | CPU-heavy, one job per instance |
| Job events, quotas, spend tally | Memorystore for Redis, Standard tier, 1 GiB | Same Google Cloud project, with automatic failover |
| Data files | Cloud Storage and Cloud CDN | Snapshot, manifest, Season 1 recommendation |
| Workflow engine | Temporal Cloud, pay-as-you-go | Durable retries for multi-step AI jobs |
| Models | DeepSeek (main) and Z.ai (fallback), called directly | Both accept OpenAI-style requests, so no gateway vendor is needed |
| Logs, metrics, traces, alerts | Google Cloud's built-in tools, plus Temporal Cloud's dashboard | No extra vendor |
| App crash reports | Sentry | Google Cloud does not see crashes inside the app |

That is six vendors: Expo, Google Cloud, Temporal Cloud, DeepSeek, Z.ai and
Sentry.

Cloud Run worker pools do not scale on their own; you set the number of
instances. That is fine for the AI battle workers, whose throughput is capped
by the model provider anyway. For the recommender, ops raise the instance
count by hand before launch day.

## How each job runs

### AI search

1. The phone sends the free text.
2. The API checks the install's rate limit, then the answer cache, keyed by
   the normalised query.
3. On a miss, it makes one model call. The model returns structured JSON: a
   list of tags from the search vocabulary the app already has.
4. The phone runs those tags against its own SQLite.

If the model is slow or down, the phone uses the built-in parser instead.
There is no Temporal here: it is one call, safe to repeat, and the trainer is
waiting for it.

### AI autobattle

1. `POST /jobs`. The API checks the install's quota, starts a Temporal
   workflow and returns a `job_id`.
2. The workflow runs one activity per fight (3, in parallel), then one
   activity that writes the lessons summary.
3. Each fight activity runs Showdown inside the worker. The workers are
   written in TypeScript, so Showdown needs no HTTP hop. Each turn makes one
   model call with a timeout and retries. After 3 failures, the rule-based
   move is used for that turn and marked in the log, so every fight finishes.
   Each turn's event goes to the job's Redis Stream.
4. The activity heartbeats the seed and the list of choices so far. If a
   worker dies, Temporal retries the activity, which replays those choices
   and carries on without repeating any model calls. A Showdown fight is
   fully determined by its seed and choices, and replaying one takes
   milliseconds.
5. The result is kept for 7 days, and a push notification goes out.

Temporal bills heartbeats as actions. The SDK sends at most about one per
heartbeat timeout, so one AI autobattle costs about 20 actions.

### Recommender

- **Season 1:** computed once when the ruleset is published and served from
  the CDN, so "just tell me the best team" costs nothing on launch day.
- **Custom rules:** `POST /jobs` starts a workflow with one activity on the
  recommender queue. It heartbeats, runs for up to 2 minutes on 2 vCPU, and
  each worker instance takes one job at a time.

### Live updates

1. The phone opens `GET /jobs/{id}/events`, a server-sent event stream. Any
   API server can serve it, because the events live in Redis. After a dropped
   connection, the phone resumes with `Last-Event-ID`.
2. iOS and Android close the connection when the app goes to the background,
   so a push notification announces the result.
3. `GET /jobs/{id}` returns the final state. The stream is a convenience,
   never the source of truth.

WebSockets would only be needed if live two-way play were added.

## Fast mode on the phone

- Showdown is written in JavaScript, and React Native runs JavaScript. A
  one-day spike comes first, to confirm Showdown runs inside React Native.
  If it does not, fast mode runs on the backend workers instead.
- The phone and the backend pin the same Showdown version.
- A 200-fight run takes about 2 seconds on one server core. On a phone we
  expect 5 to 10 seconds; the spike will measure it.
- What the trainer sees:
  - The first time, a one-screen notice: fast battles run on your phone,
    are free and work offline, and take about 10 seconds and some battery.
  - While it runs: "Simulating on this phone · 120/200", with a Cancel
    button. In the background, the run pauses and resumes when the app
    reopens.
  - In Low Power Mode: 50 fights instead of 200, and the result says so.
  - The result says "200 battles, simulated on this phone".
- There is no server option for fast mode. That is what keeps battle load off
  the backend on launch day.

## AI models

### Prices

Per million tokens, from each provider's pricing page.

| Model | Input | Cached input | Output | Published rate limit |
|---|---|---|---|---|
| `deepseek-flash` (V4.1 Flash) | $0.30 (off-peak $0.15) | $0.006 (off-peak $0.003) | $1.20 (off-peak $0.60) | 2,500 requests at once |
| `deepseek-v4-pro` | $1.32 (off-peak $0.66) | $0.044 (off-peak $0.022) | $3.96 (off-peak $1.98) | 500 requests at once |
| GLM-5.3-Flash | $0.15 | $0.03 | $0.50 | Not published; shown only after sign-up |
| GLM-5.3-FlashX | $0.37 | $0.075 | $1.25 | Not published |
| GLM-5.4 | $1.40 | $0.26 | $4.40 | Not published |
| GLM-4.7-Flash | Free | Free | Free | Not published |
| `kimi-k3.1-pro` | $2.00 | $0.20 | $10.00 | Highest tier: 100 at once, 300 a minute, 5M tokens a minute |

DeepSeek's peak hours are 01:00–04:00 and 06:00–10:00 UTC on weekdays. All
other hours are half price. Kimi's batch API costs 60% of the standard
price. Kimi's K2 models retire at the end of December 2026.

### Cost of one AI autobattle

One AI autobattle is 3 fights of about 30 turns with the model on the
trainer's side: 90 decisions. Each decision is about 1,500 tokens that repeat
every turn (cached), 500 new input tokens and 300 output tokens: a chosen
move and a short reason, with no long thinking. Long thinking would make
output 3 to 10 times more expensive.

| Model | One AI autobattle | First launch hour (4,000 runs) |
|---|---|---|
| `deepseek-flash`, peak | ~$0.047 | ~$190 |
| `deepseek-flash`, off-peak | ~$0.023 | ~$95 |
| GLM-5.3-Flash | ~$0.024 | ~$97 |
| GLM-5.3-FlashX | ~$0.061 | ~$240 |
| `deepseek-v4-pro`, peak | ~$0.17 | ~$690 |
| GLM-5.4 | ~$0.22 | ~$870 |
| `kimi-k3.1-pro` | ~$0.39 | ~$1,550 |

At this size, cost is not the problem with the cheap models. Rate limits
are. 4,000 runs in the first hour is about 100 model calls a second, or
about 200 requests in flight at once.

- Kimi's highest tier allows 300 requests a minute, about 5% of what launch
  needs. Kimi is out unless Moonshot grants a custom limit.
- DeepSeek Flash publishes 2,500 requests at once, which leaves room.
- GLM's limit is unknown until sign-up, and an
  [open issue on Z.ai's GitHub](https://github.com/zai-org/GLM-5/issues/83)
  reports two days of heavy rate limiting on GLM-5.2.

### Choice

- **Main:** `deepseek-flash`. It is among the cheapest, and the only one with
  a published high limit.
- **Fallback:** GLM-5.3-Flash, called through the same code.
- **Development and staging:** GLM-4.7-Flash, which is free.
- **Bulk lessons summaries** run in DeepSeek's off-peak hours, at half price.
- The model returns structured JSON with the index of its chosen move, so
  replies never need parsing guesswork.

Before launch, a comparison test scores each candidate on: win rate against
the rule-based player, how often its chosen move is legal, cost per fight,
time per turn for the slowest 5% of turns, and the rate limit the provider
grants. DeepSeek V4 Pro and Kimi K3.1 Pro take part only to show whether a
model costing 4 to 8 times more wins clearly more often.

## Abuse and quotas

- No accounts. The app creates an install ID on first launch and proves it is
  a real install with App Attest (iOS) or Play Integrity (Android).
- The API applies a rate limit and daily quotas per install: 3 AI autobattles
  a day, plus rate limits on AI search and explanations.
- A global daily spend cap is counted from our own token logs, because
  provider dashboards lag. Alerts fire at 50%, 80% and 100%. At 100%, AI
  features use their fallbacks.
- If Redis is down, AI features stop taking new jobs, so nothing is spent
  without being counted.

## Step-down order under load

Each step is a remote-config switch that ops can flip by hand, plus a
trigger that flips it automatically. The thresholds are starting values to
tune after the load test.

| Step | What happens | Automatic trigger |
|---|---|---|
| 1 | AI autobattles queue and show an ETA | The concurrency cap, set from the provider's limit, is reached |
| 2 | AI mode drops to 1 fight | AI queue wait over 5 minutes for the slowest 5% of jobs |
| 3 | AI mode pauses, with a banner offering fast mode | AI queue wait over 15 minutes, or over 10% of model calls failing after the fallback |
| 4 | AI search falls back to the built-in parser | AI search slower than 3 seconds for the slowest 5%, or model calls failing |
| 5 | Custom-rule recommendations queue and show an ETA | All recommender workers busy |

The Pokédex, team building and fast mode are never affected, because they
run on the phone.

## Keeping data fresh

- The Pokédex snapshot (6.7 MB, 1.9 MB gzipped) ships inside the app, so the
  first launch works offline.
- A manifest on the CDN names the current data version and its hash. The app
  checks it at launch and downloads a new snapshot when the version changes.
  If the new file fails its checksum or does not open, the app keeps the old
  one.
- A scheduled job (monthly, or by hand when a new game ships) runs
  `data.fetch_pokeapi` against its cache. Only new responses are fetched, so
  PokeAPI sees a handful of requests. It runs the existing checks, then
  publishes the new version.
- The recommender needs the whole Pokédex, so the worker image is built with
  the same snapshot file. There is still no backend database. Each request
  names the phone's data version, and the backend accepts the last two
  versions and asks older apps to update.

## Ops with two people

- Both people are on call for launch week. After that, one is on call each
  week and the other is backup.
- Page only for breakage users can see that the step-down order cannot
  absorb, such as all AI search failing or push notifications not sending.
  Everything else is a ticket for the next morning.
- Deploys only through CI. Infrastructure is defined in code. Every alert
  has a runbook, so either person can handle anything.
- Support contacts with DeepSeek, Z.ai and Temporal are set up before launch.
- Expiry dates for the Apple push key, Android credentials and API keys go in
  a shared calendar.
- Because the backend keeps no user data, there are no backups, migrations or
  data-deletion requests to handle.

## Launch checklist

- [ ] The app is in both stores well before launch, since review takes days.
- [ ] Load test against staging: a fake model that answers in about
      2 seconds, at 4× expected traffic. Check the queue, every step-down
      switch, the event stream and push notifications.
- [ ] A small paid run against the real provider confirms the limit it
      granted, in writing.
- [ ] The Temporal namespace's actions-per-second limit is checked.
- [ ] The Season 1 recommendation is on the CDN, and common AI searches are
      cached.
- [ ] Recommender workers are raised for launch day (about 6).
- [ ] The spend cap and its alerts are set, and every switch has been tested.
- [ ] Both ops people are on call, and the runbooks are reviewed.

## When to self-host

Pay-as-you-go services are right while the team is small. Some stop paying
off at scale. Try the cheaper fixes first.

| Service | What to watch | Cheaper fixes first | Self-host when | Self-hosted option |
|---|---|---|---|---|
| AI models | Monthly model bill | Fewer calls, the smallest model that passes the comparison test, prompt caching, off-peak and batch pricing, cached answers | The bill stays above 3× the cost of a dedicated GPU setup that passes the same quality checks, for 3 months in a row | The same model on rented GPUs, if its weights are published |
| Observability | Its share of the infrastructure bill | Sample traces, keep logs for less time, drop debug logs before they are shipped | It costs more than 15% of the total infrastructure bill | A Grafana stack on object storage |

Either move also has to pass a money check: 12 months of savings must be
more than twice the cost of migrating and running it, the company must have
more than 12 months of runway, and it must not land near a launch.

## Monthly cost

### Assumptions

- 4,000 trainers a day after launch. 20% use AI mode about twice a day: 1,600
  AI autobattles a day, 48,000 a month.
- 10 AI searches per trainer per day, half answered from cache: 20,000 model
  calls a day, 600,000 a month.
- 1 AI explanation of a fast run per trainer per day, on tap: 120,000 a
  month.
- 400 custom-rule recommendations a day.
- Token sizes per call:
  - AI autobattle decision: 1,500 cached + 500 new input, 300 output.
  - Lessons summary: 4,000 input, 400 output.
  - Explanation: 2,000 input, 400 output.
  - AI search: 1,200 cached + 300 new input, 100 output.
- The low end spreads use evenly over the week, so about 21% falls in
  DeepSeek's peak hours (35 of 168). The high end prices everything at peak.

### Breakdown

| Item | Basis | Per month |
|---|---|---|
| Model calls: AI autobattles | 48,000 runs, including the lessons summary | $1,400–2,320 |
| Model calls: explanations | 120,000 | $80–130 |
| Model calls: AI search | 600,000 | $80–130 |
| Cloud Run: API | 2 instances (1 vCPU, 1 GiB), always on, instance-based billing | ~$100 |
| Cloud Run: AI battle workers | Worker pool, 3 × (1 vCPU, 2 GiB) | ~$105 |
| Cloud Run: recommender workers | Worker pool, 2 × (2 vCPU, 4 GiB) | ~$140 |
| Memorystore | Standard tier, 1 GiB, $0.064 per GiB-hour | ~$47 |
| Temporal Cloud | About 1M actions at $50 per million, plus 10% for support | ~$60 |
| Expo | Production plan: includes 50,000 monthly users for live updates | $199 |
| Sentry | Team plan | $29 |
| App stores | Apple $99 a year, Google $25 once | ~$8 |
| Storage, CDN, logging | Snapshot downloads, and logs kept within the 50 GiB free allowance | under $20 (estimate) |
| **Total** | | **about $2,300–3,300** |

Model calls are 70–80% of the bill. The AI quota is the control: 1 AI run a
day instead of 3 halves the AI autobattle line and saves about $700–1,100 a
month.

Launch day adds about $200 of model calls in the first hour and about $15 for
the extra instances. New Temporal Cloud accounts get $150 of credit for 90
days. Salaries are not included.

## Sources

Checked on 3 December 2026.

- [DeepSeek API pricing](https://api-docs.deepseek.com/quick_start/pricing)
- [Kimi model pricing](https://platform.kimi.ai/docs/pricing/chat) and
  [Kimi rate limits](https://platform.kimi.ai/docs/pricing/limits)
- [Z.ai pricing](https://docs.z.ai/guides/overview/pricing) and
  [Z.ai usage policy](https://docs.z.ai/devpack/usage-policy)
- [GLM-5 issue #83: rate limiting](https://github.com/zai-org/GLM-5/issues/83)
- [Temporal Cloud pricing](https://temporal.io/pricing),
  [pricing docs](https://docs.temporal.io/cloud/pricing) and
  [what counts as an action](https://docs.temporal.io/cloud/actions)
- [Cloud Run pricing](https://cloud.google.com/run/pricing) and
  [worker pools](https://docs.cloud.google.com/run/docs/deploy-worker-pools)
- [Memorystore for Redis pricing](https://cloud.google.com/memorystore/docs/redis/pricing)
- [Google Cloud Observability pricing](https://cloud.google.com/products/observability/pricing)
- [Expo pricing](https://expo.dev/pricing)
- [Sentry pricing](https://sentry.io/pricing/)
