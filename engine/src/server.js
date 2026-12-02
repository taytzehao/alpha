/**
 * HTTP API for the battle engine.
 *
 *   GET  /health   -> {status: "ok"}
 *   POST /battle   {p1, p2, seed?, ai?} -> {winner, turns, hp: {p1, p2}, seed, log}
 *   POST /battles  {p1, opponents: [team...], seeds: [...], ai?}
 *                  -> {results: [{opponent, seed, winner, turns, hp: {p1, p2}}]}
 *
 * `ai` is how both sides play: "random" (default) or "strongest". `hp` is each
 * side's average share of HP left. A batch runs every opponent with every seed,
 * at most MAX_BATCH battles. ENGINE_WORKERS=n runs n processes on one port.
 */
const cluster = require('node:cluster');
const http = require('node:http');

const {AI_NAMES, isValidSeed, MAX_SEED, runBattle, runBattles, validateTeam} = require('./battle');

const MAX_BATCH = 500;

function send(response, status, body) {
  response.writeHead(status, {'content-type': 'application/json'});
  response.end(JSON.stringify(body));
}

async function readJson(request) {
  const chunks = [];
  for await (const chunk of request) chunks.push(chunk);
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}

function aiErrors(body) {
  return body.ai === undefined || AI_NAMES.includes(body.ai) ? [] : [`ai must be ${AI_NAMES.map(n => `'${n}'`).join(' or ')}`];
}

function battleErrors(body) {
  const errors = ['p1', 'p2'].flatMap(side => validateTeam(body[side], side));
  if (body.seed !== undefined && !isValidSeed(body.seed)) errors.push(`seed must be an integer from 0 to ${MAX_SEED}`);
  return [...errors, ...aiErrors(body)];
}

function batchErrors(body) {
  const {opponents, seeds} = body;
  const errors = validateTeam(body.p1, 'p1');
  if (!Array.isArray(opponents) || opponents.length === 0) errors.push('opponents must be a non-empty list of teams');
  else opponents.forEach((team, i) => errors.push(...validateTeam(team, `opponents[${i}]`)));
  if (!Array.isArray(seeds) || seeds.length === 0 || !seeds.every(isValidSeed)) {
    errors.push(`seeds must be a non-empty list of integers from 0 to ${MAX_SEED}`);
  }
  errors.push(...aiErrors(body));
  const count = (opponents?.length ?? 0) * (seeds?.length ?? 0);
  if (count > MAX_BATCH) errors.push(`at most ${MAX_BATCH} battles per request (got ${count})`);
  return errors;
}

/** Read a JSON body, check it with `errorsOf`, then answer with `run(body)`. */
async function handle(request, response, errorsOf, run) {
  let body;
  try {
    body = await readJson(request);
  } catch {
    return send(response, 400, {error: 'body must be JSON'});
  }
  if (body === null || typeof body !== 'object') return send(response, 400, {error: 'body must be a JSON object'});
  const errors = errorsOf(body);
  if (errors.length) return send(response, 400, {error: errors.join('; ')});
  send(response, 200, await run(body));
}

const ROUTES = {
  '/battle': [battleErrors, ({p1, p2, seed, ai}) => runBattle({p1, p2, seed, ai})],
  '/battles': [batchErrors, async ({p1, opponents, seeds, ai}) => ({results: await runBattles({p1, opponents, seeds, ai})})],
};

function createServer() {
  return http.createServer((request, response) => {
    if (request.method === 'GET' && request.url === '/health') return send(response, 200, {status: 'ok'});
    const route = request.method === 'POST' && ROUTES[request.url];
    if (route) {
      return handle(request, response, ...route).catch(error => send(response, 500, {error: error.message}));
    }
    send(response, 404, {error: 'not found'});
  });
}

/** Processes to run, from ENGINE_WORKERS (default 1). Battles are CPU-bound, so one per vCPU. */
function workerCount(env) {
  const n = Number.parseInt(env.ENGINE_WORKERS, 10);
  return Number.isInteger(n) && n >= 1 ? n : 1;
}

if (require.main === module) {
  const port = Number(process.env.PORT) || 3000;
  const workers = workerCount(process.env);
  if (workers > 1 && cluster.isPrimary) {
    for (let i = 0; i < workers; i++) cluster.fork();
    cluster.on('exit', (worker, code) => {
      console.error(`engine worker ${worker.process.pid} exited (${code}); starting another`);
      cluster.fork();
    });
    console.log(`battle engine: ${workers} workers on :${port}`);
  } else {
    createServer().listen(port, () => console.log(`battle engine listening on :${port} (pid ${process.pid})`));
  }
}

module.exports = {createServer, MAX_BATCH, workerCount};
