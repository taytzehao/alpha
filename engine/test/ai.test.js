const assert = require('node:assert/strict');
const {describe, it} = require('node:test');

const {runBattle} = require('../src/battle');

const set = (species, ability, moves) => ({
  species,
  ability,
  moves,
  level: 50,
  nature: 'serious',
  ivs: {hp: 31, atk: 31, def: 31, spa: 31, spd: 31, spe: 31},
  evs: {hp: 0, atk: 0, def: 0, spa: 0, spd: 0, spe: 0},
});

const movesUsed = (log, side) => log
  .filter(line => line.startsWith(`|move|${side}a: `))
  .map(line => line.split('|')[3]);

describe('StrongestMoveAI', () => {
  it('uses the move that does the most damage', async () => {
    const garchomp = set('garchomp', 'rough-skin', ['splash', 'tackle', 'earthquake']);
    const magnezone = set('magnezone', 'sturdy', ['thunderbolt']);

    const {log} = await runBattle({p1: [garchomp], p2: [magnezone], seed: 1, ai: 'strongest'});

    assert.deepEqual([...new Set(movesUsed(log, 'p1'))], ['Earthquake']);
  });

  it('avoids a move the foe is immune to, ability included', async () => {
    const garchomp = set('garchomp', 'rough-skin', ['earthquake', 'dragon-claw']);
    const rotom = set('rotom', 'levitate', ['thunderbolt']);

    const {log} = await runBattle({p1: [garchomp], p2: [rotom], seed: 1, ai: 'strongest'});

    assert.deepEqual([...new Set(movesUsed(log, 'p1'))], ['Dragon Claw']);
  });

  it('only switches when its Pokémon faints, sending in the best answer', async () => {
    const magikarp = set('magikarp', 'swift-swim', ['splash']);
    const pikachu = set('pikachu', 'static', ['thunderbolt']);
    const gyarados = set('gyarados', 'intimidate', ['waterfall']);
    const charizard = set('charizard', 'blaze', ['flamethrower']);

    const {log} = await runBattle({p1: [magikarp, pikachu, gyarados], p2: [charizard], seed: 1, ai: 'strongest'});

    const p1Switches = log.filter(line => line.startsWith('|switch|p1a: ')).map(line => line.split('|')[2]);
    assert.deepEqual(p1Switches.slice(0, 2), ['p1a: Magikarp', 'p1a: Gyarados']);
  });

  it('replays the same battle for the same seed', async () => {
    const p1 = [set('garchomp', 'rough-skin', ['earthquake', 'outrage', 'fire-fang', 'stone-edge'])];
    const p2 = [set('gengar', 'cursed-body', ['shadow-ball', 'sludge-bomb', 'focus-blast', 'thunderbolt'])];

    const first = await runBattle({p1, p2, seed: 9, ai: 'strongest'});
    const second = await runBattle({p1, p2, seed: 9, ai: 'strongest'});

    assert.deepEqual(first, second);
  });
});
