/**
 * Runs one singles battle in Pokémon Showdown's simulator.
 *
 * Teams arrive as Showdown sets ({species, ability, moves, level, nature, ivs, evs}).
 * League rules such as level and IVs are applied by the caller, so this module
 * knows nothing about seasons.
 */
const {BattleStream, Dex, getPlayerStreams} = require('pokemon-showdown');
const {RandomPlayerAI} = require('pokemon-showdown/dist/sim/tools/random-player-ai');

// Gen 9 mechanics with no team legality checks: opponents may use any Pokémon.
const FORMAT = 'gen9customgame';
const MAX_SEED = 0xffffffff;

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

/** Winner ('p1', 'p2', or null for a tie) and turn count from protocol lines. */
function summarise(log) {
  let winner = null;
  let turns = 0;
  for (const line of log) {
    const [, kind, arg] = line.split('|');
    if (kind === 'turn') turns = Number(arg);
    if (kind === 'win') winner = arg;
  }
  return {winner, turns};
}

/** Drops wall-clock timestamps and blank separators so a seed always gives the same log. */
function isMeaningful(line) {
  return line !== '' && line !== '|' && !line.startsWith('|t:|');
}

async function runBattle({p1, p2, seed = Math.floor(Math.random() * MAX_SEED)}) {
  const streams = getPlayerStreams(new BattleStream());
  // Baseline policy: random moves, slot 1 leads. A smarter AI can replace this.
  new RandomPlayerAI(streams.p1, {seed: prngSeed(seed, 1)}).start();
  new RandomPlayerAI(streams.p2, {seed: prngSeed(seed, 2)}).start();

  streams.omniscient.write([
    `>start ${JSON.stringify({formatid: FORMAT, seed: prngSeed(seed, 0)})}`,
    `>player p1 ${JSON.stringify({name: 'p1', team: p1})}`,
    `>player p2 ${JSON.stringify({name: 'p2', team: p2})}`,
  ].join('\n'));

  const log = [];
  for await (const chunk of streams.omniscient) {
    log.push(...chunk.split('\n').filter(isMeaningful));
  }
  return {...summarise(log), seed, log};
}

module.exports = {isValidSeed, MAX_SEED, runBattle, summarise, validateTeam};
