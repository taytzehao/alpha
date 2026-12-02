const assert = require('node:assert/strict');
const {describe, it} = require('node:test');

const {runBattle, runBattles, summarise, validateTeam} = require('../src/battle');

// Season 1 stat rules: level 50, IVs 31, EVs 0, neutral nature.
const set = (species, ability, moves) => ({
  species,
  ability,
  moves,
  level: 50,
  nature: 'serious',
  ivs: {hp: 31, atk: 31, def: 31, spa: 31, spd: 31, spe: 31},
  evs: {hp: 0, atk: 0, def: 0, spa: 0, spd: 0, spe: 0},
});

const garchomp = set('garchomp', 'rough-skin', ['earthquake', 'outrage', 'fire-fang', 'stone-edge']);
const magikarp = set('magikarp', 'swift-swim', ['splash']);

describe('runBattle', () => {
  it('lets the stronger team win', async () => {
    const result = await runBattle({p1: [garchomp], p2: [magikarp], seed: 1});

    assert.equal(result.winner, 'p1');
    assert.ok(result.turns >= 1);
  });

  it('replays the same battle for the same seed', async () => {
    const first = await runBattle({p1: [garchomp], p2: [magikarp], seed: 7});
    const second = await runBattle({p1: [garchomp], p2: [magikarp], seed: 7});

    assert.deepEqual(first, second);
  });

  it('picks a seed when none is given and reports it', async () => {
    const result = await runBattle({p1: [garchomp], p2: [magikarp]});

    assert.ok(Number.isInteger(result.seed));
  });

  it('builds each Pokémon from its set', async () => {
    const {log} = await runBattle({p1: [garchomp], p2: [magikarp], seed: 1});

    // Garchomp's HP at level 50 with 31 IVs and 0 EVs is 183.
    assert.ok(log.some(line => /^\|switch\|p1a: Garchomp\|Garchomp, L50.*\|183\/183$/.test(line)), log.join('\n'));
  });

  it('reports the share of HP each side has left', async () => {
    const {hp} = await runBattle({p1: [garchomp], p2: [magikarp], seed: 1});

    assert.equal(hp.p2, 0);
    assert.ok(hp.p1 > 0 && hp.p1 <= 1);
  });

  it('calls a battle that reaches the turn cap a tie', async () => {
    const result = await runBattle({p1: [magikarp], p2: [magikarp], seed: 1, maxTurns: 5});

    assert.equal(result.winner, null);
    assert.equal(result.turns, 5);
  });
});

describe('runBattles', () => {
  it('battles the team against every opponent with every seed, without logs', async () => {
    const gyarados = set('gyarados', 'intimidate', ['waterfall']);

    const results = await runBattles({p1: [garchomp], opponents: [[magikarp], [gyarados]], seeds: [1, 2]});

    assert.deepEqual(results.map(r => [r.opponent, r.seed]), [[0, 1], [0, 2], [1, 1], [1, 2]]);
    assert.ok(results.every(r => 'winner' in r && 'turns' in r && 'hp' in r && !('log' in r)));
    assert.equal(results[0].winner, 'p1');
  });
});

describe('summarise', () => {
  it('reads the winner and turn count from the protocol log', () => {
    const {winner, turns} = summarise(['|turn|1', '|turn|2', '|win|p2'], {p1: 1, p2: 1});

    assert.deepEqual({winner, turns}, {winner: 'p2', turns: 2});
  });

  it('reads a tie as no winner', () => {
    assert.equal(summarise(['|turn|1', '|tie'], {p1: 1, p2: 1}).winner, null);
  });

  it('averages the HP share left across each team, counting unseen Pokémon as full', () => {
    const log = [
      '|switch|p1a: Garchomp|Garchomp, L50|183/183',
      '|switch|p2a: Magikarp|Magikarp, L50|130/130',
      '|-damage|p1a: Garchomp|61/183 par',
      '|-damage|p2a: Magikarp|0 fnt',
      '|faint|p2a: Magikarp',
      '|win|p1',
    ];

    const {hp} = summarise(log, {p1: 2, p2: 1});
    assert.ok(Math.abs(hp.p1 - (61 / 183 + 1) / 2) < 1e-12, hp.p1);
    assert.equal(hp.p2, 0);
  });
});

describe('validateTeam', () => {
  it('accepts PokeAPI names', () => {
    assert.deepEqual(validateTeam([set('mr-mime', 'filter', ['psychic', 'u-turn'])]), []);
  });

  it('names every unknown species, ability and move', () => {
    const errors = validateTeam([garchomp, set('notamon', 'notability', ['tackle', 'notamove'])]);

    assert.deepEqual(errors, [
      "team[1]: unknown species 'notamon'",
      "team[1]: unknown ability 'notability'",
      "team[1]: unknown move 'notamove'",
    ]);
  });

  it('labels errors with the team name it is given', () => {
    assert.deepEqual(validateTeam([set('notamon', 'filter', [])], 'p2'), ["p2[0]: unknown species 'notamon'"]);
  });

  it('rejects anything that is not a non-empty list of sets', () => {
    assert.deepEqual(validateTeam([]), ['team must be a non-empty list of Pokémon sets']);
    assert.deepEqual(validateTeam('garchomp'), ['team must be a non-empty list of Pokémon sets']);
    assert.deepEqual(validateTeam([{species: 'garchomp'}]), ['team[0]: moves must be a list']);
  });
});
