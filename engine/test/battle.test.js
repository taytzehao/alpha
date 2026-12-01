const assert = require('node:assert/strict');
const {describe, it} = require('node:test');

const {runBattle, summarise, validateTeam} = require('../src/battle');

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
});

describe('summarise', () => {
  it('reads the winner and turn count from the protocol log', () => {
    assert.deepEqual(summarise(['|turn|1', '|turn|2', '|win|p2']), {winner: 'p2', turns: 2});
  });

  it('reads a tie as no winner', () => {
    assert.deepEqual(summarise(['|turn|1', '|tie']), {winner: null, turns: 1});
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
