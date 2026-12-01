/**
 * HTTP API for the battle engine.
 *
 *   GET  /health  -> {status: "ok"}
 *   POST /battle  {p1: [set...], p2: [set...], seed?} -> {winner, turns, seed, log}
 */
const http = require('node:http');

const {isValidSeed, MAX_SEED, runBattle, validateTeam} = require('./battle');

function send(response, status, body) {
  response.writeHead(status, {'content-type': 'application/json'});
  response.end(JSON.stringify(body));
}

async function readJson(request) {
  const chunks = [];
  for await (const chunk of request) chunks.push(chunk);
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}

function battleErrors(body) {
  if (body === null || typeof body !== 'object') return ['body must be a JSON object'];
  const errors = ['p1', 'p2'].flatMap(side => validateTeam(body[side], side));
  if (body.seed !== undefined && !isValidSeed(body.seed)) errors.push(`seed must be an integer from 0 to ${MAX_SEED}`);
  return errors;
}

async function handleBattle(request, response) {
  let body;
  try {
    body = await readJson(request);
  } catch {
    return send(response, 400, {error: 'body must be JSON'});
  }
  const errors = battleErrors(body);
  if (errors.length) return send(response, 400, {error: errors.join('; ')});

  send(response, 200, await runBattle({p1: body.p1, p2: body.p2, seed: body.seed}));
}

function createServer() {
  return http.createServer((request, response) => {
    if (request.method === 'GET' && request.url === '/health') return send(response, 200, {status: 'ok'});
    if (request.method === 'POST' && request.url === '/battle') {
      return handleBattle(request, response).catch(error => send(response, 500, {error: error.message}));
    }
    send(response, 404, {error: 'not found'});
  });
}

if (require.main === module) {
  const port = Number(process.env.PORT) || 3000;
  createServer().listen(port, () => console.log(`battle engine listening on :${port}`));
}

module.exports = {createServer};
