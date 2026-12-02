const assert = require('node:assert/strict');
const {after, before, describe, it} = require('node:test');

const {createServer} = require('../src/server');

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

  const postBattle = body => fetch(`${baseUrl}/battle`, {
    method: 'POST',
    headers: {'content-type': 'application/json'},
    body: typeof body === 'string' ? body : JSON.stringify(body),
  });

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

  it('returns 404 for unknown routes', async () => {
    const response = await fetch(`${baseUrl}/nope`);

    assert.equal(response.status, 404);
  });
});
