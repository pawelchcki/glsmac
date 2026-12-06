/** Percent modifiers applied to the two strengths before a combat roll.
 * Native morale stays unchanged when gas alters the effective defense rank. */
interface Encounter {
  attack: bigint;
  defense: bigint;
  psi: boolean;
  airAttack: boolean;
  airTarget: boolean;
  fastLand: boolean;
  perimeter: boolean;
  nerveGas: boolean;
  nativeTarget: boolean;
  neuralAmplifier: boolean;
  defenderMorale: bigint;
}
export function has(flags: bigint, ability: bigint): boolean {
  return (flags & (1n << ability)) !== 0n;
}
export function combat(e: Encounter) {
  const modifier = abilityMultipliers(e);
  if (!e.psi && !e.nativeTarget && has(e.attack, 24n) && !has(e.defense, 25n)) {
    const rank = Number(e.defenderMorale);
    modifier.defense *= (6 + Math.max(0, rank - 1)) / (6 + rank);
  }
  return modifier;
}

// Soporific Gas changes the morale rank before these strength multipliers.
export function abilityMultipliers(
  e: Omit<Encounter, "nativeTarget" | "defenderMorale">,
) {
  const active = (bit: bigint) => has(e.attack, bit) && !has(e.defense, 25n);
  const defending = (bit: bigint) => has(e.defense, bit) && !has(e.attack, 25n);
  let offense = 1;
  let defense = 1;
  if (e.psi) {
    if (active(11n)) offense *= 1.5;
    if (defending(18n)) defense *= 1.5;
    if (e.neuralAmplifier) defense *= 1.5;
  } else {
    if (e.airAttack && active(5n)) offense *= e.airTarget ? 2 : 0.5;
    if (e.airAttack && defending(8n)) defense *= 2;
    if (e.fastLand && defending(9n)) defense *= 1.5;
    if (e.perimeter && !active(17n)) defense *= 2;
    if (e.nerveGas && active(20n)) offense *= 1.5;
  }
  return { offense, defense };
}
export function supportCost(input: {
  ordinary: bigint;
  rating: bigint;
  population: bigint;
}) {
  const { ordinary, rating, population } = input;
  const allowances = [0n, 1n, 1n, 2n, 2n, 4n];
  const free =
    rating >= 3n
      ? population > 4n
        ? population
        : 4n
      : (allowances[Number(rating < -3n ? 0n : rating + 3n)] ?? 0n);
  return (ordinary > free ? ordinary - free : 0n) * (rating <= -3n ? 2n : 1n);
}

// The painted cards truncate strengths, while the odds use full strengths
// and remaining reactor power. Preserve the observed seven-point display
// denominator for even matchups and whole multiples.
function forecastOdds(attack: number, defense: number) {
  const a = Math.round(attack * 1024);
  const d = Math.round(defense * 1024);
  if (a <= 0 || d <= 0) return "";
  let x = a;
  let y = d;
  while (y) [x, y] = [y, x % y];
  const scale = d === x ? 7 : 1;
  return String((a / x) * scale) + " TO " + String((d / x) * scale);
}

export function modifierLabels(
  e: Pick<
    Encounter,
    | "attack"
    | "defense"
    | "airAttack"
    | "airTarget"
    | "fastLand"
    | "nerveGas"
    | "perimeter"
  > & { mobileInOpen: boolean; transportTarget: boolean },
) {
  const modifiers: string[] = [];
  if (e.mobileInOpen) modifiers.push("MOBILE IN OPEN +25%");
  if (e.transportTarget) modifiers.push("NON COMBAT -50%");
  if (e.airAttack && e.airTarget && has(e.attack, 5n) && !has(e.defense, 25n))
    modifiers.push("AIR-TO-AIR +100%");
  if (e.airAttack && has(e.defense, 8n) && !has(e.attack, 25n))
    modifiers.push("TRACKING +100%");
  if (e.fastLand && has(e.defense, 9n) && !has(e.attack, 25n))
    modifiers.push("JAMMER +50%");
  if (e.nerveGas && has(e.attack, 20n) && !has(e.defense, 25n))
    modifiers.push("NERVE GAS +50%");
  if (e.perimeter && (!has(e.attack, 17n) || has(e.defense, 25n)))
    modifiers.push("PERIMETER DEFENSE +100%");
  return modifiers;
}

export function fieldStrength(
  e: Encounter & {
    weapon: bigint;
    armor: bigint;
    attackerMorale: bigint;
    moraleAdjustment: bigint;
    citizenAttack: boolean;
    mobileInOpen: boolean;
    infantryAtBase: boolean;
    transportTarget: boolean;
    attackerPower: bigint;
    defenderPower: bigint;
  },
) {
  const modifier = combat(e);
  const rank = Math.max(
    0,
    Math.min(6, Number(e.attackerMorale + e.moraleAdjustment)),
  );
  const attack =
    Number(e.weapon) *
    ((6 + rank) / 8) *
    (e.citizenAttack ? 2 : 1) *
    (e.mobileInOpen || e.infantryAtBase ? 1.25 : 1) *
    modifier.offense;
  const defense =
    Number(e.armor) *
    ((6 + Number(e.defenderMorale)) / 8) *
    (e.transportTarget ? 0.5 : 1) *
    modifier.defense;
  return {
    modifiers: modifierLabels(e),
    odds: forecastOdds(
      attack * Number(e.attackerPower),
      defense * Number(e.defenderPower),
    ),
    attack,
    defense,
    attackLabel: (Math.floor(attack * 100) / 100).toFixed(2),
    defenseLabel: (Math.floor(defense * 100) / 100).toFixed(2),
  };
}

/** The Psych tab applies the strongest eligible garrisons up to the Police
 * rating's unit limit. Units stationed elsewhere never enter this array. */
export function police(input: {
  rating: bigint;
  garrison: bigint[];
  drones: bigint;
}) {
  const { rating, drones } = input;
  const slots = rating < -1n ? 0 : rating < 1n ? 1 : rating === 1n ? 2 : 3;
  const strengths = input.garrison.map(
    (flags) => (has(flags, 22n) ? 2 : 1) * (rating >= 3n ? 2 : 1),
  );
  const effect = BigInt(
    strengths
      .sort((a, b) => b - a)
      .slice(0, slots)
      .reduce((a, b) => a + b, 0),
  );
  return drones > effect ? drones - effect : 0n;
}
