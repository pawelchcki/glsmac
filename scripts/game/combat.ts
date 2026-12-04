import {
  abilityMultipliers,
  modifierLabels,
  has as ability,
} from "./unit-abilities.js";

/** Raw helper scales from combat.basic_strengths.v1. Health enters the round
 * resolver through the reactor pool, independently of these strengths. */
export interface Combatant {
  offense: bigint;
  defense: bigint;
  morale: bigint;
  social: bigint;
  faction: bigint;
  flags: bigint;
  planet: bigint;
  land: boolean;
  air: boolean;
  mobile: boolean;
}

const clamp = (n: bigint, lo: bigint, hi: bigint) =>
  n < lo ? lo : n > hi ? hi : n;

function rank(unit: Combatant) {
  return clamp(
    unit.morale + clamp(unit.social, -3n, 3n) + unit.faction,
    0n,
    6n,
  );
}

export function basic(input: { attacker: Combatant; defender: Combatant }) {
  const { attacker, defender } = input;
  const attack_morale = rank(attacker);
  const gas = ability(attacker.flags, 24n) && !ability(defender.flags, 25n);
  const defense_morale = clamp(rank(defender) - (gas ? 1n : 0n), 1n, 6n);
  return {
    attack_morale,
    defense_morale,
    offense: attacker.offense * 32n * (6n + attack_morale),
    defense: defender.defense * 8n * (6n + defense_morale),
  };
}

interface Engagement {
  attacker: Combatant;
  defender: Combatant;
  psi: boolean;
  duel?: boolean;
  base: boolean;
  perimeter: boolean;
  rough: boolean;
  fungus: boolean;
  height?: bigint;
  river?: boolean;
  fortified: bigint;
  sensor: bigint;
  gas: boolean;
  present?: boolean;
  neuralAmplifier?: boolean;
  transportTarget?: boolean;
}

export function strength(input: Engagement) {
  const { attacker: a, defender: d } = input;
  const active = (bit: bigint) =>
    ability(a.flags, bit) && !ability(d.flags, 25n);
  const abilities = {
    attack: a.flags,
    defense: d.flags,
    psi: input.psi,
    airAttack: a.air,
    airTarget: d.air,
    fastLand: a.mobile && a.land,
    perimeter: input.perimeter && a.land,
    nerveGas: input.gas,
    neuralAmplifier: input.neuralAmplifier === true,
  };
  const modifier = abilityMultipliers(abilities);
  const raw = basic(input);
  let attack = Number(raw.offense) / 384;
  let defense = input.duel
    ? Number(d.offense * (6n + rank(d))) / 12
    : Number(raw.defense) / 96;
  if (input.psi) {
    // Psi rounds ignore conventional armor, weapon ratings and reactor size.
    attack = (Number(6n + rank(a)) / 12) * (a.land ? 3 : 1);
    defense =
      (Number(6n + (a.land ? clamp(rank(d), 1n, 6n) : rank(d))) / 12) *
      (a.land ? 2 : 1);
    attack *= 1 + Number(clamp(a.planet, -3n, 3n)) / 10;
    attack *= modifier.offense;
    defense *= modifier.defense;
    // The ABI exposes integral strengths. Apply Planet and Empath together
    // before truncating, as the 633 / 950 pair distinguishes the ordering.
    attack = Math.floor(attack * 384) / 384;
    defense = Math.floor(defense * 384) / 384;
  } else {
    if (input.duel && input.height) {
      if (input.height > 0n) attack *= 1 + Number(input.height) * 0.25;
      else defense *= 1 + Number(-input.height) * 0.25;
    }
    if (!input.duel && input.river && a.land && d.land && !active(3n))
      defense *= 1.25;
    if (input.base && a.land && !a.mobile) attack *= 1.25;
    if (a.mobile && a.land && !input.rough && !input.fungus && !input.base)
      attack *= 1.25;
    attack *= modifier.offense;
    defense *= modifier.defense;
    if (input.transportTarget) defense *= 0.5;
    if (d.land && !input.base && (input.rough || input.fungus)) defense *= 1.5;
  }
  defense *=
    (1 + Number(input.fortified) / 100) * (1 + Number(input.sensor) / 100);
  const powers = { attack: Math.fround(attack), defense: Math.fround(defense) };
  if (!input.present) return powers;
  return {
    ...powers,
    modifiers: input.psi
      ? []
      : modifierLabels({
          ...abilities,
          mobileInOpen:
            abilities.fastLand && !input.base && !input.fungus && !input.rough,
          transportTarget: input.transportTarget === true,
        }),
  };
}

/** A battery can hit each eligible member of a stack once per volley.
 * These damage caps are candidate rules. The two recorded AI placements
 * establish target range and zero damage only. */
export function bombard(input: {
  weapon: bigint;
  armor: bigint;
  reactor: bigint;
  hp: bigint;
  sheltered: boolean;
  roll: bigint;
}) {
  const full = 10n * input.reactor;
  const floor = input.sheltered ? full / 2n : 1n;
  const available = input.hp > floor ? input.hp - floor : 0n;
  const strength = input.weapon > 0n ? input.weapon : 1n;
  const armor = input.armor > 0n ? input.armor : 1n;
  return input.roll * (armor + strength) >= 100n * strength
    ? 0n
    : clamp((strength + armor - 1n) / armor, 0n, available);
}

/** Risk budgets reproduce the two measured Mind Worm decisions. The original
 * scoring function was not observed. Artillery keeps its distance. */
export function computerOrder(input: {
  psi: boolean;
  artillery: boolean;
  distance: bigint;
  target_hp: bigint;
  attacker_hp: bigint;
}) {
  if (input.artillery) {
    if (input.distance === 1n) return "return";
    return input.target_hp === 10n ? "range" : "bombard";
  }
  const sufficient =
    input.attacker_hp >= input.target_hp * (input.psi ? 4n : 2n);
  return sufficient ? "attack" : input.psi ? "return" : "hold";
}

/** Forecast text uses an eighth-point strength scale and includes remaining
 * hit points in the relative odds. The opening Citizen matchup has a
 * twofold player attack bonus. */
export function forecast(input: {
  attack: number;
  defense: number;
  citizen: boolean;
  psi?: { land: boolean; empath: boolean; trance: boolean };
  attacker_hp: bigint;
  defender_hp: bigint;
}) {
  const scale = 1.5;
  const offense = input.attack * scale * (input.citizen ? 2 : 1);
  const defense = input.defense * scale;
  let a = BigInt(Math.round(offense * 64)) * input.attacker_hp;
  let d = BigInt(Math.round(defense * 64)) * input.defender_hp;
  if (input.psi) {
    const { land, empath, trance } = input.psi;
    a =
      (land ? 3n : 1n) *
      (input.citizen ? 2n : 1n) *
      (empath ? 3n : 2n) *
      input.attacker_hp;
    d = (land ? 2n : 1n) * (trance ? 3n : 2n) * input.defender_hp;
  }
  if (input.psi && a > 0n && d > 0n) {
    let n = a,
      divisor = d;
    while (divisor !== 0n) [n, divisor] = [divisor, n % divisor];
    a /= n;
    d /= n;
    if (a === 1n || d === 1n) {
      a *= 2n;
      d *= 2n;
    }
  }
  // The HUD retains a common divisor when reducing it would leave either
  // side at one (for example 14 to 7, and 7 to 7).
  for (let factor = 2n; factor <= a / 2n && factor <= d / 2n; factor++) {
    while (
      a % factor === 0n &&
      d % factor === 0n &&
      a / factor >= 2n &&
      d / factor >= 2n
    ) {
      a /= factor;
      d /= factor;
    }
  }
  return {
    attackLabel: (Math.floor((offense + 1e-6) * 100) / 100).toFixed(2),
    defenseLabel: (Math.floor((defense + 1e-6) * 100) / 100).toFixed(2),
    offense: Math.fround(offense),
    defense: Math.fround(defense),
    numerator: a,
    denominator: d,
  };
}

/** Painted psi card scale for the paired native combat-return and HUD record. */
export function psiCardStrength(input: { attack: number; defense: number }) {
  const format = (power: number, divisor: number) =>
    (Math.floor((Math.round(power * 384) * 100) / divisor) / 100).toFixed(2);
  return {
    attacker: format(input.attack, 1024),
    defender: format(input.defense, 256),
  };
}
