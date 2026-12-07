import { assertEcologyInput } from "../generated/ecology.js";
import type { EcologyDamage } from "../generated/ecology.js";

const positive = (value: bigint) => (value > 0n ? value : 0n);

/** Mineral stage, followed by the technology and Planet response.
 * Validated for the Citizen opening, with and without Centauri Preserve.
 */
export function compute(input: unknown): EcologyDamage {
  assertEcologyInput(input);
  const adjusted = input.genejack
    ? (input.raw_minerals * 3n) / 2n
    : input.raw_minerals;
  const terrain = input.hybrid_forest
    ? 0n
    : positive(input.terrain_load) / (input.tree_farm ? 16n : 8n);
  const excess = positive(
    adjusted + terrain - 16n - input.clean_minerals_modifier,
  );
  const intermediate = input.preserve ? (excess + 1n) / 2n : excess;
  const pressure =
    intermediate * positive(input.tech_ranking) * positive(3n - input.planet);
  return {
    adjusted_minerals: adjusted,
    intermediate,
    damage: (pressure + 150n) / 300n,
  };
}
