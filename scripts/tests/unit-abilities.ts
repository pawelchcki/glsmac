import { combat } from "../game/unit-abilities.js";
import { statistics, infantry } from "../game/workshop-components.js";

export function run() {
  const ordinary = {
    attack: 0n,
    defense: 0n,
    psi: true,
    airAttack: false,
    airTarget: false,
    fastLand: false,
    perimeter: false,
    nerveGas: false,
    nativeTarget: true,
    neuralAmplifier: true,
    defenderMorale: 1n,
  };
  const defense = combat({ ...ordinary, defense: 1n << 18n });
  if (
    defense.defense !== 2.25 ||
    combat({ ...ordinary, psi: false }).defense !== 1
  ) {
    throw new Error("Neural Amplifier and Trance psi defense");
  }
  for (const [a, b] of [
    [5n, 14n],
    [14n, 5n],
  ] as const) {
    const stats = statistics({
      ...infantry,
      chassis: 5n,
      ability1: a,
      ability2: b,
    });
    if (stats.movement !== 8n || stats.abilities !== 16416n)
      throw new Error("Dual-ability Tactical Needlejet");
  }
  const ordinaryFoil = { ...infantry, chassis: 3n, weapon: 19n };
  const stock = statistics(ordinaryFoil);
  const heavy = statistics({ ...ordinaryFoil, ability1: 19n });
  if (
    stock.cargo !== 2n ||
    heavy.cargo !== 3n ||
    stock.movement !== heavy.movement
  )
    throw new Error("Heavy Transport");
  return true;
}
