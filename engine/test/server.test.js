const assert = require('node:assert/strict');
const {after, before, describe, it} = require('node:test');

const {createServer, workerCount} = require('../src/server');

const set = (species, ability, moves) => ({species, ability, moves, level: 50});

describe('engine HTTP API', () => {
  let server;
  let baseUrl;

  before(async () => {
    server = createServer();
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    baseUrl = `http://127.0.0.1:${server.address().port}`;
  });

  after(() => new Promise(resolve => server.close(resolve)));

  const post = path => body => fetch(`${baseUrl}${path}`, {
    method: 'POST',
    headers: {'content-type': 'application/json'},
    body: typeof body === 'string' ? body : JSON.stringify(body),
  });
  const postBattle = post('/battle');
  const postBattles = post('/battles');
  const garchomp = set('garchomp', 'rough-skin', ['earthquake']);
  const magikarp = set('magikarp', 'swift-swim', ['splash']);

  it('reports health', async () => {
    const response = await fetch(`${baseUrl}/health`);

    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), {status: 'ok'});
  });

  it('runs a battle', async () => {
    const response = await postBattle({
      p1: [set('garchomp', 'rough-skin', ['earthquake'])],
      p2: [set('magikarp', 'swift-swim', ['splash'])],
      seed: 3,
    });

    assert.equal(response.status, 200);
    const result = await response.json();
    assert.equal(result.winner, 'p1');
    assert.equal(result.seed, 3);
    assert.ok(Array.isArray(result.log));
  });

  it('rejects unknown Pokémon with a readable error', async () => {
    const response = await postBattle({
      p1: [set('notamon', 'rough-skin', ['earthquake'])],
      p2: [set('magikarp', 'swift-swim', ['splash'])],
    });

    assert.equal(response.status, 400);
    assert.deepEqual(await response.json(), {error: "p1[0]: unknown species 'notamon'"});
  });

  it('rejects a seed that is not a non-negative integer', async () => {
    const response = await postBattle({
      p1: [set('garchomp', 'rough-skin', ['earthquake'])],
      p2: [set('magikarp', 'swift-swim', ['splash'])],
      seed: 'abc',
    });

    assert.equal(response.status, 400);
    assert.deepEqual(await response.json(), {error: 'seed must be an integer from 0 to 4294967295'});
  });

  it('rejects a body that is not JSON', async () => {
    const response = await postBattle('not json');

    assert.equal(response.status, 400);
    assert.deepEqual(await response.json(), {error: 'body must be JSON'});
  });

  it('runs a battle with the strongest-move AI', async () => {
    const response = await postBattle({p1: [garchomp], p2: [magikarp], seed: 3, ai: 'strongest'});

    assert.equal(response.status, 200);
    assert.equal((await response.json()).winner, 'p1');
  });

  it('runs a batch of battles against every opponent with every seed', async () => {
    const response = await postBattles({p1: [garchomp], opponents: [[magikarp], [magikarp]], seeds: [1, 2, 3]});

    assert.equal(response.status, 200);
    const {results} = await response.json();
    assert.equal(results.length, 6);
    assert.deepEqual(Object.keys(results[0]).sort(), ['hp', 'opponent', 'seed', 'turns', 'winner']);
  });

  it('labels errors in a batch by opponent', async () => {
    const response = await postBattles({
      p1: [garchomp],
      opponents: [[magikarp], [set('notamon', 'swift-swim', ['splash'])]],
      seeds: [1],
    });

    assert.equal(response.status, 400);
    assert.deepEqual(await response.json(), {error: "opponents[1][0]: unknown species 'notamon'"});
  });

  it('caps a batch at 500 battles and checks its seeds and AI', async () => {
    const seeds = Array.from({length: 251}, (_, i) => i);
    const response = await postBattles({p1: [garchomp], opponents: [[magikarp], [magikarp]], seeds, ai: 'clever'});

    assert.equal(response.status, 400);
    assert.deepEqual(await response.json(), {
      error: "ai must be 'random' or 'strongest'; at most 500 battles per request (got 502)",
    });
  });

  it('needs at least one opponent and one seed', async () => {
    const response = await postBattles({p1: [garchomp], opponents: [], seeds: ['x']});

    assert.equal(response.status, 400);
    assert.deepEqual(await response.json(), {
      error: 'opponents must be a non-empty list of teams; seeds must be a non-empty list of integers from 0 to 4294967295',
    });
  });

  it('returns 404 for unknown routes', async () => {
    const response = await fetch(`${baseUrl}/nope`);

    assert.equal(response.status, 404);
  });
});

describe('workerCount', () => {
  it('reads ENGINE_WORKERS and defaults to one process', () => {
    assert.equal(workerCount({ENGINE_WORKERS: '2'}), 2);
    assert.equal(workerCount({}), 1);
    assert.equal(workerCount({ENGINE_WORKERS: 'many'}), 1);
    assert.equal(workerCount({ENGINE_WORKERS: '0'}), 1);
  });
});
