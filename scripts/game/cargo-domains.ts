import { has } from "./unit-abilities.js";

export function cargoCapacity({
  chassis,
  reactor,
  abilities,
}: {
  chassis: bigint;
  reactor: bigint;
  abilities: bigint;
}) {
  const slots = (chassis === 4n ? 4n : 2n) * reactor;
  return has(abilities, 19n) ? (3n * slots) / 2n : slots;
}
export function airSpeed({
  speed,
  reactor,
  abilities,
}: {
  speed: bigint;
  reactor: bigint;
  abilities: bigint;
}) {
  return (
    speed +
    (has(abilities, 10n) ? reactor * 2n : 0n) +
    (has(abilities, 27n) ? 2n : 0n)
  );
}
