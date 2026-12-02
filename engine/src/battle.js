/**
 * Runs one singles battle in Pokémon Showdown's simulator.
 *
 * Teams arrive as Showdown sets ({species, ability, moves, level, nature, ivs, evs}).
 * League rules such as level and IVs are applied by the caller, so this module
 * knows nothing about seasons.
 */
const {BattleStream, Dex, getPlayerStreams} = require('pokemon-showdown');
const {RandomPlayerAI} = require('pokemon-showdown/dist/sim/tools/random-player-ai');

const {StrongestMoveAI} = require('./ai');

// Gen 9 mechanics with no team legality checks: opponents may use any Pokémon.
const FORMAT = 'gen9customgame';
const MAX_SEED = 0xffffffff;
/** How both sides play: random moves (Showdown's baseline) or the strongest move. */
const AIS = {random: RandomPlayerAI, strongest: StrongestMoveAI};
/** A battle still going at the start of this turn is called a tie (stall, or two walls). */
const DEFAULT_MAX_TURNS = 200;

/** A Gen 5 PRNG seed (four 16-bit words); `stream` keeps the battle and each player independent. */
function prngSeed(seed, stream) {
  return [seed & 0xffff, seed >>> 16, stream, 0x5eed].join(',');
}

function isValidSeed(seed) {
  return Number.isInteger(seed) && seed >= 0 && seed <= MAX_SEED;
}

/** Every problem that would stop the simulator from building `team`, labelled with `name`. */
function validateTeam(team, name = 'team') {
  if (!Array.isArray(team) || team.length === 0) return [`${name} must be a non-empty list of Pokémon sets`];

  const errors = [];
  team.forEach((set, i) => {
    const where = `${name}[${i}]`;
    if (!Array.isArray(set?.moves)) {
      errors.push(`${where}: moves must be a list`);
      return;
    }
    if (!Dex.species.get(set.species).exists) errors.push(`${where}: unknown species '${set.species}'`);
    if (!Dex.abilities.get(set.ability).exists) errors.push(`${where}: unknown ability '${set.ability}'`);
    for (const move of set.moves) {
      if (!Dex.moves.get(move).exists) errors.push(`${where}: unknown move '${move}'`);
    }
  });
  return errors;
}

/** HP lines and where their HP field is: |switch|POKEMON|DETAILS|HP, |-damage|POKEMON|HP. */
const HP_FIELD = {'switch': 4, 'drag': 4, '-damage': 3, '-heal': 3, '-sethp': 3};

/** "61/183 par" -> 61/183; "0 fnt" -> 0. */
function hpFraction(condition) {
  const [current, max] = condition.split(' ')[0].split('/').map(Number);
  return max ? current / max : 0;
}

/**
 * Winner ('p1', 'p2', or null for a tie), turn count, and each side's HP left:
 * the average share of HP across its team, counting Pokémon never sent out as full.
 */
function summarise(log, sizes) {
  let winner = null;
  let turns = 0;
  const seen = {p1: new Map(), p2: new Map()};
  for (const line of log) {
    const parts = line.split('|');
    const kind = parts[1];
    if (kind === 'turn') turns = Number(parts[2]);
    else if (kind === 'win') winner = parts[2];
    else if (kind === 'faint' || kind in HP_FIELD) {
      const ident = parts[2];
      const side = ident.slice(0, 2);
      const name = ident.slice(ident.indexOf(': ') + 2);
      seen[side]?.set(name, kind === 'faint' ? 0 : hpFraction(parts[HP_FIELD[kind]]));
    }
  }
  const hpLeft = side => {
    const shares = [...seen[side].values()];
    return (shares.reduce((a, b) => a + b, 0) + sizes[side] - shares.length) / sizes[side];
  };
  return {winner, turns, hp: {p1: hpLeft('p1'), p2: hpLeft('p2')}};
}

/** Drops wall-clock timestamps and blank separators so a seed always gives the same log. */
function isMeaningful(line) {
  return line !== '' && line !== '|' && !line.startsWith('|t:|');
}

async function runBattle({p1, p2, seed = Math.floor(Math.random() * MAX_SEED), ai = 'random', maxTurns = DEFAULT_MAX_TURNS}) {
  const battleStream = new BattleStream();
  const streams = getPlayerStreams(battleStream);
  const Player = AIS[ai];
  for (const [side, stream] of [['p1', 1], ['p2', 2]]) {
    new Player(streams[side], {seed: prngSeed(seed, stream), side, battle: () => battleStream.battle}).start();
  }

  streams.omniscient.write([
    `>start ${JSON.stringify({formatid: FORMAT, seed: prngSeed(seed, 0)})}`,
    `>player p1 ${JSON.stringify({name: 'p1', team: p1})}`,
    `>player p2 ${JSON.stringify({name: 'p2', team: p2})}`,
  ].join('\n'));

  const log = [];
  for await (const chunk of streams.omniscient) {
    for (const line of chunk.split('\n')) {
      if (!isMeaningful(line)) continue;
      log.push(line);
      if (line === `|turn|${maxTurns}`) void streams.omniscient.write('>forcetie');
    }
  }
  return {...summarise(log, {p1: p1.length, p2: p2.length}), seed, log};
}

/** `p1` against every opponent with every seed, in that order, without logs. */
async function runBattles({p1, opponents, seeds, ai, maxTurns}) {
  const results = [];
  for (const [opponent, p2] of opponents.entries()) {
    for (const seed of seeds) {
      const {log, ...result} = await runBattle({p1, p2, seed, ai, maxTurns});
      results.push({opponent, ...result});
    }
  }
  return results;
}

const AI_NAMES = Object.keys(AIS);

module.exports = {AI_NAMES, isValidSeed, MAX_SEED, runBattle, runBattles, summarise, validateTeam};
