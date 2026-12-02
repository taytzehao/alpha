/**
 * StrongestMoveAI: a simple, deterministic battler, closer to how a league's
 * engine is likely to play than random moves.
 *
 * - Attacks with the move expected to do the most damage to the foe in front of
 *   it (power, STAB, type effectiveness, the foe's immunity ability, attack and
 *   defence stats, accuracy), never more than the foe's HP left.
 * - Never switches by choice. When its Pokémon faints, it sends in the one whose
 *   best move hits the foe hardest.
 * - Slot 1 leads.
 *
 * It reads the live Battle object rather than its player stream, because a
 * request can arrive before the log lines that describe the turn.
 */
const {RandomPlayerAI} = require('pokemon-showdown/dist/sim/tools/random-player-ai');

/** Abilities that make their holder immune to a move type. */
const IMMUNITY_ABILITIES = {
  levitate: 'Ground',
  eartheater: 'Ground',
  flashfire: 'Fire',
  wellbakedbody: 'Fire',
  voltabsorb: 'Electric',
  lightningrod: 'Electric',
  motordrive: 'Electric',
  waterabsorb: 'Water',
  stormdrain: 'Water',
  dryskin: 'Water',
  sapsipper: 'Grass',
};
/** Abilities that double the holder's Attack. */
const DOUBLE_ATTACK = new Set(['hugepower', 'purepower']);
/** Power assumed for moves whose power depends on the target (Low Kick, Gyro Ball). */
const VARIABLE_POWER = 60;

const stageMultiplier = stage => (stage >= 0 ? (2 + stage) / 2 : 2 / (2 - stage));

/** Expected damage, in HP, of `move` from `attacker` to `defender` (Showdown Pokémon objects). */
function expectedDamage(dex, attacker, defender, move) {
  if (move.category === 'Status') return 0;
  const types = defender.getTypes();
  if (!dex.getImmunity(move.type, types) || IMMUNITY_ABILITIES[defender.ability] === move.type) return 0;
  if (move.damage === 'level') return attacker.level;
  if (typeof move.damage === 'number') return move.damage;
  if (move.ohko) return defender.hp;

  const physical = move.category === 'Physical';
  const [attackStat, defenceStat] = physical ? ['atk', 'def'] : ['spa', 'spd'];
  let attack = attacker.storedStats[attackStat] * stageMultiplier(attacker.boosts[attackStat]);
  if (physical && DOUBLE_ATTACK.has(attacker.ability)) attack *= 2;
  const defence = defender.storedStats[defenceStat] * stageMultiplier(defender.boosts[defenceStat]);

  const power = move.basePower || VARIABLE_POWER;
  const base = Math.floor((Math.floor((2 * attacker.level) / 5 + 2) * power * attack) / defence / 50) + 2;
  const stab = attacker.hasType(move.type) ? 1.5 : 1;
  const effectiveness = 2 ** dex.getEffectiveness(move.type, types);
  const hits = Array.isArray(move.multihit) ? 3 : move.multihit || 1;
  return base * stab * effectiveness * hits;
}

/**
 * How good `move` is right now, as [score, priority, damage] compared in that order:
 * damage capped at the foe's HP times the chance to hit; then moving first; then
 * raw damage, so a sure KO prefers the move with room to spare.
 */
function moveScore(dex, attacker, defender, move) {
  const damage = expectedDamage(dex, attacker, defender, move);
  const accuracy = move.accuracy === true ? 1 : move.accuracy / 100;
  const drawback = move.selfdestruct || move.flags.charge || move.self?.volatileStatus === 'mustrecharge' ? 0.5 : 1;
  return [Math.min(damage, defender.hp) * accuracy * drawback, move.priority, damage];
}

/** True if score `a` beats score `b`. */
function beats(a, b) {
  const i = a.findIndex((value, j) => value !== b[j]);
  return i >= 0 && a[i] > b[i];
}

class StrongestMoveAI extends RandomPlayerAI {
  /** `options.battle` returns the live Battle; `options.side` is 'p1' or 'p2'. */
  constructor(playerStream, options = {}) {
    super(playerStream, options);
    this.getBattle = options.battle;
    this.sideIndex = options.side === 'p2' ? 1 : 0;
  }

  sides() {
    const battle = this.getBattle();
    return [battle, battle.sides[this.sideIndex], battle.sides[1 - this.sideIndex].active[0]];
  }

  chooseMove(active, moves) {
    const [battle, side, foe] = this.sides();
    const me = side.active[0];
    if (!me || !foe || foe.fainted) return super.chooseMove(active, moves);

    let best = null;
    for (const option of moves) {
      const score = moveScore(battle.dex, me, foe, battle.dex.moves.get(option.move.move));
      if (!best || beats(score, best.score)) best = {score, choice: option.choice};
    }
    return best.score[0] > 0 ? best.choice : super.chooseMove(active, moves);
  }

  chooseSwitch(active, switches) {
    const [battle, side, foe] = this.sides();
    if (!foe || foe.fainted) return switches[0].slot;

    let best = null;
    for (const option of switches) {
      const pokemon = side.pokemon[option.slot - 1];
      for (const slot of pokemon.moveSlots) {
        const score = moveScore(battle.dex, pokemon, foe, battle.dex.moves.get(slot.id));
        if (!best || beats(score, best.score)) best = {score, slot: option.slot};
      }
    }
    return best ? best.slot : switches[0].slot;
  }
}

module.exports = {StrongestMoveAI, expectedDamage};
